"""Run a prompt version over every case of a test set, and score the answers."""

from workbench.models import call_model
from workbench.prompts import PLACEHOLDER
from workbench.scorers import exact_match


def fill_template(template, text):
    """Put the case's text where {input} is.

    We use replace(), not format(): format() crashes on any other { } in the
    prompt, such as a JSON example.
    """
    return template.replace(PLACEHOLDER, text)


def run_eval(conn, prompt_id, testset_id, model, effort="low", max_tokens=1024, call=call_model):
    """Run one evaluation, one case at a time. Returns a summary dict.

    Each case's result and score are saved as soon as they arrive, so a crash
    halfway keeps the work done so far. `call` is swapped for a fake in tests.
    """
    # Check first, save later: a run must point at a real prompt and test set.
    prompt = conn.execute("SELECT template FROM prompts WHERE id = ?", (prompt_id,)).fetchone()
    if prompt is None:
        raise ValueError(f"There is no prompt with id {prompt_id}.")
    cases = conn.execute(
        "SELECT id, input, expected FROM test_cases WHERE testset_id = ? ORDER BY id",
        (testset_id,),
    ).fetchall()
    if not cases:
        raise ValueError(f"There is no test set with id {testset_id}, or it has no cases.")

    # Record the run and all its settings before calling the model (reproducibility).
    with conn:
        run_id = conn.execute(
            "INSERT INTO runs (prompt_id, testset_id, model, effort, max_tokens, status, started_at)"
            " VALUES (?, ?, ?, ?, ?, 'running', datetime('now'))",
            (prompt_id, testset_id, model, effort, max_tokens),
        ).lastrowid

    correct = 0
    errors = 0
    try:
        for case in cases:
            answer = call(fill_template(prompt["template"], case["input"]), model, effort, max_tokens)
            score, rationale = exact_match(case["expected"], answer["text"])
            correct += score == 1.0
            errors += answer["error"] is not None

            with conn:  # the result and its score are saved together
                conn.execute(
                    "INSERT INTO results (run_id, case_id, output, latency_ms, input_tokens,"
                    " output_tokens, error) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (run_id, case["id"], answer["text"], answer["latency_ms"],
                     answer["input_tokens"], answer["output_tokens"], answer["error"]),
                )
                conn.execute(
                    "INSERT INTO scores (run_id, case_id, method, score, rationale)"
                    " VALUES (?, ?, 'exact_match', ?, ?)",
                    (run_id, case["id"], score, rationale),
                )
    except BaseException:
        # Something unexpected (a bug, or Ctrl+C): mark the run failed, then stop.
        finish_run(conn, run_id, "failed")
        raise

    # If not a single call worked (e.g. not logged in), the run tells us nothing.
    status = "failed" if errors == len(cases) else "done"
    finish_run(conn, run_id, status)

    return {
        "run_id": run_id,
        "status": status,
        "num_cases": len(cases),
        "correct": correct,
        "errors": errors,
        "accuracy": correct / len(cases),
    }


def finish_run(conn, run_id, status):
    with conn:
        conn.execute(
            "UPDATE runs SET status = ?, finished_at = datetime('now') WHERE id = ?",
            (status, run_id),
        )
