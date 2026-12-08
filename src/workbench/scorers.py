"""Scorers: decide how good one model answer is, as a number from 0.0 to 1.0.

Every scorer returns (score, rationale). The rationale is a short reason we
can show next to a wrong answer. LLM-judge scorers come in Phase 3.
"""


def normalise(text):
    """Make harmless differences disappear: ' Billing.\\n' -> 'billing'."""
    text = text.strip().lower()
    if text.endswith("."):
        text = text[:-1].rstrip()
    return text


def exact_match(expected, output):
    """1.0 if the answer equals the expected label after normalising, else 0.0."""
    if output is None:
        return 0.0, "no answer (the model call failed)"
    if normalise(output) == normalise(expected):
        return 1.0, "match"
    # Cut very long answers so the rationale stays readable.
    return 0.0, f"expected {expected!r}, got {output.strip()[:100]!r}"
