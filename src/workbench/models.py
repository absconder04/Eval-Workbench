"""Call the model under test. This is the ONLY file that talks to Claude.

We use the Claude Code CLI in headless mode (`claude -p`), which runs on the
Claude Code subscription that is logged in on this computer, so no API key is
needed (decision D23). Everything else in the project calls call_model() and
never cares how the model is reached.
"""
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from dotenv import load_dotenv

# Only needed where Claude Code isn't logged in: copies CLAUDE_CODE_OAUTH_TOKEN
# from <project>/.env into the environment, where `claude` finds it.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

CLAUDE_COMMAND = "claude"
TIMEOUT_SECONDS = 120

# The model only sees this system prompt plus our filled-in template, nothing
# from Claude Code itself.
SYSTEM_PROMPT = "Follow the user's instructions exactly."


def build_command(model, effort):
    """The `claude` command line for one isolated, single-answer call."""
    return [
        CLAUDE_COMMAND,
        "-p",                         # print mode: answer once and exit
        "--model", model,
        "--effort", effort,
        "--output-format", "json",    # answer + token counts as JSON
        "--system-prompt", SYSTEM_PROMPT,  # replace Claude Code's own system prompt
        "--tools", "",                # no tools: the model can only answer
        "--strict-mcp-config",        # no MCP servers
        "--setting-sources", "",      # ignore our personal Claude Code settings
        "--disable-slash-commands",   # no skills or commands
        "--no-session-persistence",   # don't save eval calls as chat sessions
    ]


def call_model(prompt, model, effort="low", max_tokens=1024, run=subprocess.run):
    """Send one prompt and return a dict: text, latency_ms, input_tokens, output_tokens, error.

    Never raises. If something goes wrong, `error` says what and `text` is None,
    so one bad case doesn't stop a whole run. `run` is swapped for a fake in tests.
    """
    result = {
        "text": None,
        "latency_ms": None,
        "input_tokens": None,
        "output_tokens": None,
        "error": None,
    }
    env = {**os.environ, "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(max_tokens)}

    start = time.perf_counter()
    try:
        # The prompt goes in through stdin, so long emails or text starting
        # with "-" can't be mistaken for command-line options.
        # cwd is a neutral folder so Claude Code doesn't add details about our project.
        completed = run(
            build_command(model, effort),
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=TIMEOUT_SECONDS,
            cwd=tempfile.gettempdir(),
            env=env,
        )
    except FileNotFoundError:
        result["error"] = "The `claude` command was not found. Is Claude Code installed?"
        return result
    except subprocess.TimeoutExpired:
        result["error"] = f"No answer within {TIMEOUT_SECONDS} seconds."
        return result
    wall_ms = round((time.perf_counter() - start) * 1000)

    try:
        data = json.loads(completed.stdout)
    except json.JSONDecodeError:
        message = (completed.stderr or completed.stdout or "").strip()
        result["error"] = f"claude exited with code {completed.returncode}: {message[:500]}"
        return result

    # duration_api_ms is the model's own time, without the CLI's start-up time.
    result["latency_ms"] = data.get("duration_api_ms") or wall_ms
    usage = data.get("usage") or {}
    # Claude Code caches part of the prompt, so the input is spread over three counters.
    result["input_tokens"] = (
        usage.get("input_tokens", 0)
        + usage.get("cache_creation_input_tokens", 0)
        + usage.get("cache_read_input_tokens", 0)
    )
    result["output_tokens"] = usage.get("output_tokens")

    if data.get("is_error") or completed.returncode != 0:
        result["error"] = str(data.get("result") or data.get("subtype") or "unknown error")[:500]
        return result

    result["text"] = data.get("result")
    return result
