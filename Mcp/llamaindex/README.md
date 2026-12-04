# 🦙 100% Local & Private MCP Client

**A LlamaIndex agent that can connect to any [MCP](https://modelcontextprotocol.io) server, powered by a local LLM. Your data stays on your machine.**

![Python](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)
![LlamaIndex](https://img.shields.io/badge/LlamaIndex-agent-8A2BE2)
![Ollama](https://img.shields.io/badge/Ollama-Gemma%204-000000?logo=ollama&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-2.x-orange)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Most AI agents send your prompts and data to a cloud API. This one doesn't:

- 🔒 **Private.** The LLM runs locally through Ollama.
- 🔌 **Works with any MCP server.** Pass a URL and the agent loads that server's tools.
- 🧠 **Agentic.** The LLM decides which tool to call, reads the result, and keeps going until it can answer.

For the demo, the repo includes a small **MCP server over SQLite** with two tools, `add_data` and `read_data`. You manage a database by chatting with it in plain English.

---

## 🏗️ Architecture

![Architecture of the 100% local and private MCP client](assets/architecture.png)

<sub>Diagram: [Daily Dose of Data Science](https://join.dailydoseofds.com). The diagram shows DeepSeek-R1, but this repo uses **Gemma 4**; any Ollama model with tool support works.</sub>

<details>
<summary><b>Same flow as a Mermaid diagram, with this repo's exact stack</b></summary>

```mermaid
flowchart LR
    Dev["👩‍💻 Developer"]

    subgraph Host["🦙 Local MCP Host"]
        Agent["LlamaIndex<br/>FunctionAgent"]
        LLM["🧠 Gemma 4<br/>(via Ollama)"]
        Ctx["📄 Context<br/>(chat memory)"]
    end

    subgraph Server["🗄️ MCP Server (stdio or SSE)"]
        Add["add_data"]
        Read["read_data"]
    end

    DB[("SQLite<br/>demo.db")]

    Dev -- "1️⃣ Query" --> Agent
    Agent <-- "2️⃣ Connect<br/>3️⃣ Get tools info" --> Server
    Agent <--> LLM
    Agent -- "4️⃣ Call tool" --> Add & Read
    Add -- "5️⃣ INSERT" --> DB
    Read -- "5️⃣ SELECT" --> DB
    DB -. "6️⃣ Results as context" .-> Ctx
    Ctx -.-> Agent
    Agent -- "Response" --> Dev
```

</details>

### How a request flows

| Step | What happens |
|:---:|---|
| **1. Query** | You type a message, for example *"Who is older than 28?"* |
| **2. Connect** | The client starts the MCP server and connects over stdio, or connects to a running server over SSE. |
| **3. Get tools info** | The server returns its tools, with names, descriptions and input schemas. LlamaIndex converts them into tools the LLM can call. |
| **4. Call tool** | Gemma replies with a **tool call** instead of text, for example `read_data(query="SELECT ... WHERE age > 28")`. |
| **5. Execute** | The MCP server runs the SQL against SQLite and returns the rows. |
| **6. Context** | The result goes back to the LLM as context. The agent repeats steps 4–6 as needed, then writes the final answer. |

> 💡 **Key idea:** the LLM never runs anything itself. It only *asks* for a tool call. The **client** (LlamaIndex) runs it through the **server** (MCP) and passes the result back.

---

## 🧰 Tech stack

| Component | Role |
|---|---|
| [**LlamaIndex**](https://www.llamaindex.ai/) | Agent framework: `FunctionAgent` runs the tool-calling loop, and `McpToolSpec` turns MCP tools into LlamaIndex tools. |
| [**Ollama**](https://ollama.com/) | Runs the LLM locally and serves an OpenAI-compatible API on `localhost:11434`. |
| [**Gemma 4 (e4b)**](https://ollama.com/library/gemma4) | Compact local model with native **tool calling**. |
| [**MCP Python SDK**](https://github.com/modelcontextprotocol/python-sdk) | Builds the server (`MCPServer`) and provides the SSE transport. |
| **SQLite** | Lightweight database for the demo. |

---

## 🚀 Quick start

### Prerequisites

- [uv](https://docs.astral.sh/uv/) (Python package manager)
- [Ollama](https://ollama.com/download)

### 1. Install

```bash
git clone https://github.com/Ofgeha-Gelana/ai-engineering-hub.git
cd ai-engineering-hub/Mcp/llamaindex
uv sync
```

### 2. Pull the model

```bash
ollama pull gemma4:e4b
```

### 3. Run it: one command

```bash
uv run client.py
```

That's all. The client **launches the MCP server for you** as a background process and talks to it over **stdio**, MCP's standard-input/standard-output transport. When you quit the client, the server stops too.

<details>
<summary><b>Prefer to run the server separately? (SSE mode)</b></summary>

Run the server as a standalone HTTP server so other clients can connect to it too:

```bash
uv run server.py                                # terminal 1: serves http://127.0.0.1:8000/sse
uv run client.py http://127.0.0.1:8000/sse      # terminal 2
```

</details>

---

## 💬 Example session

```text
Connecting to MCP server: .venv/bin/python server.py --stdio
🔧 add_data: Add a record to the people table using an SQL INSERT query.
🔧 read_data: Read records from the people table using an SQL SELECT query.

You: Add Ana, 30, engineer and Ben, 25, designer
  → calling add_data({'query': "INSERT INTO people (name, age, profession) VALUES ('Ana', 30, 'Engineer')"})
  → calling add_data({'query': "INSERT INTO people (name, age, profession) VALUES ('Ben', 25, 'Designer')"})
  ← add_data returned: {'result': True}
  ← add_data returned: {'result': True}
Agent: I have successfully added Ana (30, Engineer) and Ben (25, Designer) to the database.

You: Who is older than 28?
  → calling read_data({'query': 'SELECT name, age, profession FROM people WHERE age > 28'})
  ← read_data returned: {'result': [{'name': 'Ana', 'age': 30, 'profession': 'Engineer'}]}
Agent: Ana, who is an Engineer, is 30 years old.
```

The `→` and `←` lines show the agent loop as it runs: Gemma translates plain English into SQL, and the MCP server executes it.

Type `exit` or press `Ctrl+D` to quit.

---

## 🔌 Connect to any MCP server

The client isn't tied to the demo server. Pass any MCP server as the first argument, either a **URL** (SSE) or a **command** to launch (stdio):

```bash
# A running server, by URL
uv run client.py http://localhost:9000/sse

# Any stdio server, launched by the client (example: the official filesystem server)
uv run client.py "npx -y @modelcontextprotocol/server-filesystem $HOME/Documents"
```

The client loads that server's tools and Gemma starts using them. You don't need to change any code.

---

## ⚙️ Configuration

### Use a different local model

Edit the `OpenAILike(...)` block in [`client.py`](client.py). Any Ollama model with tool support works:

```python
llm = OpenAILike(model="qwen3:8b", api_base="http://localhost:11434/v1", ...)
```

> To check whether a model supports tools, run `ollama show <model>` and look for `tools` under **Capabilities**.

### Use LM Studio instead of Ollama

LM Studio also serves an OpenAI-compatible API, so you only need to change two values:

```python
llm = OpenAILike(model="qwen/qwen3-8b", api_base="http://localhost:1234/v1", ...)
```

---

## 📁 Project structure

```text
.
├── assets/          # Images used in this README
├── server.py        # MCP server: SQLite + add_data / read_data tools (stdio or SSE)
├── client.py        # MCP client: LlamaIndex agent + local LLM + chat loop (starts the server)
├── pyproject.toml   # Dependencies (managed by uv)
└── uv.lock          # Pinned versions
```

`demo.db` is created next to `server.py` the first time the server starts. It's git-ignored. Name and profession searches are case-insensitive, so `'doctor'` matches `'Doctor'`.

---

## ⚠️ Security note

The demo tools run **raw SQL written by the LLM**. That's fine for a local demo with throwaway data, but in production an agent could write `DROP TABLE people`. For real use:

- Use **parameterized tools** such as `add_person(name, age, profession)` instead of raw SQL.
- Open the database **read-only** for `read_data`.
- Allow only specific statements, for example `INSERT` and `SELECT` only.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `Connection refused` on port 8000 | Only in SSE mode: start the server first with `uv run server.py`, or just run `uv run client.py` with no argument. |
| `Connection refused` on port 11434 | Start Ollama with `ollama serve`, or open the Ollama app. |
| The agent answers without calling tools | Use a model that supports tools, and keep the system prompt that says *"Always use the tools"*. |
| `No module named 'mcp.server.fastmcp'` | You're on `mcp` 2.x, where `FastMCP` was renamed to `MCPServer`. This repo already uses the new name. |

---

## 🙏 Acknowledgements

The architecture and the diagram come from the *"100% local and private MCP client"* idea by [Daily Dose of Data Science](https://join.dailydoseofds.com). This version uses Gemma 4 through Ollama and the `mcp` 2.x SDK.
