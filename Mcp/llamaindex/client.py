import asyncio
import shlex
import sys
from pathlib import Path
import warnings

from llama_index.core.agent.workflow import FunctionAgent, ToolCall, ToolCallResult
from llama_index.core.workflow import Context
from llama_index.llms.openai_like import OpenAILike
from llama_index.tools.mcp import BasicMCPClient, McpToolSpec
from workflows.context.state_store import UnserializableKeyWarning

# Harmless LlamaIndex notice. Must come after the imports, which set their own filter.
warnings.simplefilter("ignore", UnserializableKeyWarning)

# Part 1: the LLM (Gemma via Ollama's OpenAI-compatible API, 100% local)
llm = OpenAILike(
    model="gemma4:e4b",
    api_base="http://localhost:11434/v1",
    api_key="ollama",                 # Ollama ignores it, but the library requires a value
    is_chat_model=True,
    is_function_calling_model=True,   # tells LlamaIndex this model can call tools
    request_timeout=120,              # local models can be slow
)

SYSTEM_PROMPT = """You are an assistant that manages a people database.
Use add_data to insert records and read_data to query them. Always use the tools; never invent data."""


# Our demo server, launched by the client itself (stdio) so one command starts everything
DEMO_SERVER = f"{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).parent / 'server.py'))} --stdio"


# Part 2: connect to ANY MCP server and turn its tools into LlamaIndex tools
async def get_tools(server: str):
    if server.startswith(("http://", "https://")):
        mcp_client = BasicMCPClient(server)                       # remote/running server (SSE)
    else:
        command, *args = shlex.split(server)
        mcp_client = BasicMCPClient(command, args=args)           # launch it as a subprocess (stdio)
    tool_spec = McpToolSpec(client=mcp_client)
    tools = await tool_spec.to_tool_list_async()   # asks the server: "what tools do you have?"
    for tool in tools:
        print(f"🔧 {tool.metadata.name}: {tool.metadata.description.splitlines()[0]}")
    return tools


# Part 3: run one message through the agent, showing each tool call as it happens
async def chat(agent: FunctionAgent, ctx: Context, user_msg: str) -> str:
    handler = agent.run(user_msg, ctx=ctx)
    async for event in handler.stream_events():
        if isinstance(event, ToolCall) and not isinstance(event, ToolCallResult):
            print(f"  → calling {event.tool_name}({event.tool_kwargs})")
        elif isinstance(event, ToolCallResult):
            result = event.tool_output.raw_output   # the MCP CallToolResult
            text = result.structured_content or [c.text for c in result.content]
            print(f"  ← {event.tool_name} returned: {text}")
    return str(await handler)


# Part 4: the chat loop. Context keeps the conversation memory between messages.
async def main():
    # No argument: launch the demo server. Otherwise a URL or a command, e.g.
    #   uv run client.py http://127.0.0.1:8000/sse
    #   uv run client.py "npx -y @modelcontextprotocol/server-filesystem /tmp"
    server = sys.argv[1] if len(sys.argv) > 1 else DEMO_SERVER
    print(f"Connecting to MCP server: {server}")
    tools = await get_tools(server)

    agent = FunctionAgent(tools=tools, llm=llm, system_prompt=SYSTEM_PROMPT)
    ctx = Context(agent)

    while True:
        try:
            user_msg = input("\nYou: ").strip()
        except EOFError:
            break
        if user_msg.lower() in ("exit", "quit"):
            break
        if not user_msg:
            continue
        print(f"Agent: {await chat(agent, ctx, user_msg)}")


if __name__ == "__main__":
    asyncio.run(main())
