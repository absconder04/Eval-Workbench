"""Checks on the real test set files in data/ (D18, D19, D22, D24).

These tests read the actual JSON files, so they fail if someone edits a file by
mistake, breaks the label balance, or writes a label the scorer can't match.
"""

import collections
import json
from pathlib import Path

import pytest

from workbench.db import connect, init_db
from workbench.hashing import content_id
from workbench.testsets import import_testset, validate_cases

DATA = Path(__file__).resolve().parent.parent / "data"
V1_PATH = DATA / "emails_v1.json"
V2_PATH = DATA / "emails_v2.json"

LABELS = {"billing", "bug", "feature_request"}  # D18: lowercase English only

# D22 + D24: v1 is never edited after use. This is its content hash; if the test
# below fails, emails_v1.json was changed. Undo the change and put fixes in a new version.
V1_HASH = "e5eba623ed2c"
# D25: v2 is locked too, from its first run on 2026-12-17.
V2_HASH = "e8b417e993c7"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def label_counts(cases):
    return collections.Counter(case["expected"] for case in cases)


@pytest.mark.parametrize("path", [V1_PATH, V2_PATH], ids=["v1", "v2"])
def test_file_is_valid(path):
    # The same check import_testset runs: required fields present, no repeated ids.
    validate_cases(load(path))


@pytest.mark.parametrize("path", [V1_PATH, V2_PATH], ids=["v1", "v2"])
def test_only_known_labels(path):
    # A typo such as "Bug" or "feature request" could never be matched by exact_match.
    assert set(label_counts(load(path))) == LABELS


def test_v1_is_unchanged():
    assert content_id(load(V1_PATH)) == V1_HASH


def test_v2_is_unchanged():
    assert content_id(load(V2_PATH)) == V2_HASH


def test_v2_starts_with_v1_unchanged():
    v1, v2 = load(V1_PATH), load(V2_PATH)
    assert v2[: len(v1)] == v1


def test_v2_new_emails_use_new_ids():
    # Ids are never reused (D19): every new email comes after e060.
    v1, v2 = load(V1_PATH), load(V2_PATH)
    old_ids = {case["id"] for case in v1}
    for case in v2[len(v1):]:
        assert case["id"] not in old_ids
        assert case["id"].startswith("e") and int(case["id"][1:]) > 60, case["id"]


def test_v2_is_balanced():
    v1, v2 = load(V1_PATH), load(V2_PATH)
    assert label_counts(v2) == {label: 40 for label in LABELS}
    assert label_counts(v2[len(v1):]) == {label: 20 for label in LABELS}


def test_v2_imports_as_version_2_after_v1():
    conn = connect(":memory:")
    init_db(conn)
    first = import_testset(conn, V1_PATH, "support-emails")
    second = import_testset(conn, V2_PATH, "support-emails")
    assert (first["version"], first["num_cases"]) == (1, 60)
    assert (second["version"], second["num_cases"]) == (2, 120)
    assert second["testset_id"] != first["testset_id"]
