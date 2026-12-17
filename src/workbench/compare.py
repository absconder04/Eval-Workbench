"""Compare two runs of the same test set: overall, per category and case by case."""


def describe_run(conn, run_id):
    """The run's settings, or ValueError if there is no such run."""
    row = conn.execute(
        """
        SELECT runs.id, runs.testset_id, runs.model, runs.effort, runs.max_tokens, runs.status,
               prompts.name AS prompt_name, prompts.version AS prompt_version,
               testsets.name AS testset_name, testsets.version AS testset_version
        FROM runs
        JOIN prompts ON prompts.id = runs.prompt_id
        JOIN testsets ON testsets.id = runs.testset_id
        WHERE runs.id = ?
        """,
        (run_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"There is no run with id {run_id}.")
    return row


def compare_runs(conn, run_a, run_b):
    """Compare run B against run A (A is the "before", B the "after").

    Refuses runs on different test sets: the numbers would not be comparable.
    A case with no exact_match score (an unfinished run) counts as wrong, the
    same rule as run accuracy. No winner is declared: whether a difference is
    real (statistically significant) is checked from Phase 5 on.
    """
    a = describe_run(conn, run_a)
    b = describe_run(conn, run_b)
    if a["testset_id"] != b["testset_id"]:
        raise ValueError(
            f"Run {run_a} used test set {a['testset_name']} v{a['testset_version']} but run "
            f"{run_b} used {b['testset_name']} v{b['testset_version']}. Only runs on the same "
            "test set can be compared."
        )

    # One row per test case, with both runs' answers and scores next to each other.
    # LEFT JOIN keeps a case even if a run never reached it (its score is then NULL).
    cases = conn.execute(
        """
        SELECT c.case_key, c.category, c.expected,
               ra.output AS output_a, ra.error AS error_a, sa.score AS score_a,
               rb.output AS output_b, rb.error AS error_b, sb.score AS score_b
        FROM test_cases c
        LEFT JOIN results ra ON ra.case_id = c.id AND ra.run_id = :a
        LEFT JOIN scores  sa ON sa.case_id = c.id AND sa.run_id = :a AND sa.method = 'exact_match'
        LEFT JOIN results rb ON rb.case_id = c.id AND rb.run_id = :b
        LEFT JOIN scores  sb ON sb.case_id = c.id AND sb.run_id = :b AND sb.method = 'exact_match'
        WHERE c.testset_id = :testset
        ORDER BY c.id
        """,
        {"a": run_a, "b": run_b, "testset": a["testset_id"]},
    ).fetchall()

    both_pass, both_fail, regressions, improvements = [], [], [], []
    categories = {}  # category -> [num_cases, correct_a, correct_b]
    errors_a = errors_b = 0
    for case in cases:
        errors_a += case["error_a"] is not None
        errors_b += case["error_b"] is not None
        pass_a = case["score_a"] == 1.0
        pass_b = case["score_b"] == 1.0
        detail = {
            "case_id": case["case_key"],
            "category": case["category"],
            "expected": case["expected"],
            "output_a": case["output_a"],
            "output_b": case["output_b"],
            # A failed call is not a wrong answer: show why there was no output.
            "error_a": case["error_a"],
            "error_b": case["error_b"],
        }
        if pass_a and pass_b:
            both_pass.append(case["case_key"])  # nothing to look at, so just the id
        elif pass_a:
            regressions.append(detail)  # A got it right, B broke it
        elif pass_b:
            improvements.append(detail)  # A got it wrong, B fixed it
        else:
            both_fail.append(detail)

        counts = categories.setdefault(case["category"], [0, 0, 0])
        counts[0] += 1
        counts[1] += pass_a
        counts[2] += pass_b

    num_cases = len(cases)
    correct_a = sum(c[1] for c in categories.values())
    correct_b = sum(c[2] for c in categories.values())

    def summary(run, correct, errors):
        return {
            "run_id": run["id"],
            "prompt": f"{run['prompt_name']} v{run['prompt_version']}",
            "model": run["model"],
            "effort": run["effort"],
            "max_tokens": run["max_tokens"],
            "status": run["status"],
            "correct": correct,
            "errors": errors,  # failed calls, counted as wrong in accuracy
            "accuracy": correct / num_cases,
        }

    return {
        "testset": f"{a['testset_name']} v{a['testset_version']}",
        "num_cases": num_cases,
        "run_a": summary(a, correct_a, errors_a),
        "run_b": summary(b, correct_b, errors_b),
        "difference": (correct_b - correct_a) / num_cases,  # positive = B scored higher
        "by_category": [
            {
                "category": category,
                "num_cases": n,
                "accuracy_a": ca / n,
                "accuracy_b": cb / n,
                "difference": (cb - ca) / n,
            }
            for category, (n, ca, cb) in categories.items()
        ],
        "counts": {
            "both_pass": len(both_pass),
            "both_fail": len(both_fail),
            "regressions": len(regressions),
            "improvements": len(improvements),
        },
        "regressions": regressions,
        "improvements": improvements,
        "both_fail": both_fail,
        "both_pass": both_pass,
        "note": "No winner is declared yet: the significance check comes in Phase 5.",
    }
