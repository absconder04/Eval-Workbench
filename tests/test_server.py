"""Tests for the MCP tools. Each test gets its own temporary database file and a fake model."""
import json

import pytest

from workbench import server

CASES = [
    {"id": "e001", "input": "I was charged twice this month.", "expected": "billing", "category": "normal"},
    {"id": "e002", "input": "The app crashes when I open Settings.", "expected": "bug", "category": "normal"},
]


@pytest.fixture
def workbench(tmp_path, monkeypatch):
    """Point the tools at a throwaway database and write a small test set file."""
    monkeypatch.setenv("WORKBENCH_DB", str(tmp_path / "test.db"))
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(CASES), encoding="utf-8")
    return path


def test_import_testset_tool_and_reimport(workbench):
    first = server.import_testset(str(workbench), "emails")
    again = server.import_testset(str(workbench), "emails")
    assert (first["version"], first["num_cases"], first["already_existed"]) == (1, 2, False)
    assert again["testset_id"] == first["testset_id"]
    assert again["already_existed"] is True


def test_import_testset_relative_path_uses_project_folder(workbench):
    result = server.import_testset("data/emails_v1.json", "support-emails")
    assert result["num_cases"] == 60


def test_import_testset_missing_file(workbench):
    with pytest.raises(ValueError, match="No file found"):
        server.import_testset("data/does_not_exist.json", "emails")


def test_save_prompt_version_tool(workbench):
    v1 = server.save_prompt_version("classifier", "Label this email: {input}")
    v2 = server.save_prompt_version("classifier", "Label this support email: {input}")
    assert (v1["version"], v2["version"]) == (1, 2)
    with pytest.raises(ValueError, match="input"):
        server.save_prompt_version("classifier", "no placeholder here")


def test_run_eval_tool_then_list_runs(workbench, monkeypatch):
    def fake_model(prompt, model, effort, max_tokens):
        return {"text": "billing", "latency_ms": 10, "input_tokens": 50, "output_tokens": 1, "error": None}

    monkeypatch.setattr(server, "call_model", fake_model)
    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]

    started = server.run_eval(prompt_id, testset_id, effort="medium", max_tokens=300)
    assert (started["status"], started["num_cases"]) == ("running", 2)
    server._wait_for_background_runs()

    status = server.get_run_status(started["run_id"])
    assert (status["status"], status["done"], status["correct"], status["accuracy_so_far"]) == ("done", 2, 1, 0.5)
    assert status["running_here"] is False  # finished

    [run] = server.list_runs()
    assert run["run_id"] == started["run_id"]
    assert (run["model"], run["effort"], run["max_tokens"]) == ("claude-haiku-5-5", "medium", 300)
    assert run["accuracy"] == 0.5


def test_compare_runs_tool(workbench, monkeypatch):
    def fake_model(prompt, model, effort, max_tokens):
        return {"text": "billing", "latency_ms": 10, "input_tokens": 50, "output_tokens": 1, "error": None}

    monkeypatch.setattr(server, "call_model", fake_model)
    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    v1 = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]
    v2 = server.save_prompt_version("classifier", "Label this support email: {input}")["prompt_id"]
    a = server.run_eval(v1, testset_id)["run_id"]
    b = server.run_eval(v2, testset_id)["run_id"]
    server._wait_for_background_runs()

    result = server.compare_runs(a, b)
    assert result["difference"] == 0.0
    assert result["counts"] == {"both_pass": 1, "both_fail": 1, "regressions": 0, "improvements": 0}


def test_get_case_detail_tool(workbench, monkeypatch):
    def fake_model(prompt, model, effort, max_tokens):
        return {"text": "billing", "latency_ms": 10, "input_tokens": 50, "output_tokens": 1, "error": None}

    monkeypatch.setattr(server, "call_model", fake_model)
    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]
    run_id = server.run_eval(prompt_id, testset_id)["run_id"]
    server._wait_for_background_runs()

    detail = server.get_case_detail(run_id, "e002")
    assert (detail["expected"], detail["output"]) == ("bug", "billing")
    assert detail["prompt_sent"] == "Label this email: The app crashes when I open Settings."


def test_score_outputs_tool(workbench, monkeypatch):
    def fake_model(prompt, model, effort, max_tokens):
        return {"text": "billing", "latency_ms": 10, "input_tokens": 50, "output_tokens": 1, "error": None}

    monkeypatch.setattr(server, "call_model", fake_model)
    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]
    run_id = server.run_eval(prompt_id, testset_id)["run_id"]
    server._wait_for_background_runs()

    result = server.score_outputs(run_id)  # run_eval already scored both cases
    assert (result["method"], result["scored"], result["skipped"], result["mean_score"]) == ("exact_match", 0, 2, 0.5)
    with pytest.raises(ValueError, match="Unknown scoring method"):
        server.score_outputs(run_id, "nope")


def test_score_outputs_tool_with_rubric(workbench, monkeypatch):
    def fake_model(prompt, model, effort, max_tokens):
        return {"text": "Billing", "latency_ms": 10, "input_tokens": 50, "output_tokens": 1, "error": None}

    monkeypatch.setattr(server, "call_model", fake_model)
    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]
    run_id = server.run_eval(prompt_id, testset_id)["run_id"]
    server._wait_for_background_runs()

    # "Billing" has a capital B, so a strict lowercase-only format check fails it.
    result = server.score_outputs(run_id, "rubric", {"regex": "^[a-z_]+$", "max_words": 1})
    assert (result["scored"], result["mean_score"]) == (2, 0.5)
    detail = server.get_case_detail(run_id, "e001")
    rubric_score = next(s for s in detail["scores"] if s["method"] == "rubric")
    assert rubric_score["judge_version"] == result["version"]
    assert "regex" in rubric_score["rationale"]


def test_run_eval_returns_before_the_run_finishes(workbench, monkeypatch):
    import threading

    release = threading.Event()  # the fake model waits until the test says go

    def slow_model(prompt, model, effort, max_tokens):
        release.wait(10)
        return {"text": "billing", "latency_ms": 10, "input_tokens": 50, "output_tokens": 1, "error": None}

    monkeypatch.setattr(server, "call_model", slow_model)
    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]

    run_id = server.run_eval(prompt_id, testset_id)["run_id"]  # returns while the model is still "thinking"
    status = server.get_run_status(run_id)
    assert (status["status"], status["done"], status["running_here"]) == ("running", 0, True)
    assert server.list_runs()[0]["status"] == "running"

    release.set()
    server._wait_for_background_runs()
    status = server.get_run_status(run_id)
    assert (status["status"], status["done"], status["running_here"]) == ("done", 2, False)


def test_background_crash_marks_the_run_failed(workbench, monkeypatch):
    def broken_model(prompt, model, effort, max_tokens):
        raise RuntimeError("bug in the model wrapper")

    monkeypatch.setattr(server, "call_model", broken_model)
    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]
    run_id = server.run_eval(prompt_id, testset_id)["run_id"]
    server._wait_for_background_runs()
    status = server.get_run_status(run_id)
    assert (status["status"], status["done"], status["running_here"]) == ("failed", 0, False)


def test_run_eval_tool_refuses_bad_settings_without_starting(workbench):
    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]
    with pytest.raises(ValueError, match="at least 256"):
        server.run_eval(prompt_id, testset_id, max_tokens=50)
    assert server.list_runs() == []


def test_run_left_running_by_an_old_server_is_not_running_here(workbench):
    from workbench.db import connect
    from workbench.runs import create_run

    testset_id = server.import_testset(str(workbench), "emails")["testset_id"]
    prompt_id = server.save_prompt_version("classifier", "Label this email: {input}")["prompt_id"]
    conn = connect()
    run_id = create_run(conn, prompt_id, testset_id, "claude-haiku-5-5")  # saved, but no thread works on it
    conn.close()
    status = server.get_run_status(run_id)
    assert (status["status"], status["running_here"]) == ("running", False)
