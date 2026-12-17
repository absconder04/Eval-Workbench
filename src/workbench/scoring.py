"""Score the saved answers of a finished (or half-finished) run with any scorer.

run_eval already scores every answer with exact_match while it runs. This file
lets us score the same saved answers again with another method later (rubric,
LLM judge) without calling the model under test again.
"""

from workbench.scorers import get_scorer


def score_outputs(conn, run_id, method):
    """Score every saved answer of `run_id` with the scorer called `method`.

    Cases that already have a score for this method are skipped, so running it
    twice never changes old scores and never pays for a judge call twice.
    Cases the run never reached have no answer yet and are not scored.
    Returns a summary dict.
    """
    scorer = get_scorer(method)  # unknown method -> ValueError before anything happens
    if conn.execute("SELECT 1 FROM runs WHERE id = ?", (run_id,)).fetchone() is None:
        raise ValueError(f"There is no run with id {run_id}.")

    # Every saved answer of this run, with its test case, and whether it already has this score.
    rows = conn.execute(
        """
        SELECT c.id AS case_id, c.input, c.expected, c.category, r.output,
               s.score AS old_score
        FROM results r
        JOIN test_cases c ON c.id = r.case_id
        LEFT JOIN scores s ON s.run_id = r.run_id AND s.case_id = r.case_id AND s.method = ?
        WHERE r.run_id = ?
        ORDER BY c.id
        """,
        (method, run_id),
    ).fetchall()

    newly_scored = 0
    total = 0.0
    for row in rows:
        if row["old_score"] is not None:
            total += row["old_score"]
            continue
        score, rationale = scorer(row, row["output"])
        with conn:  # save each score at once, so a crash keeps the work done so far
            conn.execute(
                "INSERT INTO scores (run_id, case_id, method, score, rationale) VALUES (?, ?, ?, ?, ?)",
                (run_id, row["case_id"], method, score, rationale),
            )
        newly_scored += 1
        total += score

    num_cases = conn.execute(
        "SELECT COUNT(*) FROM test_cases WHERE testset_id = (SELECT testset_id FROM runs WHERE id = ?)",
        (run_id,),
    ).fetchone()[0]

    return {
        "run_id": run_id,
        "method": method,
        "answers": len(rows),
        "newly_scored": newly_scored,
        "already_scored": len(rows) - newly_scored,
        "not_reached": num_cases - len(rows),
        # Average over the answers we have. Failed calls score 0, so they pull it down.
        "mean_score": total / len(rows) if rows else None,
    }
