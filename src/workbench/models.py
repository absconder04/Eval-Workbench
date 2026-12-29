"""Call the model under test. This is the ONLY file that talks to Claude.

We use the Claude Code CLI in headless mode (`claude -p`), which runs on the
Claude Code subscription that is logged in on this computer, so no API key is
needed (decision D23). Everything else in the project calls call_model() and
never cares how the model is reached.
"""
import json
import logging
import os
import random
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from dotenv import load_dotenv

# Only needed where Claude Code isn't logged in: copies CLAUDE_CODE_OAUTH_TOKEN
# from <project>/.env into the environment, where `claude` finds it.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

log = logging.getLogger("workbench")

CLAUDE_COMMAND = "claude"
TIMEOUT_SECONDS = 120

# At most this many model calls at the same time, across every run and judge
# pass in this program. More would be faster but hits usage limits sooner.
MAX_CONCURRENT = int(os.environ.get("WORKBENCH_MAX_CONCURRENT", "5"))
# A semaphore is a counter of free "slots": a call takes one before it starts
# and gives it back when it ends; when none are free, the next call waits.
_call_slots = threading.BoundedSemaphore(MAX_CONCURRENT)

# Retrying (exponential backoff): a call that fails for a temporary reason is
# tried again after 1 s, 2 s, 4 s, 8 s (plus a little randomness), 5 tries in all.
MAX_TRIES = 5
BACKOFF_BASE_SECONDS = 1
# Error text that means "busy right now, try again later". Anything else
# (not logged in, usage limit reached, too few output tokens, our own
# 120-second timeout) is not retried: waiting a few seconds won't fix it.
TEMPORARY_ERROR = re.compile(
    r"overloaded|rate.?limit|too many requests|internal server error|service unavailable"
    r"|bad gateway|connection|econnreset|socket hang up|network error|\b(429|529)\b",
    re.IGNORECASE,
)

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


def is_temporary(error):
    """True if an error message looks like a short-lived problem worth retrying."""
    return TEMPORARY_ERROR.search(error) is not None


def call_model(prompt, model, effort="low", max_tokens=1024, run=subprocess.run, sleep=time.sleep):
    """Send one prompt and return a dict: text, latency_ms, input_tokens, output_tokens, error.

    Never raises. If something goes wrong, `error` says what and `text` is None,
    so one bad case doesn't stop a whole run. Temporary errors are retried with
    exponential backoff, and at most MAX_CONCURRENT calls run at once.
    `run` and `sleep` are swapped for fakes in tests.
    """
    for attempt in range(1, MAX_TRIES + 1):
        with _call_slots:  # wait for a free slot; it is given back after this one try
            result = _call_once(prompt, model, effort, max_tokens, run)
        error = result["error"]
        if error is None or not is_temporary(error):
            break
        if attempt == MAX_TRIES:
            result["error"] = f"{error} (gave up after {MAX_TRIES} tries)"
            break
        # Wait longer after each failure; the random part stops 5 parallel calls
        # from all retrying at the very same moment. No slot is held while waiting.
        delay = BACKOFF_BASE_SECONDS * 2 ** (attempt - 1) + random.uniform(0, 0.5)
        log.warning("call failed (%s); try %s of %s in %.1f s", error[:100], attempt + 1, MAX_TRIES, delay)
        sleep(delay)
    return result


def _call_once(prompt, model, effort, max_tokens, run):
    """One try: run `claude -p` once and turn its output into the result dict."""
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
