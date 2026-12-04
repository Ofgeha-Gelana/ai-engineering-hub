from pathlib import Path

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

COLLECTION = "knowledge_base"
DB_PATH = Path(__file__).parent / "qdrant_data"  # same folder as server.py, whatever the cwd
MODEL = "BAAI/bge-small-en-v1.5"  # small, fast, 384-dim vectors

DOCUMENTS = [
    "MCP (Model Context Protocol) is an open standard that lets AI apps connect to tools and data sources.",
    "An MCP server exposes tools, resources and prompts; an MCP client discovers and calls them.",
    "Qdrant is a vector database that stores embeddings and searches them by similarity.",
    "RAG (retrieval-augmented generation) fetches relevant text and gives it to the LLM as context.",
    "Agentic RAG lets the model decide which source to query, such as a vector DB or the web.",
    "Bright Data provides web scraping and SERP APIs that return search engine results.",
]


def main():
    embedder = TextEmbedding(MODEL)
    vectors = list(embedder.embed(DOCUMENTS))

    client = QdrantClient(path=str(DB_PATH))

    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        COLLECTION,
        vectors_config=VectorParams(size=len(vectors[0]), distance=Distance.COSINE),
    )

    client.upsert(
        COLLECTION,
        points=[
            PointStruct(id=i, vector=vec.tolist(), payload={"text": doc})
            for i, (doc, vec) in enumerate(zip(DOCUMENTS, vectors))
        ],
    )
    print(f"Stored {len(DOCUMENTS)} documents in '{COLLECTION}'")


if __name__ == "__main__":
    main()