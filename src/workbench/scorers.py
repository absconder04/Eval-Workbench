"""Scorers: decide how good one model answer is, as a number from 0.0 to 1.0.

The scorer interface (Phase 3): every scorer is a function

    scorer(case, output) -> (score, rationale)

- case: a dict with the test case's "case_key", "input", "expected",
  "category" and "tags" (a list, or None).
- output: the model's answer text (never None: score_outputs handles failed calls).
- score: a number from 0.0 (wrong) to 1.0 (right); rationale: a short reason.

SCORERS maps a method name (what goes in scores.method) to its scorer.
score_outputs() scores the saved answers of a finished run with one method,
without calling the model again. Rubric and LLM-judge scorers join later.
"""

import json

# The reason given when there is no answer to score.
FAILED_CALL = "no answer (the model call failed)"


def normalise(text):
    """Make harmless differences disappear: ' Billing.\\n' -> 'billing'."""
    text = text.strip().lower()
    if text.endswith("."):
        text = text[:-1].rstrip()
    return text


def exact_match(expected, output):
    """1.0 if the answer equals the expected label after normalising, else 0.0."""
    if output is None:
        return 0.0, FAILED_CALL
    if normalise(output) == normalise(expected):
        return 1.0, "match"
    # Cut very long answers so the rationale stays readable.
    return 0.0, f"expected {expected!r}, got {output.strip()[:100]!r}"


def exact_match_scorer(case, output):
    """exact_match in the scorer interface: compares with the case's expected label."""
    return exact_match(case["expected"], output)


# Method name -> scorer. A new scorer is added here and nowhere else.
SCORERS = {
    "exact_match": exact_match_scorer,
}


def score_outputs(conn, run_id, method="exact_match"):
    """Score every saved answer of a finished run with one method, and save the scores.

    Cases that already have a score for this method are skipped, so calling it
    twice is safe and never changes an existing score. A failed call (no
    answer) gets 0.0 without calling the scorer, so a judge never sees it.
    Returns a summary dict.
    """
    # Check first, save later.
    if method not in SCORERS:
        raise ValueError(f"Unknown scoring method {method!r}. Available: {', '.join(sorted(SCORERS))}.")
    scorer = SCORERS[method]
    run = conn.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise ValueError(f"There is no run with id {run_id}.")
    if run["status"] in ("pending", "running"):
        raise ValueError(f"Run {run_id} is still {run['status']}: score it after it has finished.")

    # Every saved answer of the run, with its test case, and whether this method scored it yet.
    rows = conn.execute(
        """
        SELECT r.case_id, r.output, c.case_key, c.input, c.expected, c.category, c.tags,
               s.score IS NOT NULL AS already_scored
        FROM results r
        JOIN test_cases c ON c.id = r.case_id
        LEFT JOIN scores s ON s.run_id = r.run_id AND s.case_id = r.case_id AND s.method = ?
        WHERE r.run_id = ?
        ORDER BY r.case_id
        """,
        (method, run_id),
    ).fetchall()

    scored = 0
    skipped = 0
    for row in rows:
        if row["already_scored"]:
            skipped += 1
            continue
        if row["output"] is None:
            score, rationale = 0.0, FAILED_CALL
        else:
            case = {
                "case_key": row["case_key"],
                "input": row["input"],
                "expected": row["expected"],
                "category": row["category"],
                "tags": json.loads(row["tags"]) if row["tags"] else None,
            }
            score, rationale = scorer(case, row["output"])
        with conn:  # each score is saved as soon as it is known
            conn.execute(
                "INSERT INTO scores (run_id, case_id, method, score, rationale) VALUES (?, ?, ?, ?, ?)",
                (run_id, row["case_id"], method, score, rationale),
            )
        scored += 1

    # The average over every saved answer for this method (new and old scores).
    mean = conn.execute(
        "SELECT AVG(score) FROM scores WHERE run_id = ? AND method = ?", (run_id, method)
    ).fetchone()[0]
    return {
        "run_id": run_id,
        "method": method,
        "num_results": len(rows),
        "scored": scored,
        "skipped": skipped,
        "mean_score": mean,
    }
