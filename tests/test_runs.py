"""Tests for run_eval. A fake model answers, so no real calls are made."""
import json

import pytest

from workbench.db import connect, init_db
from workbench.prompts import save_prompt_version
from workbench.runs import fill_template, get_case_detail, list_runs, run_eval
from workbench.testsets import import_testset

CASES = [
    {"id": "e001", "input": "I was charged twice this month.", "expected": "billing", "category": "normal"},
    {"id": "e002", "input": "The app crashes when I open Settings.", "expected": "bug", "category": "normal"},
    {"id": "e003", "input": "Please add a dark mode.", "expected": "feature_request", "category": "normal"},
    {"id": "e004", "input": "Refund please, wrong plan.", "expected": "billing", "category": "short"},
]
TEMPLATE = 'Classify as billing, bug or feature_request. Example: {"label": "bug"}\n\nEmail: {input}'


def fake_model(answers, error=None):
    """A stand-in for call_model: answers from a dict {email text: label}."""
    prompts = []

    def call(prompt, model, effort, max_tokens):
        prompts.append(prompt)
        email = prompt.split("Email: ", 1)[1]
        return {
            "text": None if error else answers.get(email, "billing"),
            "latency_ms": 10,
            "input_tokens": 50,
            "output_tokens": 2,
            "error": error,
        }

    call.prompts = prompts
    return call


@pytest.fixture
def setup(tmp_path):
    """A database with the 4 cases and one prompt. Returns (conn, prompt_id, testset_id)."""
    conn = connect(":memory:")
    init_db(conn)
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(CASES), encoding="utf-8")
    testset_id = import_testset(conn, path, "emails")["testset_id"]
    prompt_id = save_prompt_version(conn, "classifier", TEMPLATE)["prompt_id"]
    return conn, prompt_id, testset_id


# The fake gets e001 right ("billing"), e002 right, e003 wrong, e004 right: 3 of 4.
ANSWERS = {
    "The app crashes when I open Settings.": "bug",
    "Please add a dark mode.": "bug",
}


def test_fill_template_keeps_other_braces():
    assert fill_template(TEMPLATE, "hi").endswith('{"label": "bug"}\n\nEmail: hi')


def test_run_scores_every_case_and_reports_accuracy(setup):
    conn, prompt_id, testset_id = setup
    summary = run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS))
    assert summary["status"] == "done"
    assert summary["num_cases"] == 4
    assert summary["correct"] == 3
    assert summary["accuracy"] == 0.75
    assert conn.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 4
    assert conn.execute("SELECT COUNT(*) FROM scores WHERE method = 'exact_match'").fetchone()[0] == 4


def test_run_row_stores_all_settings(setup):
    conn, prompt_id, testset_id = setup
    summary = run_eval(conn, prompt_id, testset_id, "claude-sonnet-5-5", effort="medium",
                       max_tokens=300, call=fake_model(ANSWERS))
    run = conn.execute("SELECT * FROM runs WHERE id = ?", (summary["run_id"],)).fetchone()
    assert (run["prompt_id"], run["testset_id"]) == (prompt_id, testset_id)
    assert (run["model"], run["effort"], run["max_tokens"]) == ("claude-sonnet-5-5", "medium", 300)
    assert run["status"] == "done"
    assert run["started_at"] and run["finished_at"]


def test_wrong_answer_has_a_reason(setup):
    conn, prompt_id, testset_id = setup
    run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS))
    row = conn.execute(
        "SELECT s.score, s.rationale FROM scores s JOIN test_cases c ON c.id = s.case_id"
        " WHERE c.case_key = 'e003'"
    ).fetchone()
    assert row["score"] == 0.0
    assert "expected 'feature_request'" in row["rationale"]


def test_every_call_failing_marks_run_failed(setup):
    conn, prompt_id, testset_id = setup
    summary = run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5",
                       call=fake_model({}, error="Not logged in"))
    assert summary["status"] == "failed"
    assert summary["errors"] == 4
    assert summary["accuracy"] == 0.0
    # The errors are still saved, so we can see what went wrong.
    assert conn.execute("SELECT COUNT(*) FROM results WHERE error = 'Not logged in'").fetchone()[0] == 4


def test_crash_halfway_marks_run_failed_and_keeps_finished_cases(setup):
    conn, prompt_id, testset_id = setup
    good = fake_model(ANSWERS)

    def crashing(prompt, *args):
        if len(good.prompts) == 2:
            raise RuntimeError("boom")
        return good(prompt, *args)

    with pytest.raises(RuntimeError):
        run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=crashing)
    assert conn.execute("SELECT status FROM runs").fetchone()["status"] == "failed"
    assert conn.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 2


def test_unknown_prompt_raises_and_creates_no_run(setup):
    conn, _, testset_id = setup
    with pytest.raises(ValueError, match="prompt"):
        run_eval(conn, 999, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS))
    assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0


def test_list_runs_empty_database(setup):
    conn, _, _ = setup
    assert list_runs(conn) == []


def test_list_runs_shows_newest_first_with_accuracy(setup):
    conn, prompt_id, testset_id = setup
    first = run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS))
    second = run_eval(conn, prompt_id, testset_id, "claude-sonnet-5-5", effort="medium",
                      call=fake_model({}, error="Not logged in"))
    runs = list_runs(conn)
    assert [r["run_id"] for r in runs] == [second["run_id"], first["run_id"]]
    newest, oldest = runs
    assert oldest["prompt"] == "classifier v1"
    assert oldest["testset"] == "emails v1"
    assert (oldest["model"], oldest["status"]) == ("claude-haiku-5-5", "done")
    assert (oldest["correct"], oldest["num_cases"], oldest["accuracy"]) == (3, 4, 0.75)
    assert oldest["started_at"] and oldest["finished_at"]
    assert (newest["model"], newest["effort"], newest["status"]) == ("claude-sonnet-5-5", "medium", "failed")
    assert newest["accuracy"] == 0.0


def test_list_runs_respects_limit(setup):
    conn, prompt_id, testset_id = setup
    for _ in range(3):
        run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS))
    assert len(list_runs(conn, limit=2)) == 2


def test_case_detail_of_a_wrong_answer(setup):
    conn, prompt_id, testset_id = setup
    run_id = run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS))["run_id"]
    detail = get_case_detail(conn, run_id, "e003")
    assert (detail["case_id"], detail["category"], detail["prompt"]) == ("e003", "normal", "classifier v1")
    assert (detail["input"], detail["expected"], detail["output"]) == ("Please add a dark mode.", "feature_request", "bug")
    assert detail["prompt_sent"] == fill_template(TEMPLATE, "Please add a dark mode.")
    assert (detail["reached"], detail["error"], detail["latency_ms"]) == (True, None, 10)
    [score] = detail["scores"]
    assert (score["method"], score["score"]) == ("exact_match", 0.0)
    assert "expected 'feature_request'" in score["rationale"]


def test_case_detail_shows_the_error(setup):
    conn, prompt_id, testset_id = setup
    run_id = run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5",
                      call=fake_model({}, error="Not logged in"))["run_id"]
    detail = get_case_detail(conn, run_id, "e001")
    assert (detail["output"], detail["error"]) == (None, "Not logged in")


def test_case_detail_of_a_case_the_run_never_reached(setup):
    conn, prompt_id, testset_id = setup
    good = fake_model(ANSWERS)

    def crashing(prompt, *args):
        if len(good.prompts) == 2:
            raise RuntimeError("boom")
        return good(prompt, *args)

    with pytest.raises(RuntimeError):
        run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=crashing)
    detail = get_case_detail(conn, 1, "e004")
    assert (detail["run_status"], detail["reached"], detail["output"], detail["scores"]) == ("failed", False, None, [])


def test_case_detail_unknown_run_or_case(setup):
    conn, prompt_id, testset_id = setup
    run_id = run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=fake_model(ANSWERS))["run_id"]
    with pytest.raises(ValueError, match="no run with id 99"):
        get_case_detail(conn, 99, "e001")
    with pytest.raises(ValueError, match="no case with id 'e999'"):
        get_case_detail(conn, run_id, "e999")


def test_small_max_tokens_is_refused_before_any_run(setup):
    conn, prompt_id, testset_id = setup
    with pytest.raises(ValueError, match="at least 256"):
        run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", max_tokens=50, call=fake_model(ANSWERS))
    assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0
