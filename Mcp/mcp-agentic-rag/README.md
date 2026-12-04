# 🔎 MCP-powered Agentic RAG with Bright Data and Qdrant

**An MCP server that lets an AI agent choose where to look: a local Qdrant knowledge base or live web search through Bright Data.**

![Python](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-2.x-orange)
![Qdrant](https://img.shields.io/badge/Qdrant-local%20mode-DC244C)
![FastEmbed](https://img.shields.io/badge/FastEmbed-bge--small-FFB000)
![Bright Data](https://img.shields.io/badge/Bright%20Data-SERP%20API-3D7FFC)

Classic RAG always searches the same vector database, even when the answer isn't there. **Agentic RAG** lets the model decide:

- 📚 **Local knowledge first.** Your own documents are embedded locally and searched in Qdrant, with no Docker and no embedding API.
- 🌐 **The web when it's needed.** When the knowledge base has nothing relevant, the agent searches Google through Bright Data's SERP API.
- 🧠 **Agentic.** The LLM picks the source, and one question can use both. Two tool docstrings do all the routing; there's no routing code.

It works with any MCP client: Claude Code, Cursor, Claude Desktop, or your own agent.

---

## 🏗️ Architecture

![Architecture of the MCP-powered agentic RAG server](assets/architecture.svg)

<details>
<summary><b>Same flow as a Mermaid diagram</b></summary>

```mermaid
flowchart LR
    Dev["👩‍💻 You"]

    subgraph Client["🤖 MCP Client"]
        LLM["Claude Code / Cursor<br/>(LLM picks a tool)"]
    end

    subgraph Server["🛠️ MCP Server (server.py, stdio)"]
        KB["search_knowledge_base"]
        Web["web_search"]
    end

    Ingest["ingest.py"]
    Qdrant[("Qdrant<br/>./qdrant_data")]
    BD["🌐 Bright Data<br/>SERP API"]

    Dev -- "1️⃣ Question" --> LLM
    LLM -- "2️⃣ Call tool" --> KB & Web
    KB -- "3️⃣ Embed + search" --> Qdrant
    Web -- "4️⃣ If needed" --> BD
    Ingest -. "run once" .-> Qdrant
    KB & Web -. "5️⃣ Results" .-> LLM
    LLM -- "6️⃣ Answer" --> Dev
```

</details>

### How a request flows

| Step | What happens |
|:---:|---|
| **1. Question** | You ask the client something, for example *"What is Qdrant, and what is its latest release?"* |
| **2. Call tool** | The LLM reads the two tool docstrings and calls `search_knowledge_base` first. |
| **3. Retrieve** | The server embeds the question with FastEmbed and asks Qdrant for the nearest documents. It returns each document's text with a **similarity score**. |
| **4. Fall back** | If the scores are low (below about 0.6), the knowledge base doesn't know the answer, so the LLM calls `web_search`. Bright Data runs the Google search and returns parsed results. |
| **5. Results** | The results go back to the LLM as context. |
| **6. Answer** | The LLM answers using the knowledge base, the web, or both. |

> 💡 **Key idea:** the LLM only sees each tool's **name, docstring and parameters**, never its code. *"Use this FIRST"* on one tool and *"use this when search_knowledge_base has no relevant results"* on the other are the whole routing logic.

---

## 🧰 Tech stack

| Component | Role |
|---|---|
| [**MCP Python SDK**](https://github.com/modelcontextprotocol/python-sdk) | Builds the server (`MCPServer`) and serves it over stdio. |
| [**Qdrant**](https://qdrant.tech/) | Vector database in **local mode** (`QdrantClient(path=...)`): data is stored on disk, with no Docker or server process. |
| [**FastEmbed**](https://github.com/qdrant/fastembed) | Local embeddings with `BAAI/bge-small-en-v1.5` (384 dimensions, cosine). No API key. |
| [**Bright Data SERP API**](https://brightdata.com/products/serp-api) | Runs Google searches and returns parsed JSON (`brd_json=1`). |
| [**uv**](https://docs.astral.sh/uv/) | Manages the environment and dependencies. |

---

## 🚀 Quick start

### Prerequisites

- [uv](https://docs.astral.sh/uv/) (Python package manager)
- A [Bright Data](https://brightdata.com) account
- An MCP client, for example [Claude Code](https://claude.com/claude-code)

### 1. Install

```bash
git clone https://github.com/Ofgeha-Gelana/ai-engineering-hub.git
cd ai-engineering-hub/Mcp/mcp-agentic-rag
uv sync
```

### 2. Add your Bright Data credentials

1. In Bright Data, create an **API key**.
2. Go to **Proxies & Scraping**, click **Add** and create a **SERP API** zone, for example `serp_api1`.
3. Create a `.env` file in this folder:

```
BRIGHTDATA_API_KEY=your-api-key
BRIGHTDATA_SERP_ZONE=serp_api1
```

`.env` is git-ignored. The server stops at startup with a `KeyError` if either value is missing.

### 3. Build the knowledge base

```bash
uv run ingest.py
```

This embeds the documents listed in `ingest.py` and stores them in the `knowledge_base` collection in `./qdrant_data`. The first run downloads the embedding model (about 1 minute).

### 4. Connect your MCP client

**Claude Code:**

```bash
claude mcp add agentic-rag -- uv run --directory /absolute/path/to/mcp-agentic-rag server.py
```

Start a new session and run `/mcp`. `agentic-rag` should show as **connected** with 2 tools.

<details>
<summary><b>Cursor, Claude Desktop or another client</b></summary>

Add a stdio server with this command to the client's MCP config:

```json
{
  "mcpServers": {
    "agentic-rag": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/to/mcp-agentic-rag", "server.py"]
    }
  }
}
```

`--directory` makes `uv` use this project's environment wherever the client starts it.

</details>

---

## 💬 Try it

| Ask | Expected tools |
|---|---|
| *What is agentic RAG?* | `search_knowledge_base` only (high score) |
| *Who won the 2026 World Cup?* | `web_search`, directly or after a low-scoring knowledge base search |
| *What is Qdrant, and what is its latest release?* | **Both**: the definition from the knowledge base, the release from the web |

> Claude Code has its own built-in web search. To make sure a test uses this server's tools, start the question with *"Using the agentic-rag tools, …"*.

### What the tools return

The two questions below were run directly against the tools (output shortened):

```text
search_knowledge_base("What is an MCP server?")
  {'score': 0.77, 'text': 'MCP (Model Context Protocol) is an open standard that lets AI apps connect to tools and data sources.'}
  {'score': 0.495, 'text': 'Bright Data provides web scraping and SERP APIs that return search engine results.'}

search_knowledge_base("Who won the 2026 World Cup?")
  {'score': 0.358, ...}  {'score': 0.352, ...}  {'score': 0.329, ...}    ← nothing relevant

web_search("Who won the 2026 World Cup?")
  {'title': 'Who won the last World Cup?', 'link': '...',
   'snippet': 'On July 19, 2026, Spain beat Argentina 1–0 after extra time to win the 2026 FIFA World Cup. ...'}
```

Relevant matches score around **0.8** and unrelated ones around **0.35**. That gap is why the docstring uses 0.6 as the cutoff.

<details>
<summary><b>Test the tools without an LLM</b></summary>

With the MCP Inspector, a web UI for listing and calling tools:

```bash
npx @modelcontextprotocol/inspector uv run server.py
```

Or from Python:

```bash
uv run python -c "from server import search_knowledge_base; print(search_knowledge_base('What is an MCP server?'))"
uv run python -c "from server import web_search; print(web_search('Who won the 2026 World Cup?'))"
```

</details>

---

## ⚙️ Configuration

### Use your own knowledge

1. Replace the `DOCUMENTS` list in [`ingest.py`](ingest.py) with your own text.
2. Run `uv run ingest.py` again. It rebuilds the collection from scratch, so you won't get duplicates.
3. Update the topics in the `search_knowledge_base` docstring in [`server.py`](server.py) (*"about MCP, RAG, vector databases and Qdrant"*), so the LLM knows what the knowledge base covers.

### Change the embedding model

Change `MODEL` in **both** `ingest.py` and `server.py`, then run ingest again. Vectors from different models aren't comparable, and a mismatch fails **silently** with poor results. Check the score threshold afterwards: other models score differently.

---

## 📁 Project structure

```text
.
├── assets/          # Images used in this README
├── ingest.py        # Embeds DOCUMENTS with FastEmbed and stores them in Qdrant
├── server.py        # MCP server: search_knowledge_base + web_search tools (stdio)
├── pyproject.toml   # Dependencies (managed by uv)
└── uv.lock          # Pinned versions
```

`qdrant_data/` is created by `ingest.py`, and `.env` holds your Bright Data credentials. Both are git-ignored.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `KeyError: 'BRIGHTDATA_API_KEY'` | `.env` is missing or misnamed. It must be in this folder, next to `server.py`. |
| `web_search` returns `401` | The API key is wrong or was revoked. |
| `web_search` returns a zone error | Check `BRIGHTDATA_SERP_ZONE`: the zone must exist and be a **SERP API** zone. |
| Server shows **failed** in `/mcp`, or ingest fails with a lock error | Qdrant local mode allows **one process at a time** on `qdrant_data/`. Close the Inspector, other clients, or the server, then retry. |
| `Collection knowledge_base not found` | Run `uv run ingest.py` first. |
| The agent uses its own web search instead of `web_search` | Name the server in your question: *"Using the agentic-rag tools, …"*. |
| Some links look like `google.com/goto?url=…` | Google returns some results as redirect links. They still open the right page. |

> **Proxy access isn't needed.** Bright Data also offers proxy-based access to SERP zones, with a username and password. This project uses the HTTP API with an API key instead, which avoids installing Bright Data's SSL certificate.

---

## 🙏 Acknowledgements

Inspired by the *"MCP-powered Agentic RAG using Bright Data and Qdrant"* project from [Daily Dose of Data Science](https://join.dailydoseofds.com). This version uses the `mcp` 2.x SDK, Qdrant local mode with FastEmbed, and Bright Data's HTTP API.
