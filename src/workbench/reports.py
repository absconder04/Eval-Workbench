"""Read-only Markdown reports, offered to Claude as MCP resources (Phase 2).

testset_report(conn, testset_id) -> what is in a test set, case by case.
run_report(conn, run_id)         -> how one run did: settings, accuracy, every wrong case.

A resource is a page Claude can read; a tool is an action Claude can take.
These functions only read the database, so they are safe to open at any time.
"""

import collections

from workbench.compare import compare_runs


def _one_line(text, limit=200):
    """Squash line breaks and long texts so each case fits on one table row."""
    text = " ".join(text.split()).replace("|", "\\|")  # '|' would break a Markdown table
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _percent(x):
    return f"{x:.1%}"


def testset_report(conn, testset_id):
    ts = conn.execute(
        "SELECT id, name, version, content_hash, created_at FROM testsets WHERE id = ?",
        (testset_id,),
    ).fetchone()
    if ts is None:
        raise ValueError(f"There is no test set with id {testset_id}.")

    cases = conn.execute(
        "SELECT case_key, category, expected, input FROM test_cases WHERE testset_id = ? ORDER BY id",
        (testset_id,),
    ).fetchall()
    labels = collections.Counter(c["expected"] for c in cases)
    categories = collections.Counter(c["category"] for c in cases)

    lines = [
        f"# Test set {ts['id']}: {ts['name']} v{ts['version']}",
        "",
        f"- Content hash: `{ts['content_hash']}`",
        f"- Imported: {ts['created_at']} (UTC)",
        f"- Cases: {len(cases)}",
        "- Labels: " + ", ".join(f"{k} {v}" for k, v in sorted(labels.items())),
        "- Categories: " + ", ".join(f"{k} {v}" for k, v in categories.items()),
        "",
        "| id | category | expected | input |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {c['case_key']} | {c['category']} | {c['expected']} | {_one_line(c['input'])} |"
        for c in cases
    ]
    return "\n".join(lines) + "\n"


def run_report(conn, run_id):
    run = conn.execute(
        """
        SELECT runs.id, runs.model, runs.effort, runs.max_tokens, runs.status,
               runs.started_at, runs.finished_at, runs.testset_id,
               prompts.id AS prompt_id, prompts.content_hash AS prompt_hash, prompts.template
        FROM runs JOIN prompts ON prompts.id = runs.prompt_id
        WHERE runs.id = ?
        """,
        (run_id,),
    ).fetchone()
    if run is None:
        raise ValueError(f"There is no run with id {run_id}.")

    # Comparing a run with itself reuses compare_runs' scoring rules exactly:
    # "both_fail" is then the list of cases this run got wrong (or never reached).
    c = compare_runs(conn, run_id, run_id)
    summary = c["run_a"]

    lines = [
        f"# Run {run_id}: {summary['prompt']} on {c['testset']}",
        "",
        f"- Status: {summary['status']}",
        f"- Accuracy: **{summary['correct']}/{c['num_cases']} = {_percent(summary['accuracy'])}**"
        f" ({summary['errors']} failed calls, counted as wrong)",
        f"- Model: {summary['model']}, effort {summary['effort']}, max_tokens {summary['max_tokens']}",
        f"- Prompt ID {run['prompt_id']} (hash `{run['prompt_hash']}`), test set ID {run['testset_id']}",
        f"- Started {run['started_at']}, finished {run['finished_at'] or '(not finished)'} (UTC)",
        "",
        "## Accuracy per category",
        "",
        "| category | cases | accuracy |",
        "|---|---|---|",
    ]
    lines += [
        f"| {row['category']} | {row['num_cases']} | {_percent(row['accuracy_a'])} |"
        for row in c["by_category"]
    ]

    wrong = c["both_fail"]
    lines += ["", f"## Wrong cases ({len(wrong)})", ""]
    if wrong:
        lines += ["| id | category | expected | answer |", "|---|---|---|---|"]
        for case in wrong:
            if case["error_a"]:
                answer = f"(call failed: {_one_line(case['error_a'], 120)})"
            elif case["output_a"] is None:
                answer = "(not reached)"
            else:
                answer = _one_line(case["output_a"], 120)
            lines.append(f"| {case['case_id']} | {case['category']} | {case['expected']} | {answer} |")
    else:
        lines.append("None: every case was answered correctly.")

    lines += ["", "## Prompt template", "", "```", run["template"], "```"]
    return "\n".join(lines) + "\n"
