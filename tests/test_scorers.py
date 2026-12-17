import pytest

from workbench.scorers import SCORERS, exact_match, get_scorer


def case(expected):
    """A minimal test case, shaped like the ones every scorer receives."""
    return {"input": "some email", "expected": expected, "category": "normal"}


def test_same_label_scores_1():
    assert exact_match(case("billing"), "billing") == (1.0, "match")


def test_case_spaces_and_full_stop_are_ignored():
    assert exact_match(case("feature_request"), "  Feature_Request.\n")[0] == 1.0


def test_different_label_scores_0_with_reason():
    score, rationale = exact_match(case("bug"), "billing")
    assert score == 0.0
    assert "expected 'bug'" in rationale and "'billing'" in rationale


def test_extra_words_are_not_a_match():
    # The prompt asks for the label only, so a chatty answer counts as wrong.
    assert exact_match(case("bug"), "The label is bug")[0] == 0.0


def test_missing_answer_scores_0():
    score, rationale = exact_match(case("bug"), None)
    assert score == 0.0
    assert "failed" in rationale


def test_scorers_are_found_by_name():
    assert get_scorer("exact_match") is exact_match


def test_unknown_scorer_names_the_known_ones():
    with pytest.raises(ValueError, match="exact_match"):
        get_scorer("vibes")


def test_every_scorer_follows_the_common_interface():
    # Every registered scorer takes (case, output) and returns (score 0-1, text),
    # also when the model call failed (output None).
    for method, scorer in SCORERS.items():
        for output in ["billing", None]:
            score, rationale = scorer(case("billing"), output)
            assert 0.0 <= score <= 1.0, method
            assert isinstance(rationale, str) and rationale, method
