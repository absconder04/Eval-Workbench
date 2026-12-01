from workbench.db import connect, init_db

EXPECTED_TABLES = {
    "testsets",
    "test_cases",
    "prompts",
    "runs",
    "results",
    "scores",
    "human_labels",
}


def table_names(conn):
    # sqlite_master is SQLite's own list of everything in the database.
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {row["name"] for row in rows}


def test_init_db_creates_all_tables():
    conn = connect(":memory:")  # a throwaway database that lives only in RAM
    init_db(conn)
    assert table_names(conn) == EXPECTED_TABLES


def test_init_db_can_run_twice():
    conn = connect(":memory:")
    init_db(conn)
    init_db(conn)  # must not raise "table already exists"
    assert table_names(conn) == EXPECTED_TABLES
