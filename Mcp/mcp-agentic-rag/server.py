import sys
from pathlib import Path

from fastembed import TextEmbedding
from mcp.server.mcpserver import MCPServer
from qdrant_client import QdrantClient

COLLECTION = "knowledge_base"
DB_PATH = Path(__file__).parent / "qdrant_data"
MODEL = "BAAI/bge-small-en-v1.5"  # must match the model used in ingest.py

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


if __name__ == "__main__":
    print("agentic-rag server starting (stdio)", file=sys.stderr)
    mcp.run(transport="stdio")
