"""Tests for call_model. They use a fake `run`, so they never call Claude."""
import json
import subprocess

from workbench.models import call_model


def fake_run(stdout="", returncode=0, stderr="", raises=None):
    """Build a stand-in for subprocess.run that remembers how it was called."""
    calls = []

    def run(command, **kwargs):
        calls.append({"command": command, **kwargs})
        if raises:
            raise raises
        return subprocess.CompletedProcess(command, returncode, stdout, stderr)

    run.calls = calls
    return run


def claude_json(result="billing", is_error=False):
    return json.dumps({
        "type": "result",
        "is_error": is_error,
        "result": result,
        "duration_api_ms": 900,
        "usage": {
            "input_tokens": 2,
            "cache_creation_input_tokens": 500,
            "cache_read_input_tokens": 40,
            "output_tokens": 4,
        },
    })


def test_success_returns_text_latency_and_tokens():
    run = fake_run(stdout=claude_json("billing"))
    result = call_model("Classify: {email}", "claude-haiku-5-5", run=run)
    assert result == {
        "text": "billing",
        "latency_ms": 900,
        "input_tokens": 542,
        "output_tokens": 4,
        "error": None,
    }


def test_prompt_goes_through_stdin_and_settings_reach_the_command():
    run = fake_run(stdout=claude_json())
    call_model("--looks like an option", "claude-sonnet-5-5", effort="medium", max_tokens=50, run=run)
    call = run.calls[0]
    assert call["input"] == "--looks like an option"
    assert "--looks like an option" not in call["command"]
    assert call["command"][call["command"].index("--model") + 1] == "claude-sonnet-5-5"
    assert call["command"][call["command"].index("--effort") + 1] == "medium"
    assert call["command"][call["command"].index("--tools") + 1] == ""
    assert call["env"]["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] == "50"


def test_model_error_is_returned_not_raised():
    run = fake_run(stdout=claude_json("Usage limit reached", is_error=True), returncode=1)
    result = call_model("hi", "claude-haiku-5-5", run=run)
    assert result["text"] is None
    assert "Usage limit" in result["error"]


def test_output_that_is_not_json_becomes_an_error():
    run = fake_run(stdout="", stderr="Not logged in", returncode=1)
    result = call_model("hi", "claude-haiku-5-5", run=run)
    assert result["text"] is None
    assert "Not logged in" in result["error"]


def test_missing_claude_command_becomes_an_error():
    run = fake_run(raises=FileNotFoundError())
    result = call_model("hi", "claude-haiku-5-5", run=run)
    assert "not found" in result["error"]


def test_timeout_becomes_an_error():
    run = fake_run(raises=subprocess.TimeoutExpired("claude", 120))
    result = call_model("hi", "claude-haiku-5-5", run=run)
    assert "120 seconds" in result["error"]


# ---- Phase 3: retries with backoff, and the limit on calls at the same time ----

import threading
import time

import pytest

from workbench import models
from workbench.models import MAX_TRIES, is_temporary


def answers_in_turn(*replies):
    """A fake run that gives each reply in turn: a (stdout, returncode) pair per try."""
    replies = list(replies)
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        stdout, returncode = replies.pop(0)
        return subprocess.CompletedProcess(command, returncode, stdout, "")

    run.calls = calls
    return run


OVERLOADED = (claude_json("API Error: 529 Overloaded", is_error=True), 1)
OK = (claude_json("billing"), 0)


def test_temporary_errors_are_recognised():
    for error in ["API Error: 529 Overloaded", "Rate limit exceeded", "rate_limit_error", "HTTP 429 Too Many Requests",
                  "500 Internal Server Error", "Connection error.", "read ECONNRESET", "socket hang up"]:
        assert is_temporary(error), error
    for error in ["Not logged in", "Usage limit reached for today", "No answer within 120 seconds.",
                  "Claude's response exceeded the 500 output token maximum", "unknown error"]:
        assert not is_temporary(error), error


def test_temporary_error_is_retried_with_growing_waits():
    run = answers_in_turn(OVERLOADED, OVERLOADED, OK)
    waits = []
    result = call_model("hi", "claude-haiku-5-5", run=run, sleep=waits.append)
    assert (result["text"], result["error"]) == ("billing", None)
    assert len(run.calls) == 3
    assert 1 <= waits[0] <= 1.5 and 2 <= waits[1] <= 2.5  # 1 s, then 2 s, plus up to 0.5 s randomness


def test_gives_up_after_max_tries():
    run = answers_in_turn(*[OVERLOADED] * MAX_TRIES)
    waits = []
    result = call_model("hi", "claude-haiku-5-5", run=run, sleep=waits.append)
    assert len(run.calls) == MAX_TRIES == 5
    assert len(waits) == 4  # no wait after the last try
    assert [int(w) for w in waits] == [1, 2, 4, 8]
    assert result["text"] is None
    assert result["error"].endswith("(gave up after 5 tries)")


def test_lasting_errors_are_not_retried():
    run = answers_in_turn((claude_json("Usage limit reached", is_error=True), 1))
    waits = []
    result = call_model("hi", "claude-haiku-5-5", run=run, sleep=waits.append)
    assert (len(run.calls), waits) == (1, [])
    assert result["error"] == "Usage limit reached"
    missing = fake_run(raises=FileNotFoundError())
    call_model("hi", "claude-haiku-5-5", run=missing, sleep=waits.append)
    assert (len(missing.calls), waits) == (1, [])


def test_no_more_than_max_concurrent_calls_at_once(monkeypatch):
    monkeypatch.setattr(models, "_call_slots", threading.BoundedSemaphore(3))
    lock = threading.Lock()
    now = {"running": 0, "most": 0}

    def slow_run(command, **kwargs):
        with lock:
            now["running"] += 1
            now["most"] = max(now["most"], now["running"])
        time.sleep(0.05)
        with lock:
            now["running"] -= 1
        return subprocess.CompletedProcess(command, 0, claude_json("bug"), "")

    threads = [threading.Thread(target=call_model, args=("hi", "m"), kwargs={"run": slow_run}) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert now["most"] == 3
