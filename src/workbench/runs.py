"""Run a prompt version over every case of a test set, and score the answers."""

import json
from concurrent.futures import ThreadPoolExecutor

from workbench.models import MAX_CONCURRENT, call_model
from workbench.prompts import PLACEHOLDER
from workbench.scorers import exact_match

# The model's hidden thinking counts towards max_tokens, not just the label.
# Hard cases can think for ~200 tokens, so a small limit makes exactly those
# calls fail (and the CLI retries each one 4 times first).
MIN_MAX_TOKENS = 256


def fill_template(template, text):
    """Put the case's text where {input} is.

    We use replace(), not format(): format() crashes on any other { } in the
    prompt, such as a JSON example.
    """
    return template.replace(PLACEHOLDER, text)


def create_run(conn, prompt_id, testset_id, model, effort="low", max_tokens=1024):
    """Check the settings and save a new run row (status 'running'). Returns its run ID.

    Nothing calls the model here, so this is quick: the MCP tool returns this
    ID at once and does the calls in the background with execute_run.
    """
    # Check first, save later: sensible settings, a real prompt and a real test set.
    if max_tokens < MIN_MAX_TOKENS:
        raise ValueError(
            f"max_tokens must be at least {MIN_MAX_TOKENS} (got {max_tokens}): the model's "
            "thinking counts towards it, so a small limit makes the hardest cases fail."
        )
    if conn.execute("SELECT 1 FROM prompts WHERE id = ?", (prompt_id,)).fetchone() is None:
        raise ValueError(f"There is no prompt with id {prompt_id}.")
    if conn.execute("SELECT 1 FROM test_cases WHERE testset_id = ? LIMIT 1", (testset_id,)).fetchone() is None:
        raise ValueError(f"There is no test set with id {testset_id}, or it has no cases.")

    # Record the run and all its settings before calling the model (reproducibility).
    with conn:
        return conn.execute(
            "INSERT INTO runs (prompt_id, testset_id, model, effort, max_tokens, status, started_at)"
            " VALUES (?, ?, ?, ?, ?, 'running', datetime('now'))",
            (prompt_id, testset_id, model, effort, max_tokens),
        ).lastrowid


def execute_run(conn, run_id, call=call_model, workers=None):
    """Call the model on every case of a saved run, several at a time. Returns a summary dict.

    Every setting is read back from the run row, so what runs is exactly what
    was saved. Up to `workers` cases (default MAX_CONCURRENT) are asked at the
    same time by helper threads; only this thread writes to the database, in
    case order, so each answer is saved as soon as it and the ones before it
    have arrived. A crash halfway keeps the work saved so far. `call` is a
    fake in tests.
    """
    run = conn.execute(
        "SELECT runs.testset_id, runs.model, runs.effort, runs.max_tokens, prompts.template"
        " FROM runs JOIN prompts ON prompts.id = runs.prompt_id WHERE runs.id = ?",
        (run_id,),
    ).fetchone()
    cases = conn.execute(
        "SELECT id, input, expected FROM test_cases WHERE testset_id = ? ORDER BY id",
        (run["testset_id"],),
    ).fetchall()

    def ask(case):  # runs in a helper thread: only calls the model, never touches the database
        return call(fill_template(run["template"], case["input"]), run["model"], run["effort"], run["max_tokens"])

    correct = 0
    errors = 0
    pool = ThreadPoolExecutor(max_workers=workers or MAX_CONCURRENT)
    try:
        # Hand every case to the pool at once; it keeps `workers` of them going at a time.
        futures = [(case, pool.submit(ask, case)) for case in cases]
        for case, future in futures:
            answer = future.result()  # waits for this case; re-raises if its call crashed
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
        # Something unexpected (a bug, or Ctrl+C): drop the cases not started yet,
        # mark the run failed, then stop.
        pool.shutdown(wait=False, cancel_futures=True)
        finish_run(conn, run_id, "failed")
        raise
    pool.shutdown()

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


def run_eval(conn, prompt_id, testset_id, model, effort="low", max_tokens=1024, call=call_model, workers=None):
    """Create a run and execute it right away, waiting until it ends. Returns a summary dict.

    Used from the terminal and in tests; the MCP tool runs execute_run in the background instead.
    """
    run_id = create_run(conn, prompt_id, testset_id, model, effort, max_tokens)
    return execute_run(conn, run_id, call, workers)


def finish_run(conn, run_id, status):
    with conn:
        conn.execute(
            "UPDATE runs SET status = ?, finished_at = datetime('now') WHERE id = ?",
            (status, run_id),
        )


def list_runs(conn, limit=20):
    """Return the newest runs first, one dict per run, ready to show in a table.

    Accuracy is computed from the saved exact_match scores: correct / all cases
    in the test set (cases with errors, or not reached yet, count as wrong).
    """
    rows = conn.execute(
        """
        SELECT runs.id, runs.model, runs.effort, runs.max_tokens, runs.status,
               runs.started_at, runs.finished_at,
               prompts.name AS prompt_name, prompts.version AS prompt_version,
               testsets.name AS testset_name, testsets.version AS testset_version,
               (SELECT COUNT(*) FROM test_cases WHERE testset_id = runs.testset_id) AS num_cases,
               (SELECT COALESCE(SUM(score), 0) FROM scores
                 WHERE run_id = runs.id AND method = 'exact_match') AS correct
        FROM runs
        JOIN prompts ON prompts.id = runs.prompt_id
        JOIN testsets ON testsets.id = runs.testset_id
        ORDER BY runs.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()

    return [
        {
            "run_id": row["id"],
            "prompt": f"{row['prompt_name']} v{row['prompt_version']}",
            "testset": f"{row['testset_name']} v{row['testset_version']}",
            "model": row["model"],
            "effort": row["effort"],
            "max_tokens": row["max_tokens"],
            "status": row["status"],
            "correct": int(row["correct"]),
            "num_cases": row["num_cases"],
            "accuracy": row["correct"] / row["num_cases"] if row["num_cases"] else None,
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
        }
        for row in rows
    ]


def get_run_status(conn, run_id):
    """How far a run has got: cases done so far, correct, errors, time taken and time left.

    Works for any run, finished or not. Accuracy so far = correct / cases done.
    """
    row = conn.execute(
        """
        SELECT status, started_at, finished_at,
               (SELECT COUNT(*) FROM test_cases WHERE testset_id = runs.testset_id) AS num_cases,
               (SELECT COUNT(*) FROM results WHERE run_id = runs.id) AS done,
               (SELECT COUNT(*) FROM results WHERE run_id = runs.id AND error IS NOT NULL) AS errors,
               (SELECT COALESCE(SUM(score), 0) FROM scores
                 WHERE run_id = runs.id AND method = 'exact_match') AS correct,
               -- seconds from start to finish (or to now, while it runs)
               CAST(ROUND((julianday(COALESCE(finished_at, datetime('now'))) - julianday(started_at))
                          * 86400) AS INTEGER) AS elapsed_seconds
        FROM runs WHERE id = ?
        """,
        (run_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"There is no run with id {run_id}.")

    done, num_cases, elapsed = row["done"], row["num_cases"], row["elapsed_seconds"]
    seconds_left = None
    if row["status"] == "running" and done:
        # Guess: the cases left will take as long, on average, as the ones done so far.
        seconds_left = round(elapsed / done * (num_cases - done))
    return {
        "run_id": run_id,
        "status": row["status"],
        "done": done,
        "num_cases": num_cases,
        "correct": int(row["correct"]),
        "errors": row["errors"],
        "accuracy_so_far": row["correct"] / done if done else None,
        "elapsed_seconds": elapsed,
        "seconds_left_estimate": seconds_left,
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
    }


def get_case_detail(conn, run_id, case_id):
    """Everything about one case in one run: the email, the exact prompt sent,
    the model's answer (or error), its timing and tokens, and every score.

    case_id is the case's own id from the test set file, e.g. "e011".
    """
    run = conn.execute(
        "SELECT runs.id, runs.testset_id, runs.model, runs.effort, runs.max_tokens, runs.status,"
        " prompts.name AS prompt_name, prompts.version AS prompt_version, prompts.template"
        " FROM runs JOIN prompts ON prompts.id = runs.prompt_id WHERE runs.id = ?",
        (run_id,),
    ).fetchone()
    if run is None:
        raise ValueError(f"There is no run with id {run_id}.")

    case = conn.execute(
        "SELECT id, case_key, input, expected, category, tags FROM test_cases"
        " WHERE testset_id = ? AND case_key = ?",
        (run["testset_id"], case_id),
    ).fetchone()
    if case is None:
        raise ValueError(f"Run {run_id}'s test set has no case with id '{case_id}'.")

    # No result row means the run never reached this case (it crashed or is still running).
    result = conn.execute(
        "SELECT output, latency_ms, input_tokens, output_tokens, error FROM results"
        " WHERE run_id = ? AND case_id = ?",
        (run_id, case["id"]),
    ).fetchone()
    scores = conn.execute(
        "SELECT method, score, rationale, judge_version FROM scores"
        " WHERE run_id = ? AND case_id = ? ORDER BY method",
        (run_id, case["id"]),
    ).fetchall()

    return {
        "run_id": run["id"],
        "prompt": f"{run['prompt_name']} v{run['prompt_version']}",
        "model": run["model"],
        "effort": run["effort"],
        "max_tokens": run["max_tokens"],
        "run_status": run["status"],
        "case_id": case["case_key"],
        "category": case["category"],
        "tags": json.loads(case["tags"]) if case["tags"] else None,
        "input": case["input"],
        "expected": case["expected"],
        "prompt_sent": fill_template(run["template"], case["input"]),
        "reached": result is not None,
        "output": result["output"] if result else None,
        "error": result["error"] if result else None,
        "latency_ms": result["latency_ms"] if result else None,
        "input_tokens": result["input_tokens"] if result else None,
        "output_tokens": result["output_tokens"] if result else None,
        "scores": [dict(score) for score in scores],
    }
