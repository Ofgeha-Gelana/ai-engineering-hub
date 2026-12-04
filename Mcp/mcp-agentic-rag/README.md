# MCP-powered Agentic RAG with Bright Data and Qdrant

An MCP server that gives an AI agent two sources of information:

| Tool | Source | Used for |
|---|---|---|
| `search_knowledge_base` | Local [Qdrant](https://qdrant.tech) vector database | Questions the knowledge base can answer (MCP, RAG, vector databases) |
| `web_search` | Google results through the [Bright Data](https://brightdata.com) SERP API | Current events and anything else |

The agent (Claude Code, Cursor or any MCP client) decides which tool to call. The tool docstrings guide that choice: try the knowledge base first, and fall back to the web when its results score below about 0.6. This is what makes the RAG *agentic*: the model picks its own sources, and a single question can use both.

```
MCP client (Claude Code) ──stdio──> server.py
                                     ├─ search_knowledge_base ─> FastEmbed ─> Qdrant (./qdrant_data)
                                     └─ web_search ───────────> Bright Data SERP API ─> Google
```

## Stack

- **MCP Python SDK** for the server, over stdio
- **Qdrant** in local mode (`QdrantClient(path=...)`), which needs no Docker or server process
- **FastEmbed** with `BAAI/bge-small-en-v1.5` for local embeddings (384 dimensions), with no API key
- **Bright Data SERP API** for web search, with `brd_json=1` to get parsed JSON results

## Setup

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

### 1. Install dependencies

```bash
uv sync
```

### 2. Get Bright Data credentials

1. Sign up at [Bright Data](https://brightdata.com) and create an **API key**.
2. In **Proxies & Scraping**, add a **SERP API** zone (for example `serp_api1`).
3. Create a `.env` file in this folder:

```
BRIGHTDATA_API_KEY=your-api-key
BRIGHTDATA_SERP_ZONE=serp_api1
```

`.env` is gitignored. The server stops at startup with a `KeyError` if either value is missing.

### 3. Build the knowledge base

```bash
uv run ingest.py
```

This embeds the documents listed in `DOCUMENTS` in `ingest.py` and stores them in the `knowledge_base` collection in `./qdrant_data`. Each run rebuilds the collection from scratch. The first run downloads the embedding model (about 1 minute).

To use your own knowledge, edit `DOCUMENTS`, run ingest again, and update the topics in the `search_knowledge_base` docstring so the agent knows what the knowledge base covers.

### 4. Connect an MCP client

Claude Code:

```bash
claude mcp add agentic-rag -- uv run --directory /absolute/path/to/mcp-agentic-rag server.py
```

Start a new session and run `/mcp`. `agentic-rag` should show as connected with 2 tools.

For other clients, use the same command (`uv run --directory <path> server.py`) as a stdio server.

## Try it

| Question | Expected tools |
|---|---|
| What is agentic RAG? | `search_knowledge_base` |
| Who won the 2026 World Cup? | `web_search` (after a low-scoring knowledge base search, or directly) |
| What is Qdrant and what is its latest release? | Both |

Claude Code has its own built-in web search. To test this server's tools, start questions with "Using the agentic-rag tools, …".

To test the tools without an LLM, use the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector uv run server.py
```

Or call them directly:

```bash
uv run python -c "from server import search_knowledge_base; print(search_knowledge_base('What is an MCP server?'))"
uv run python -c "from server import web_search; print(web_search('Who won the 2026 World Cup?'))"
```

## Notes

- **Only one process can open `qdrant_data/` at a time.** That's how Qdrant local mode works. Stop the MCP client (or Inspector) before running `ingest.py` again, and don't run two clients against the server at once.
- **The embedding model must match.** `ingest.py` and `server.py` must use the same `MODEL`. Vectors from different models aren't comparable, and the mismatch fails silently with poor results.
- **Score threshold.** With this model, relevant matches scored about 0.77 and unrelated questions about 0.35, so 0.6 is the cutoff named in the docstring. Adjust it if you change the model or the data.
- **Proxy access isn't needed.** Bright Data also offers proxy-based access to SERP zones, with a username and password. This project uses the HTTP API with an API key instead, which avoids installing Bright Data's SSL certificate.
