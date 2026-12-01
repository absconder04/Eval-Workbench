import json

import pytest

from workbench.db import connect, init_db
from workbench.testsets import import_testset

CASES = [
    {"id": "e001", "input": "I was charged twice this month.", "expected": "billing", "category": "normal"},
    {"id": "e002", "input": "The app crashes when I open Settings.", "expected": "bug", "category": "normal"},
    {"id": "e003", "input": "Please add a dark mode.", "expected": "feature_request", "category": "normal"},
]


@pytest.fixture
def conn():
    conn = connect(":memory:")
    init_db(conn)
    return conn


def write_json(tmp_path, cases, filename="cases.json"):
    """Write cases to a JSON file inside pytest's temporary folder and return its path."""
    path = tmp_path / filename
    path.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    return path


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_import_stores_all_cases(conn, tmp_path):
    result = import_testset(conn, write_json(tmp_path, CASES), "emails")
    assert result["num_cases"] == 3
    assert result["version"] == 1
    assert result["already_existed"] is False
    assert count(conn, "test_cases") == 3


def test_importing_same_file_twice_does_not_duplicate(conn, tmp_path):
    path = write_json(tmp_path, CASES)
    first = import_testset(conn, path, "emails")
    second = import_testset(conn, path, "emails")
    assert second["testset_id"] == first["testset_id"]
    assert second["already_existed"] is True
    assert count(conn, "testsets") == 1
    assert count(conn, "test_cases") == 3


def test_changed_email_gives_new_version(conn, tmp_path):
    first = import_testset(conn, write_json(tmp_path, CASES, "v1.json"), "emails")

    changed = [dict(case) for case in CASES]  # copy, so CASES stays untouched
    changed[0]["input"] = "I was charged three times this month."
    second = import_testset(conn, write_json(tmp_path, changed, "v2.json"), "emails")

    assert second["testset_id"] != first["testset_id"]
    assert second["version"] == 2
    assert second["already_existed"] is False


def test_missing_expected_raises(conn, tmp_path):
    broken = [dict(case) for case in CASES]
    del broken[1]["expected"]
    with pytest.raises(ValueError, match="e002.*expected"):
        import_testset(conn, write_json(tmp_path, broken), "emails")
    assert count(conn, "testsets") == 0  # nothing was saved


def test_repeated_id_raises(conn, tmp_path):
    broken = [dict(case) for case in CASES]
    broken[2]["id"] = "e001"
    with pytest.raises(ValueError, match="e001.*more than once"):
        import_testset(conn, write_json(tmp_path, broken), "emails")
    assert count(conn, "testsets") == 0
