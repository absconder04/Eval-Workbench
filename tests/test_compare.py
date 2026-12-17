"""Tests for compare_runs. Fake models answer, so no real calls are made."""
import json

import pytest

from workbench.compare import compare_runs
from workbench.db import connect, init_db
from workbench.prompts import save_prompt_version
from workbench.runs import run_eval
from workbench.testsets import import_testset

CASES = [
    {"id": "e001", "input": "I was charged twice.", "expected": "billing", "category": "normal"},
    {"id": "e002", "input": "App crashes on login.", "expected": "bug", "category": "normal"},
    {"id": "e003", "input": "Please add dark mode.", "expected": "feature_request", "category": "normal"},
    {"id": "e004", "input": "refund pls", "expected": "billing", "category": "short"},
]


def fake_model(answers):
    """A stand-in for call_model: answers from a dict {email text: label}, else 'billing'."""
    def call(prompt, model, effort, max_tokens):
        email = prompt.split("Email: ", 1)[1]
        return {"text": answers.get(email, "billing"), "latency_ms": 10,
                "input_tokens": 50, "output_tokens": 2, "error": None}
    return call


@pytest.fixture
def setup(tmp_path):
    """A database with the 4 cases and two prompt versions. Returns (conn, prompt_v1, prompt_v2, testset_id, tmp_path)."""
    conn = connect(":memory:")
    init_db(conn)
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(CASES), encoding="utf-8")
    testset_id = import_testset(conn, path, "emails")["testset_id"]
    v1 = save_prompt_version(conn, "classifier", "Classify.\nEmail: {input}")["prompt_id"]
    v2 = save_prompt_version(conn, "classifier", "Classify carefully.\nEmail: {input}")["prompt_id"]
    return conn, v1, v2, testset_id, tmp_path


# Run A: e001 right, e002 right, e003 wrong, e004 right  -> 3/4
# Run B: e001 right, e002 wrong, e003 right, e004 right  -> 3/4
ANSWERS_A = {"App crashes on login.": "bug"}
ANSWERS_B = {"Please add dark mode.": "feature_request"}


def test_sorts_cases_into_four_lists(setup):
    conn, v1, v2, testset_id, _ = setup
    a = run_eval(conn, v1, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS_A))["run_id"]
    b = run_eval(conn, v2, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS_B))["run_id"]
    result = compare_runs(conn, a, b)
    assert result["counts"] == {"both_pass": 2, "both_fail": 0, "regressions": 1, "improvements": 1}
    assert result["both_pass"] == ["e001", "e004"]
    [regression] = result["regressions"]
    assert (regression["case_id"], regression["expected"]) == ("e002", "bug")
    assert (regression["output_a"], regression["output_b"]) == ("bug", "billing")
    assert result["improvements"][0]["case_id"] == "e003"


def test_overall_and_per_category_accuracy(setup):
    conn, v1, v2, testset_id, _ = setup
    a = run_eval(conn, v1, testset_id, "claude-haiku-5-5", call=fake_model({}))["run_id"]
    b = run_eval(conn, v2, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS_A))["run_id"]
    result = compare_runs(conn, a, b)
    assert result["testset"] == "emails v1"
    assert (result["run_a"]["prompt"], result["run_b"]["prompt"]) == ("classifier v1", "classifier v2")
    assert (result["run_a"]["accuracy"], result["run_b"]["accuracy"]) == (0.5, 0.75)
    assert result["difference"] == 0.25
    by_category = {row["category"]: row for row in result["by_category"]}
    assert by_category["normal"]["num_cases"] == 3
    assert by_category["normal"]["accuracy_a"] == pytest.approx(1 / 3)
    assert by_category["normal"]["accuracy_b"] == pytest.approx(2 / 3)
    assert by_category["short"]["difference"] == 0.0


def test_refuses_runs_on_different_test_sets(setup):
    conn, v1, _, testset_id, tmp_path = setup
    other = tmp_path / "other.json"
    other.write_text(json.dumps(CASES[:2]), encoding="utf-8")
    other_id = import_testset(conn, other, "emails")["testset_id"]
    a = run_eval(conn, v1, testset_id, "claude-haiku-5-5", call=fake_model({}))["run_id"]
    b = run_eval(conn, v1, other_id, "claude-haiku-5-5", call=fake_model({}))["run_id"]
    with pytest.raises(ValueError, match="same test set"):
        compare_runs(conn, a, b)


def test_unknown_run(setup):
    conn, v1, _, testset_id, _ = setup
    a = run_eval(conn, v1, testset_id, "claude-haiku-5-5", call=fake_model({}))["run_id"]
    with pytest.raises(ValueError, match="no run with id 99"):
        compare_runs(conn, a, 99)


def test_unfinished_run_counts_missing_cases_as_wrong(setup):
    conn, v1, v2, testset_id, _ = setup
    a = run_eval(conn, v1, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS_A))["run_id"]
    calls = []

    def crashes_after_two(prompt, *args):
        if len(calls) == 2:
            raise RuntimeError("boom")
        calls.append(prompt)
        return fake_model(ANSWERS_A)(prompt, *args)

    with pytest.raises(RuntimeError):
        run_eval(conn, v2, testset_id, "claude-haiku-5-5", call=crashes_after_two)
    b = conn.execute("SELECT MAX(id) FROM runs").fetchone()[0]

    result = compare_runs(conn, a, b)
    assert result["run_b"]["status"] == "failed"
    assert result["run_b"]["correct"] == 2  # e001 and e002 finished, e003/e004 never ran
    assert [r["case_id"] for r in result["regressions"]] == ["e004"]
    assert result["regressions"][0]["output_b"] is None


def test_failed_calls_are_shown_as_errors(setup):
    conn, v1, v2, testset_id, _ = setup
    a = run_eval(conn, v1, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS_A))["run_id"]

    def fails_on_crash_email(prompt, *args):
        if "App crashes" in prompt:
            return {"text": None, "latency_ms": 10, "input_tokens": 50, "output_tokens": 0,
                    "error": "exceeded the output token maximum"}
        return fake_model(ANSWERS_A)(prompt, *args)

    b = run_eval(conn, v2, testset_id, "claude-haiku-5-5", call=fails_on_crash_email)["run_id"]
    result = compare_runs(conn, a, b)
    assert (result["run_a"]["errors"], result["run_b"]["errors"]) == (0, 1)
    [regression] = result["regressions"]
    assert (regression["case_id"], regression["output_b"]) == ("e002", None)
    assert regression["error_b"] == "exceeded the output token maximum"
    assert regression["error_a"] is None
