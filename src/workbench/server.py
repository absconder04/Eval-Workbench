"""The MCP server: thin tools that open the database and call our plain functions."""
import logging
from contextlib import contextmanager
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from workbench.compare import compare_runs as compare_runs_in_db
from workbench.db import PROJECT_ROOT, connect, init_db
from workbench.models import call_model
from workbench.prompts import save_prompt_version as save_prompt_version_in_db
from workbench.reports import run_report, testset_report
from workbench.runs import get_case_detail as get_case_detail_from_db
from workbench.runs import list_runs as list_runs_from_db
from workbench.runs import run_eval as run_eval_in_db
from workbench.scorers import score_outputs as score_outputs_in_db
from workbench.testsets import import_testset as import_testset_in_db

# IMPORTANT: never use print() in this file. Claude Desktop talks to the
# server through the same channel print() writes to, so a print breaks the
# connection. Write log messages with logging instead.
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("workbench")

mcp = MCPServer("eval-workbench")


@contextmanager
def open_db():
    """Open the database for one tool call, make sure the tables exist, close it after."""
    conn = connect()
    try:
        init_db(conn)  # a fresh laptop has no tables yet
        yield conn
    finally:
        conn.close()


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two whole numbers and return the sum.

    Use this whenever the user asks to add two numbers.
    """
    log.info("add called with a=%s b=%s", a, b)
    return a + b


@mcp.tool()
def import_testset(path: str, name: str) -> dict:
    """Import a test set from a JSON file and return its permanent test set ID.

    The file must be a JSON list of cases, each with "id", "input", "expected"
    and "category". A relative path is read from the project folder, e.g.
    "data/emails_v1.json" (60 easy emails) or "data/emails_v2.json" (v1 plus 60
    harder ones; the current set). Importing the same content again is safe: it returns
    the existing test set (already_existed = true) instead of a copy. Changed
    content becomes a new version under the same name.
    """
    file = Path(path)
    if not file.is_absolute():
        file = PROJECT_ROOT / file  # Claude Desktop starts us in another folder
    if not file.is_file():
        raise ValueError(f"No file found at {file}.")
    log.info("import_testset called with path=%s name=%s", file, name)
    with open_db() as conn:
        return import_testset_in_db(conn, file, name)


@mcp.tool()
def save_prompt_version(name: str, template: str) -> dict:
    """Save a prompt template and return its permanent prompt ID and version.

    The template must contain {input}, which is replaced by each test case's
    text. Prompts are never edited: saving a changed template under the same
    name creates the next version (v1, v2...). Saving an identical template
    returns the existing prompt (already_existed = true).
    """
    log.info("save_prompt_version called with name=%s", name)
    with open_db() as conn:
        return save_prompt_version_in_db(conn, name, template)


@mcp.tool()
def run_eval(
    prompt_id: int,
    testset_id: int,
    model: str = "claude-haiku-5-5",
    effort: str = "low",
    max_tokens: int = 1024,
) -> dict:
    """Run a prompt over every case of a test set, score each answer with exact match,
    and return the run ID and accuracy.

    Get prompt_id from save_prompt_version and testset_id from import_testset.
    Every setting is saved with the run so it can be reproduced. This calls the
    model once per case, one at a time, about 1-3 seconds per case: tell the user
    a 60-case test set takes about 2-3 minutes and a 120-case one about 5. Keep max_tokens at the default 1024 unless
    the user asks otherwise: the model's thinking counts towards it, and values
    below 256 are refused.
    """
    log.info("run_eval called with prompt_id=%s testset_id=%s model=%s", prompt_id, testset_id, model)
    with open_db() as conn:
        # call_model is passed by name so tests can swap it for a fake.
        return run_eval_in_db(conn, prompt_id, testset_id, model, effort, max_tokens, call=call_model)


@mcp.tool()
def list_runs(limit: int = 20) -> list[dict]:
    """List the most recent evaluation runs, newest first.

    Each run shows its run ID, prompt version, test set version, model, effort,
    status (running / done / failed), accuracy (correct / all cases) and start
    and finish times (UTC). Use this when the user asks which runs exist, what
    a run scored, or which run IDs to compare.
    """
    with open_db() as conn:
        return list_runs_from_db(conn, limit)


@mcp.tool()
def compare_runs(run_a: int, run_b: int) -> dict:
    """Compare run B against run A on the same test set (A = before, B = after).

    Returns both runs' settings and accuracy, the difference (positive = B
    scored higher), accuracy per category, and every case sorted into four
    lists: regressions (A right, B wrong), improvements (A wrong, B right),
    both_fail and both_pass. A listed case with error_a or error_b set failed
    because the model call failed, not because the answer was wrong: say so,
    and report each run's error count. Refuses runs on different test sets. Use this when
    the user asks whether one prompt or model is better than another; get run
    IDs from list_runs. It does not test whether the difference is
    statistically significant yet, so never call B the winner from this alone.
    """
    log.info("compare_runs called with run_a=%s run_b=%s", run_a, run_b)
    with open_db() as conn:
        return compare_runs_in_db(conn, run_a, run_b)


@mcp.tool()
def get_case_detail(run_id: int, case_id: str) -> dict:
    """Show everything about one test case in one run.

    case_id is the case's id from the test set, e.g. "e011" (the ids that
    compare_runs lists). Returns the email, the expected label, the exact prompt
    sent to the model, the model's answer or error, latency, tokens and every
    score with its reason. reached = false means the run never got to this case.
    Use this to explain why a case failed or regressed.
    """
    log.info("get_case_detail called with run_id=%s case_id=%s", run_id, case_id)
    with open_db() as conn:
        return get_case_detail_from_db(conn, run_id, case_id)


@mcp.tool()
def score_outputs(
    run_id: int,
    method: str = "exact_match",
    rubric: dict | None = None,
    judge_criteria: str | None = None,
    judge_model: str = "claude-sonnet-5-5",
) -> dict:
    """Score the saved answers of a finished run with one scoring method.

    It reads the answers the run already saved; it never re-runs the model
    under test. Methods:
    - "exact_match": the answer equals the expected label (run_eval already
      applies it, so expect everything to be skipped). No other settings.
    - "rubric": rule checks given in rubric, a dict using any of:
      {"valid_json": true, "max_words": 50, "must_contain": ["sorry"],
      "regex": "^(billing|bug|feature_request)$"} (regex is searched anywhere
      in the answer; use ^ and $ to match the whole answer). Score = share of
      checks passed. Costs no usage.
    - "llm_judge": judge_model (default Sonnet) grades each answer pass/fail
      against judge_criteria, a plain-language description of a passing
      answer. This makes one model call per case (about 2-4 seconds each, and
      it uses subscription usage), so tell the user first; a 60-case run takes
      a few minutes. Its scores are untrusted until the judge is calibrated
      against human labels (Phase 4): always pass on the warning.
    For rubric and llm_judge, ask the user for the checks or criteria; never
    invent them. Cases already scored with the same settings are skipped, so
    calling again is safe and finishes any cases that errored. A run already
    scored with different settings for this method is refused (scores are
    never replaced). Refuses a run that is still running. Returns counts
    (scored, skipped, errors with examples), stopped_early, the mean score
    (0-1) and the settings' version (content hash).
    """
    log.info("score_outputs called with run_id=%s method=%s", run_id, method)
    config = None
    if method == "rubric":
        config = rubric
    elif method == "llm_judge":
        if judge_criteria is None:
            raise ValueError("llm_judge needs judge_criteria: what a passing answer looks like.")
        config = {"criteria": judge_criteria, "model": judge_model}
    elif rubric is not None or judge_criteria is not None:
        raise ValueError(f"The {method!r} method takes no rubric or judge_criteria.")
    with open_db() as conn:
        return score_outputs_in_db(conn, run_id, method, config)


# Resources: read-only pages Claude can open by address, e.g. "run-report://5".
# The {id} part of the address arrives as text, so it is turned into a number first.


def _to_id(text, what):
    if not text.isdigit():
        raise ValueError(f"The {what} id must be a whole number, got {text!r}.")
    return int(text)


@mcp.resource(
    "testset://{testset_id}",
    name="testset",
    description="A test set as a Markdown table: name, version, content hash, label and "
    "category counts, and every case (id, category, expected label, input).",
    mime_type="text/markdown",
)
def testset_resource(testset_id: str) -> str:
    log.info("testset resource read: %s", testset_id)
    with open_db() as conn:
        return testset_report(conn, _to_id(testset_id, "test set"))


@mcp.resource(
    "run-report://{run_id}",
    name="run-report",
    description="One run's report in Markdown: settings, accuracy overall and per category, "
    "every wrong case with the model's answer, and the prompt template used.",
    mime_type="text/markdown",
)
def run_report_resource(run_id: str) -> str:
    log.info("run-report resource read: %s", run_id)
    with open_db() as conn:
        return run_report(conn, _to_id(run_id, "run"))


if __name__ == "__main__":
    mcp.run()
