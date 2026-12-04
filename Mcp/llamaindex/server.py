import sqlite3
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer   # mcp 2.x name for what was FastMCP in 1.x

mcp = MCPServer("sqlite-demo")
DB_PATH = Path(__file__).parent / "demo.db"   # next to this file, whatever the cwd


def init_db():
    with sqlite3.connect(DB_PATH) as conn:      # opens demo.db (creates the file if missing)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS people (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE,      -- NOCASE: 'doctor' = 'Doctor'
                age INTEGER,
                profession TEXT COLLATE NOCASE
            )
        """)                                     # IF NOT EXISTS: safe to run on every start
        conn.commit()


@mcp.tool()
def add_data(query: str) -> bool:
    """Add a record to the people table using an SQL INSERT query.
    Table: people(id INTEGER PRIMARY KEY, name TEXT, age INTEGER, profession TEXT)
    Example: INSERT INTO people (name, age, profession) VALUES ('Ana', 30, 'Engineer')"""
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(query)                  # run the SQL the LLM wrote
            conn.commit()                        # save it to disk
        return True
    except sqlite3.Error as e:                   # bad SQL shouldn't crash the server
        print(f"add_data failed: {e}", file=sys.stderr)   # stdout is reserved for MCP in stdio mode
        return False


@mcp.tool()
def read_data(query: str = "SELECT * FROM people") -> list[dict]:
    """Read records from the people table using an SQL SELECT query.
    Table: people(id INTEGER PRIMARY KEY, name TEXT, age INTEGER, profession TEXT)"""
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row         # rows behave like dicts: row["name"]
            rows = conn.execute(query).fetchall()
            return [dict(row) for row in rows]     # e.g. [{'id': 1, 'name': 'Ana', 'age': 30, ...}]
    except sqlite3.Error as e:
        print(f"read_data failed: {e}", file=sys.stderr)
        return []


if __name__ == "__main__":
    init_db()
    # `python server.py`          -> SSE server at http://127.0.0.1:8000/sse (for any client)
    # `python server.py --stdio`  -> stdio mode, used when client.py launches the server itself
    mcp.run(transport="stdio" if "--stdio" in sys.argv else "sse")
