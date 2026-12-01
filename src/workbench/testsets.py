"""Import a test set (a JSON file of test cases) into the database."""

import json
from pathlib import Path

from workbench.hashing import content_id

REQUIRED_FIELDS = ("id", "input", "expected", "category")


def validate_cases(cases):
    """Check the cases and raise ValueError on the first problem found."""
    if not isinstance(cases, list) or not cases:
        raise ValueError("The test set file must contain a non-empty JSON list of cases.")

    seen_ids = set()
    for position, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            raise ValueError(f"Case number {position} is not a JSON object ({{...}}).")

        # Name the case by its id if it has one, otherwise by its position in the file.
        label = f"case '{case['id']}'" if case.get("id") else f"case number {position}"

        for field in REQUIRED_FIELDS:
            value = case.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{label}: field '{field}' is missing or empty.")

        if case["id"] in seen_ids:
            raise ValueError(f"{label}: id '{case['id']}' is used more than once.")
        seen_ids.add(case["id"])


def import_testset(conn, path, name):
    """Read a JSON test set file and store it. Importing the same content twice is safe.

    Returns a dict: testset_id, name, version, num_cases, already_existed.
    """
    cases = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_cases(cases)  # check everything BEFORE touching the database

    content_hash = content_id(cases)

    # Same content imported before? Then return that test set and insert nothing.
    existing = conn.execute(
        "SELECT id, name, version FROM testsets WHERE content_hash = ?", (content_hash,)
    ).fetchone()
    if existing:
        num_cases = conn.execute(
            "SELECT COUNT(*) FROM test_cases WHERE testset_id = ?", (existing["id"],)
        ).fetchone()[0]
        return {
            "testset_id": existing["id"],
            "name": existing["name"],
            "version": existing["version"],
            "num_cases": num_cases,
            "already_existed": True,
        }

    # "with conn:" is ONE transaction: everything inside is saved together,
    # or, if anything fails, nothing is saved at all.
    with conn:
        version = conn.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM testsets WHERE name = ?", (name,)
        ).fetchone()[0]

        cursor = conn.execute(
            "INSERT INTO testsets (name, version, content_hash) VALUES (?, ?, ?)",
            (name, version, content_hash),
        )
        testset_id = cursor.lastrowid  # the id SQLite just gave the new row

        conn.executemany(
            "INSERT INTO test_cases (testset_id, case_key, input, expected, category, tags)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    testset_id,
                    case["id"],
                    case["input"],
                    case["expected"],
                    case["category"],
                    json.dumps(case["tags"], ensure_ascii=False) if "tags" in case else None,
                )
                for case in cases
            ],
        )

    return {
        "testset_id": testset_id,
        "name": name,
        "version": version,
        "num_cases": len(cases),
        "already_existed": False,
    }
