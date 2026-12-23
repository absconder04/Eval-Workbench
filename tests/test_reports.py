"""Tests for the Markdown reports and the two MCP resources. Fake models only."""
import asyncio
import json

import pytest

from workbench import server
from workbench.db import connect, init_db
from workbench.prompts import save_prompt_version
# Imported as a module: a bare name starting with 'test' (testset_report) would be
# collected by pytest as if it were a test.
from workbench import reports
from workbench.runs import run_eval
from workbench.testsets import import_testset

CASES = [
    {"id": "e001", "input": "I was charged twice.", "expected": "billing", "category": "normal"},
    {"id": "e002", "input": "App crashes | on login.\nSecond line.", "expected": "bug", "category": "normal"},
    {"id": "e003", "input": "Please add dark mode.", "expected": "feature_request", "category": "short"},
]


def fake_model(answers, fail=()):
    """Answer from {email text: label} (default 'billing'); emails in `fail` return an error."""
    def call(prompt, model, effort, max_tokens):
        email = prompt.split("Email: ", 1)[1]
        if email in fail:
            return {"text": None, "latency_ms": None, "input_tokens": None,
                    "output_tokens": None, "error": "usage limit reached"}
        return {"text": answers.get(email, "billing"), "latency_ms": 10,
                "input_tokens": 50, "output_tokens": 2, "error": None}
    return call


@pytest.fixture
def setup(tmp_path):
    conn = connect(":memory:")
    init_db(conn)
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(CASES), encoding="utf-8")
    testset_id = import_testset(conn, path, "emails")["testset_id"]
    prompt_id = save_prompt_version(conn, "classifier", "Classify.\nEmail: {input}")["prompt_id"]
    return conn, testset_id, prompt_id


def test_testset_report(setup):
    conn, testset_id, _ = setup
    report = reports.testset_report(conn, testset_id)
    assert report.startswith(f"# Test set {testset_id}: emails v1")
    assert "- Cases: 3" in report
    assert "- Labels: billing 1, bug 1, feature_request 1" in report
    assert "- Categories: normal 2, short 1" in report
    # Line breaks are squashed and '|' is escaped, so the case stays on one table row.
    assert "| e002 | normal | bug | App crashes \\| on login. Second line. |" in report


def test_testset_report_unknown_id(setup):
    conn, _, _ = setup
    with pytest.raises(ValueError, match="no test set with id 99"):
        reports.testset_report(conn, 99)


def test_run_report(setup):
    conn, testset_id, prompt_id = setup
    # e001 right (default billing), e002 wrong (billing), e003 call fails.
    call = fake_model({}, fail={"Please add dark mode."})
    run_id = run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=call)["run_id"]

    report = reports.run_report(conn, run_id)
    assert report.startswith(f"# Run {run_id}: classifier v1 on emails v1")
    assert "- Accuracy: **1/3 = 33.3%** (1 failed calls, counted as wrong)" in report
    assert "| normal | 2 | 50.0% |" in report
    assert "| short | 1 | 0.0% |" in report
    assert "## Wrong cases (2)" in report
    assert "| e002 | normal | bug | billing |" in report
    assert "| e003 | short | feature_request | (call failed: usage limit reached) |" in report
    assert "Classify.\nEmail: {input}" in report  # the template, unfilled


def test_run_report_all_correct(setup):
    conn, testset_id, prompt_id = setup
    answers = {"App crashes | on login.\nSecond line.": "bug", "Please add dark mode.": "feature_request"}
    run_id = run_eval(conn, prompt_id, testset_id, "claude-haiku-5-5", call=fake_model(answers))["run_id"]
    report = reports.run_report(conn, run_id)
    assert "## Wrong cases (0)" in report
    assert "None: every case was answered correctly." in report


def test_run_report_unknown_id(setup):
    conn, _, _ = setup
    with pytest.raises(ValueError, match="no run with id 99"):
        reports.run_report(conn, 99)


# The resources, read through the MCP server the same way Claude Desktop reads them.

def read(uri):
    [content] = asyncio.run(server.mcp.read_resource(uri))
    return content.content


def test_resources_through_the_server(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKBENCH_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(server, "call_model", fake_model({}))
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(CASES), encoding="utf-8")
    testset_id = server.import_testset(str(path), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Classify.\nEmail: {input}")["prompt_id"]
    run_id = server.run_eval(prompt_id, testset_id)["run_id"]
    server._wait_for_background_runs()

    assert read(f"testset://{testset_id}").startswith(f"# Test set {testset_id}: emails v1")
    assert read(f"run-report://{run_id}").startswith(f"# Run {run_id}: classifier v1")

    templates = {t.uri_template for t in asyncio.run(server.mcp.list_resource_templates())}
    assert templates == {"testset://{testset_id}", "run-report://{run_id}"}


def test_resource_rejects_non_number(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKBENCH_DB", str(tmp_path / "test.db"))
    with pytest.raises(Exception) as error:
        read("run-report://abc")
    # The server wraps our ValueError; the original is kept as the cause.
    assert "whole number" in str(error.value.__cause__ or error.value)
