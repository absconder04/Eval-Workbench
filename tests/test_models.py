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
