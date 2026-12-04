import os
import sys
from pathlib import Path
from urllib.parse import quote_plus

import requests
from dotenv import load_dotenv
from fastembed import TextEmbedding
from mcp.server.mcpserver import MCPServer
from qdrant_client import QdrantClient

COLLECTION = "knowledge_base"
DB_PATH = Path(__file__).parent / "qdrant_data"
MODEL = "BAAI/bge-small-en-v1.5"  # must match the model used in ingest.py

load_dotenv(Path(__file__).parent / ".env")
BRIGHTDATA_API_KEY = os.environ["BRIGHTDATA_API_KEY"]  # fail fast at startup if missing
BRIGHTDATA_SERP_ZONE = os.environ["BRIGHTDATA_SERP_ZONE"]

mcp = MCPServer("agentic-rag")

# Load once at startup: the model is slow to load, and only one process may open qdrant_data
embedder = TextEmbedding(MODEL)
qdrant = QdrantClient(path=str(DB_PATH))


@mcp.tool()
def search_knowledge_base(query: str, limit: int = 3) -> list[dict]:
    """Search the local knowledge base about MCP, RAG, vector databases and Qdrant.
    Use this FIRST for questions on these topics. If the results are empty or
    have low scores (below ~0.6), they are not relevant: use web_search instead."""
    vector = next(embedder.embed([query])).tolist()
    hits = qdrant.query_points(COLLECTION, query=vector, limit=limit).points
    return [{"score": round(h.score, 3), "text": h.payload["text"]} for h in hits]


@mcp.tool()
def web_search(query: str, limit: int = 5) -> list[dict]:
    """Search the web (Google) for current events or anything outside the
    local knowledge base. Use this when search_knowledge_base has no relevant results."""
    # brd_json=1 -> parsed JSON; gl/hl pin country and language (proxy locations vary per request)
    url = f"https://www.google.com/search?q={quote_plus(query)}&brd_json=1&gl=us&hl=en"
    try:
        resp = requests.post(
            "https://api.brightdata.com/request",
            headers={"Authorization": f"Bearer {BRIGHTDATA_API_KEY}"},
            json={"zone": BRIGHTDATA_SERP_ZONE, "url": url, "format": "raw"},
            timeout=30,
        )
        resp.raise_for_status()
        organic = resp.json().get("organic", [])
    except (requests.RequestException, ValueError) as e:
        print(f"web_search failed: {e}", file=sys.stderr)  # stdout is reserved for MCP messages
        return [{"error": str(e)}]
    return [
        {"title": r.get("title"), "link": r.get("link"), "snippet": r.get("description")}
        for r in organic[:limit]
    ]


if __name__ == "__main__":
    print("agentic-rag server starting (stdio)", file=sys.stderr)
    mcp.run(transport="stdio")
