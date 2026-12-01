"""Database helpers: open a connection to SQLite and create the tables."""

import os
import sqlite3
from pathlib import Path

# The folder this file lives in (src/workbench), and the project root two levels up.
PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent.parent

SCHEMA_PATH = PACKAGE_DIR / "schema.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "workbench.db"


def connect(db_path=None):
    """Open the database and return a connection.

    Where the database is, in order of priority:
      1. the db_path argument (tests pass ":memory:"),
      2. the WORKBENCH_DB environment variable,
      3. <project>/data/workbench.db.
    """
    if db_path is None:
        db_path = os.environ.get("WORKBENCH_DB") or DEFAULT_DB_PATH

    if str(db_path) != ":memory:":
        # Make sure the folder exists, otherwise SQLite cannot create the file.
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["name"]
    conn.execute("PRAGMA foreign_keys = ON")  # make SQLite enforce REFERENCES
    return conn


def init_db(conn):
    """Create all tables. Safe to run many times (CREATE TABLE IF NOT EXISTS)."""
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(schema)
    conn.commit()
