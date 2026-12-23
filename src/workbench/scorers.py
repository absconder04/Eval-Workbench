"""Scorers: decide how good one model answer is, as a number from 0.0 to 1.0.

The scorer interface (Phase 3): every scorer is a function

    scorer(case, output) -> (score, rationale)

- case: a dict with the test case's "case_key", "input", "expected",
  "category" and "tags" (a list, or None).
- output: the model's answer text (never None: score_outputs handles failed calls).
- score: a number from 0.0 (wrong) to 1.0 (right); rationale: a short reason.

Two kinds of scoring method:
- SCORERS: methods that need no settings, e.g. "exact_match".
- CONFIGURED_SCORERS: methods that need settings (a "config"), e.g. "rubric",
  whose config is the list of rules. make(config) builds the scorer. The
  config's content hash is saved with every score (in scores.judge_version),
  so we always know exactly which rules gave a score. The LLM judge joins later.

score_outputs() scores the saved answers of a finished run with one method,
without calling the model again.
"""

import json
import re

from workbench.hashing import content_id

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


# ---- Rubric scorer: rule checks on the answer, no AI involved ----
#
# A rubric is a dict of checks; use any of them, at least one:
#   "valid_json": true          the whole answer is valid JSON
#   "max_words": 50             the answer has at most 50 words
#   "must_contain": ["sorry"]   every listed text appears (capital letters ignored)
#   "regex": "^bug$"            the pattern is found (re.search; use ^ and $ for the whole answer)
# Score = checks passed / checks used, e.g. 3 of 4 -> 0.75.

RUBRIC_CHECKS = ("valid_json", "max_words", "must_contain", "regex")


def validate_rubric(rubric):
    """Raise ValueError naming the problem if the rubric can't be used."""
    if not isinstance(rubric, dict) or not rubric:
        raise ValueError(f"A rubric must be a non-empty dict of checks: {', '.join(RUBRIC_CHECKS)}.")
    unknown = sorted(set(rubric) - set(RUBRIC_CHECKS))
    if unknown:
        raise ValueError(f"Unknown rubric check(s) {unknown}. Available: {', '.join(RUBRIC_CHECKS)}.")
    if "valid_json" in rubric and rubric["valid_json"] is not True:
        raise ValueError('"valid_json" must be true (leave it out to skip the check).')
    if "max_words" in rubric:
        n = rubric["max_words"]
        # bool is a kind of int in Python, so True would sneak through without this.
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            raise ValueError(f'"max_words" must be a whole number of at least 1 (got {n!r}).')
    if "must_contain" in rubric:
        texts = rubric["must_contain"]
        if (not isinstance(texts, list) or not texts
                or not all(isinstance(t, str) and t.strip() for t in texts)):
            raise ValueError('"must_contain" must be a non-empty list of non-empty texts.')
    if "regex" in rubric:
        pattern = rubric["regex"]
        if not isinstance(pattern, str) or not pattern:
            raise ValueError('"regex" must be a non-empty text pattern.')
        try:
            re.compile(pattern)
        except re.error as e:
            raise ValueError(f'"regex" is not a valid pattern: {e}.') from None


def make_rubric_scorer(rubric):
    """Build a scorer(case, output) that applies this rubric's checks."""
    validate_rubric(rubric)

    def rubric_scorer(case, output):
        failed = []  # one short reason per failed check
        if "valid_json" in rubric:
            try:
                json.loads(output)
            except json.JSONDecodeError:
                failed.append("valid_json: not valid JSON")
        if "max_words" in rubric:
            words = len(output.split())
            if words > rubric["max_words"]:
                failed.append(f"max_words: {words} words > {rubric['max_words']}")
        if "must_contain" in rubric:
            missing = [t for t in rubric["must_contain"] if t.lower() not in output.lower()]
            if missing:
                failed.append(f"must_contain: missing {missing}")
        if "regex" in rubric:
            if re.search(rubric["regex"], output) is None:
                failed.append(f"regex: {rubric['regex']!r} not found")

        used = len(rubric)
        passed = used - len(failed)
        rationale = f"{passed}/{used} checks passed"
        if failed:
            rationale += "; failed: " + "; ".join(failed)
        return passed / used, rationale

    return rubric_scorer


# Method name -> scorer, for methods that need no settings.
SCORERS = {
    "exact_match": exact_match_scorer,
}

# Method name -> function that builds the scorer from a config.
CONFIGURED_SCORERS = {
    "rubric": make_rubric_scorer,
}


def build_scorer(method, config=None):
    """Return (scorer, version) for a method. version = the config's hash, or None.

    Raises ValueError for an unknown method, a missing config, a config given
    to a method that takes none, or a bad config.
    """
    if method in SCORERS:
        if config is not None:
            raise ValueError(f"The {method!r} method takes no settings.")
        return SCORERS[method], None
    if method in CONFIGURED_SCORERS:
        if config is None:
            raise ValueError(f"The {method!r} method needs settings (e.g. the rubric's checks).")
        return CONFIGURED_SCORERS[method](config), content_id(config)
    available = sorted(SCORERS) + sorted(CONFIGURED_SCORERS)
    raise ValueError(f"Unknown scoring method {method!r}. Available: {', '.join(available)}.")


def score_outputs(conn, run_id, method="exact_match", config=None):
    """Score every saved answer of a finished run with one method, and save the scores.

    config: the method's settings, e.g. the rubric's checks; None for exact_match.
    Cases that already have a score for this method are skipped, so calling it
    twice is safe and never changes an existing score. A failed call (no
    answer) gets 0.0 without calling the scorer, so a judge never sees it.
    A run already scored with this method but a different config is refused:
    its scores would mix two sets of rules. Returns a summary dict.
    """
    # Check first, save later.
    scorer, version = build_scorer(method, config)
    run = conn.execute("SELECT status FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise ValueError(f"There is no run with id {run_id}.")
    if run["status"] in ("pending", "running"):
        raise ValueError(f"Run {run_id} is still {run['status']}: score it after it has finished.")
    other = conn.execute(
        "SELECT judge_version FROM scores WHERE run_id = ? AND method = ? AND judge_version IS NOT ?"
        " LIMIT 1",
        (run_id, method, version),
    ).fetchone()
    if other is not None:
        raise ValueError(
            f"Run {run_id} was already scored with {method!r} using different settings "
            f"(version {other['judge_version']}, now {version}). Scores are never replaced: "
            "start a new run to score it with other settings."
        )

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
                "INSERT INTO scores (run_id, case_id, method, score, rationale, judge_version)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (run_id, row["case_id"], method, score, rationale, version),
            )
        scored += 1

    # The average over every saved answer for this method (new and old scores).
    mean = conn.execute(
        "SELECT AVG(score) FROM scores WHERE run_id = ? AND method = ?", (run_id, method)
    ).fetchone()[0]
    return {
        "run_id": run_id,
        "method": method,
        "version": version,
        "num_results": len(rows),
        "scored": scored,
        "skipped": skipped,
        "mean_score": mean,
    }
