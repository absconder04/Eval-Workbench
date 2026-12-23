from workbench.scorers import exact_match


def test_same_label_scores_1():
    assert exact_match("billing", "billing") == (1.0, "match")


def test_case_spaces_and_full_stop_are_ignored():
    assert exact_match("feature_request", "  Feature_Request.\n")[0] == 1.0


def test_different_label_scores_0_with_reason():
    score, rationale = exact_match("bug", "billing")
    assert score == 0.0
    assert "expected 'bug'" in rationale and "'billing'" in rationale


def test_extra_words_are_not_a_match():
    # The prompt asks for the label only, so a chatty answer counts as wrong.
    assert exact_match("bug", "The label is bug")[0] == 0.0


def test_missing_answer_scores_0():
    score, rationale = exact_match("bug", None)
    assert score == 0.0
    assert "failed" in rationale


# ---- Phase 3: the scorer interface and score_outputs ----

import json

import pytest

from workbench import scorers
from workbench.db import connect, init_db
from workbench.prompts import save_prompt_version
from workbench.runs import run_eval
from workbench.scorers import FAILED_CALL, SCORERS, score_outputs
from workbench.testsets import import_testset

CASES = [
    {"id": "e001", "input": "I was charged twice.", "expected": "billing", "category": "normal", "tags": ["money"]},
    {"id": "e002", "input": "The app crashes.", "expected": "bug", "category": "normal"},
    {"id": "e003", "input": "Please add dark mode.", "expected": "feature_request", "category": "short"},
]
# e001 right, e002 wrong, e003 fails (no answer).
ANSWERS = {"I was charged twice.": ("billing", None), "The app crashes.": ("billing", None),
           "Please add dark mode.": (None, "usage limit reached")}


def fake_call(prompt, model, effort, max_tokens):
    text, error = ANSWERS[prompt.split("Email: ", 1)[1]]
    return {"text": text, "latency_ms": 5, "input_tokens": 10, "output_tokens": 1, "error": error}


@pytest.fixture
def finished_run(tmp_path):
    """A database with one finished run of the 3 cases. Returns (conn, run_id)."""
    conn = connect(":memory:")
    init_db(conn)
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(CASES), encoding="utf-8")
    testset_id = import_testset(conn, path, "emails")["testset_id"]
    prompt_id = save_prompt_version(conn, "classifier", "Classify.\n\nEmail: {input}")["prompt_id"]
    run_id = run_eval(conn, prompt_id, testset_id, "fake-model", call=fake_call)["run_id"]
    return conn, run_id


def saved_scores(conn, run_id, method):
    rows = conn.execute(
        "SELECT c.case_key, s.score, s.rationale FROM scores s JOIN test_cases c ON c.id = s.case_id"
        " WHERE s.run_id = ? AND s.method = ? ORDER BY c.case_key", (run_id, method)).fetchall()
    return [tuple(row) for row in rows]


def test_exact_match_scorer_follows_the_interface():
    case = {"case_key": "e1", "input": "x", "expected": "bug", "category": "normal", "tags": None}
    assert SCORERS["exact_match"](case, "Bug.") == (1.0, "match")


def test_score_outputs_rescores_a_run_like_run_eval_did(finished_run):
    conn, run_id = finished_run
    before = saved_scores(conn, run_id, "exact_match")
    with conn:
        conn.execute("DELETE FROM scores WHERE run_id = ?", (run_id,))
    result = score_outputs(conn, run_id, "exact_match")
    assert (result["num_results"], result["scored"], result["skipped"]) == (3, 3, 0)
    assert result["mean_score"] == pytest.approx(1 / 3)
    assert saved_scores(conn, run_id, "exact_match") == before  # same scores and reasons


def test_score_outputs_twice_skips_and_changes_nothing(finished_run):
    conn, run_id = finished_run
    before = saved_scores(conn, run_id, "exact_match")
    result = score_outputs(conn, run_id)  # run_eval already scored every case
    assert (result["scored"], result["skipped"]) == (0, 3)
    assert saved_scores(conn, run_id, "exact_match") == before


def test_new_method_gets_full_case_and_failed_calls_skip_the_scorer(finished_run, monkeypatch):
    conn, run_id = finished_run
    seen = []

    def spy(case, output):
        seen.append((case, output))
        return 0.5, "spy"

    monkeypatch.setitem(scorers.SCORERS, "spy", spy)
    result = score_outputs(conn, run_id, "spy")
    assert result["scored"] == 3
    # The scorer saw only the 2 real answers, never the failed call.
    assert [output for _, output in seen] == ["billing", "billing"]
    assert seen[0][0] == {"case_key": "e001", "input": "I was charged twice.", "expected": "billing",
                          "category": "normal", "tags": ["money"]}
    assert seen[1][0]["tags"] is None
    assert saved_scores(conn, run_id, "spy") == [("e001", 0.5, "spy"), ("e002", 0.5, "spy"), ("e003", 0.0, FAILED_CALL)]
    # The exact_match scores are untouched.
    assert len(saved_scores(conn, run_id, "exact_match")) == 3


def test_score_outputs_refuses_bad_input(finished_run):
    conn, run_id = finished_run
    with pytest.raises(ValueError, match="Unknown scoring method 'judge'.*exact_match"):
        score_outputs(conn, run_id, "judge")
    with pytest.raises(ValueError, match="no run with id 99"):
        score_outputs(conn, 99)
    with conn:
        conn.execute("UPDATE runs SET status = 'running' WHERE id = ?", (run_id,))
    with pytest.raises(ValueError, match="still running"):
        score_outputs(conn, run_id)


# ---- Phase 3 step 2: the rubric scorer ----

from workbench.hashing import content_id
from workbench.scorers import build_scorer, make_rubric_scorer

CASE = {"case_key": "e1", "input": "x", "expected": "bug", "category": "normal", "tags": None}


def rubric_score(rubric, output):
    return make_rubric_scorer(rubric)(CASE, output)


def test_rubric_each_check_passes_and_fails():
    assert rubric_score({"valid_json": True}, '{"label": "bug"}')[0] == 1.0
    assert rubric_score({"valid_json": True}, '```json\n{"label": "bug"}\n```')[0] == 0.0
    assert rubric_score({"max_words": 3}, "one two three")[0] == 1.0
    assert rubric_score({"max_words": 3}, "one two three four")[0] == 0.0
    assert rubric_score({"must_contain": ["Sorry", "refund"]}, "sorry, your REFUND is on its way")[0] == 1.0
    assert rubric_score({"must_contain": ["sorry", "refund"]}, "Your refund is on its way")[0] == 0.0
    assert rubric_score({"regex": "^(billing|bug)$"}, "bug")[0] == 1.0
    assert rubric_score({"regex": "^(billing|bug)$"}, "the label is bug")[0] == 0.0


def test_rubric_score_is_share_of_checks_with_reasons():
    rubric = {"max_words": 2, "must_contain": ["sorry", "refund"], "regex": "refund", "valid_json": True}
    # 2 words, contains both texts, regex found, but not JSON: 3 of 4 checks.
    assert rubric_score(rubric, "sorry, refund") == (0.75, "3/4 checks passed; failed: valid_json: not valid JSON")
    score, rationale = rubric_score(rubric, "We apologise for the delay")
    assert score == 0.0
    assert rationale.startswith("0/4 checks passed")
    assert "max_words: 5 words > 2" in rationale
    assert "must_contain: missing ['sorry', 'refund']" in rationale
    assert rubric_score({"max_words": 5}, "fine") == (1.0, "1/1 checks passed")


@pytest.mark.parametrize("rubric, message", [
    ({}, "non-empty dict"),
    (["max_words"], "non-empty dict"),
    ({"min_words": 3}, "Unknown rubric check"),
    ({"valid_json": False}, "must be true"),
    ({"max_words": 0}, "at least 1"),
    ({"max_words": True}, "at least 1"),
    ({"max_words": "5"}, "at least 1"),
    ({"must_contain": []}, "non-empty list"),
    ({"must_contain": "sorry"}, "non-empty list"),
    ({"must_contain": ["sorry", "  "]}, "non-empty list"),
    ({"regex": ""}, "non-empty text"),
    ({"regex": "(unclosed"}, "not a valid pattern"),
])
def test_bad_rubrics_are_refused(rubric, message):
    with pytest.raises(ValueError, match=message):
        make_rubric_scorer(rubric)


def test_build_scorer_checks_settings():
    with pytest.raises(ValueError, match="takes no settings"):
        build_scorer("exact_match", {"max_words": 3})
    with pytest.raises(ValueError, match="needs settings"):
        build_scorer("rubric")
    # The version is the rubric's hash, and key order doesn't change it.
    _, v1 = build_scorer("rubric", {"max_words": 3, "regex": "x"})
    _, v2 = build_scorer("rubric", {"regex": "x", "max_words": 3})
    assert v1 == v2 == content_id({"max_words": 3, "regex": "x"})


def test_score_outputs_with_rubric_saves_version(finished_run):
    conn, run_id = finished_run
    rubric = {"regex": "^(billing|bug|feature_request)$"}
    result = score_outputs(conn, run_id, "rubric", rubric)
    assert (result["scored"], result["version"]) == (3, content_id(rubric))
    assert result["mean_score"] == pytest.approx(2 / 3)  # 2 real answers pass, the failed call gets 0
    rows = conn.execute("SELECT DISTINCT judge_version FROM scores WHERE run_id = ? AND method = 'rubric'",
                        (run_id,)).fetchall()
    assert [row[0] for row in rows] == [content_id(rubric)]
    # exact_match scores keep no version.
    assert conn.execute("SELECT COUNT(*) FROM scores WHERE method = 'exact_match' AND judge_version IS NULL"
                        ).fetchone()[0] == 3


def test_same_rubric_again_skips_but_a_different_one_is_refused(finished_run):
    conn, run_id = finished_run
    score_outputs(conn, run_id, "rubric", {"max_words": 1})
    again = score_outputs(conn, run_id, "rubric", {"max_words": 1})
    assert (again["scored"], again["skipped"]) == (0, 3)
    with pytest.raises(ValueError, match="different settings"):
        score_outputs(conn, run_id, "rubric", {"max_words": 2})
    with pytest.raises(ValueError, match="needs settings"):
        score_outputs(conn, run_id, "rubric")
