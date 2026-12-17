"""Tests for score_outputs: scoring a run's saved answers again, by method name."""
import pytest

from workbench import scorers
from workbench.scoring import score_outputs
from workbench.runs import run_eval
from test_runs import ANSWERS, fake_model, setup  # noqa: F401  (setup is a fixture)


def test_score_outputs_skips_cases_already_scored(setup):
    conn, prompt_id, testset_id = setup
    run_id = run_eval(conn, prompt_id, testset_id, "fake", call=fake_model(ANSWERS))["run_id"]

    # run_eval already scored all 4 answers with exact_match, so nothing is new.
    summary = score_outputs(conn, run_id, "exact_match")
    assert (summary["answers"], summary["newly_scored"], summary["already_scored"]) == (4, 0, 4)
    assert summary["mean_score"] == 0.75
    assert conn.execute("SELECT COUNT(*) FROM scores").fetchone()[0] == 4  # no duplicates


def test_score_outputs_with_another_method(setup, monkeypatch):
    conn, prompt_id, testset_id = setup
    run_id = run_eval(conn, prompt_id, testset_id, "fake", call=fake_model(ANSWERS))["run_id"]

    # A pretend scorer: full marks for any answer shorter than 4 letters.
    def short_answer(case, output):
        return (1.0, "short") if output and len(output) < 4 else (0.0, "long")

    monkeypatch.setitem(scorers.SCORERS, "short_answer", short_answer)

    first = score_outputs(conn, run_id, "short_answer")
    assert (first["newly_scored"], first["mean_score"]) == (4, 0.5)  # "bug" x2 short, "billing" x2 long
    again = score_outputs(conn, run_id, "short_answer")
    assert (again["newly_scored"], again["already_scored"], again["mean_score"]) == (0, 4, 0.5)

    # The exact_match scores are untouched: each method keeps its own scores.
    methods = conn.execute("SELECT method, COUNT(*) FROM scores GROUP BY method ORDER BY method").fetchall()
    assert [tuple(m) for m in methods] == [("exact_match", 4), ("short_answer", 4)]


def test_score_outputs_after_a_crash_counts_cases_not_reached(setup):
    conn, prompt_id, testset_id = setup
    calls = 0

    def crash_on_third(prompt, model, effort, max_tokens):
        nonlocal calls
        calls += 1
        if calls == 3:
            raise KeyboardInterrupt
        return {"text": "billing", "latency_ms": 1, "input_tokens": 1, "output_tokens": 1, "error": None}

    with pytest.raises(KeyboardInterrupt):
        run_eval(conn, prompt_id, testset_id, "fake", call=crash_on_third)
    run_id = conn.execute("SELECT MAX(id) FROM runs").fetchone()[0]

    summary = score_outputs(conn, run_id, "exact_match")
    assert (summary["answers"], summary["not_reached"]) == (2, 2)


def test_score_outputs_unknown_method_or_run(setup):
    conn, prompt_id, testset_id = setup
    with pytest.raises(ValueError, match="Unknown scoring method"):
        score_outputs(conn, 1, "vibes")
    with pytest.raises(ValueError, match="no run with id 99"):
        score_outputs(conn, 99, "exact_match")
