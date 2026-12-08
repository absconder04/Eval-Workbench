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
