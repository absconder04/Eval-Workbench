"""The MCP server: thin tools that open the database and call our plain functions."""
import logging

from mcp.server.mcpserver import MCPServer

from workbench.db import connect, init_db
from workbench.runs import list_runs as list_runs_from_db

# IMPORTANT: never use print() in this file. Claude Desktop talks to the
# server through the same channel print() writes to, so a print breaks the
# connection. Write log messages with logging instead.
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("workbench")

mcp = MCPServer("eval-workbench")


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two whole numbers and return the sum.

    Use this whenever the user asks to add two numbers.
    """
    log.info("add called with a=%s b=%s", a, b)
    return a + b


@mcp.tool()
def list_runs(limit: int = 20) -> list[dict]:
    """List the most recent evaluation runs, newest first.

    Each run shows its run ID, prompt version, test set version, model, effort,
    status (running / done / failed), accuracy (correct / all cases) and start
    and finish times (UTC). Use this when the user asks which runs exist, what
    a run scored, or which run IDs to compare.
    """
    conn = connect()
    try:
        init_db(conn)  # a fresh laptop has no tables yet
        return list_runs_from_db(conn, limit)
    finally:
        conn.close()


if __name__ == "__main__":
    mcp.run()