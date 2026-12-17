"""Scorers: decide how good one model answer is, as a number from 0.0 to 1.0.

The common interface (Phase 3 step 1): every scorer is a function

    scorer(case, output) -> (score, rationale)

- case: one test case, anything that can be read like a dict with the keys
  "input", "expected" and "category" (a database row works too).
- output: the model's answer as text, or None when the model call failed.
- score: a number from 0.0 (worst) to 1.0 (best).
- rationale: a short reason we can show next to a low score.

Scorers are listed by name in SCORERS, so score_outputs(run_id, method) can
pick one by its name. Rubric and LLM-judge scorers join them in later steps.
"""


def normalise(text):
    """Make harmless differences disappear: ' Billing.\\n' -> 'billing'."""
    text = text.strip().lower()
    if text.endswith("."):
        text = text[:-1].rstrip()
    return text


def exact_match(case, output):
    """1.0 if the answer equals the case's expected label after normalising, else 0.0."""
    expected = case["expected"]
    if output is None:
        return 0.0, "no answer (the model call failed)"
    if normalise(output) == normalise(expected):
        return 1.0, "match"
    # Cut very long answers so the rationale stays readable.
    return 0.0, f"expected {expected!r}, got {output.strip()[:100]!r}"


# Every scorer, by the name stored in the scores table's "method" column.
SCORERS = {
    "exact_match": exact_match,
}


def get_scorer(method):
    """Return the scorer called `method`, or raise ValueError naming the ones that exist."""
    if method not in SCORERS:
        known = ", ".join(sorted(SCORERS))
        raise ValueError(f"Unknown scoring method {method!r}. Known methods: {known}.")
    return SCORERS[method]
