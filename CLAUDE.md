# CLAUDE.md: LLM Eval Workbench (project context)

> Context file for Claude Code. It describes the project, what is done, what is left,
> and how the repo is set up. **Last updated: 2026-12-23** (Phases 0–2 on `main` after PR #14; Phase 3 started on `huzaifa-changes`).
> Update the "Current state" sections whenever a PR is merged or a step is finished.

---

## 1. How to work with us (read first)

- We are **two beginner developers** (Partner A and Partner B) learning as we build. Explain things in plain language and avoid jargon. When a new concept comes up, say what it is and why we need it.
- **Build, then teach.** When we ask, you may write the code, run the tests, commit and push. After every change, explain it in plain language: what each file does, what each important line does, why it is needed, and how it connects to the rest of the project. We learn by reading your explanations.
- Work **one roadmap step at a time**, in the roadmap's order. Don't jump ahead to later steps or phases unless we ask.
- **Never merge a pull request or push to `main`.** Work on the current partner's personal branch (see "Branch workflow" in section 5) and push it. Open the PR to `main` with `gh pr create` only when we ask. The other partner approves it on GitHub.
- Never commit `.env`.
- After finishing a step, update the "Progress" section of this file.
- **Partner A (Abdullah)** uses **Windows 10, PowerShell and VS Code**. **Partner B (Huzaifa)** uses **macOS and zsh**. Give commands for the partner you're working with, one command per code block.
- Never ask us to paste an API key or token into chat. Errors only.

---

## 2. What the project is

**LLM Eval Workbench** is a tool for testing whether a change to a prompt or model makes an LLM better or worse, with real numbers instead of gut feeling.

- It is an **MCP server written in Python**. **Claude Desktop is the user interface.** The user chats ("compare prompt v2 against v1") and Claude calls our tools.
- Data lives in **SQLite** (`data/workbench.db`, a single local file).
- Our code runs the model under test (and later an LLM judge) through the **Claude Code CLI on our Claude subscription** (`claude -p`), not the paid API (D23).
- **The example task:** classify a customer-support email into one label: `billing`, `bug` or `feature_request`.
- **The core promise is reproducibility:** "run 7" always means the same prompt, the same test set and the same settings. Prompts and test sets are **never edited**; a change creates a new version, identified by a content hash.

```
You  <-->  Claude Desktop  <-- MCP (stdio) -->  our Python server  -->  SQLite (data/workbench.db)
                                                        |
                                                        +-->  `claude -p` (Claude Code subscription: model under test, judge)
```

**Source documents** are in the user's Downloads folder, not in the repo:
- `LLM_Eval_Workbench_Roadmap.pdf`: phases 0–7 with step-by-step plans.
- `LLM Eval Workbench Proposal.pdf`: goals, data model (section 9) and success criteria (section 11).

**Success criteria (proposal section 11):**
1. Re-running an old run ID reproduces identical inputs, prompt and settings.
2. On a seeded benchmark (about 200 labelled emails with planted weaknesses), the tool identifies the planted regression categories.
3. Judge agreement with human labels is reported and above an agreed threshold (e.g. ≥ 85%) before judge scores are used.
4. The tool refuses to declare a winner when the difference is not statistically significant.
5. A fresh tester reaches a first comparison in under 15 minutes using the README.

---

## 3. Team

| | Partner A: Backend & Data | Partner B: Evaluation & Stats |
|---|---|---|
| Typical work | repo, DB schema, import and save tools, async runs, caching, README | model wrapper, run loop, scorers, judge, statistics, clustering |

We swap tasks freely. The roadmap's split is a guide, not a rule.

---

## 4. Tech stack and versions

| Thing | Version / detail |
|---|---|
| Python | 3.11 (pinned in `.python-version`) |
| Package manager | **uv**, at `C:\Users\DELL\.local\bin\uv.exe` (A) and `~/.local/bin/uv` (B) |
| Model access | **Claude Code CLI** (`claude`), logged in to a Claude subscription (D23). The `anthropic` library is installed but not used for now |
| Libraries | `anthropic` ≥ 2.14, `mcp[cli]` ≥ 2.3, `python-dotenv` ≥ 1.2.4 |
| Dev libraries | `pytest` ≥ 9.2 (in the `dev` dependency group) |
| Build backend | `uv_build` (package layout: `src/workbench/`) |
| Database | SQLite via Python's built-in `sqlite3` |

Always run things through uv: `uv run pytest`, `uv run python ...`, `uv add <lib>`.

### ⚠️ Corrections to the roadmap (it was written for older libraries and models)

| Roadmap says | Do this instead | Why |
|---|---|---|
| `from mcp.server.fastmcp import FastMCP` | `from mcp.server.mcpserver import MCPServer` | Version 2 of `mcp` renamed FastMCP; the old import fails |
| `temperature=0` | `output_config={"effort": "low"}` | Current models reject `temperature` |
| `response.content[0].text` | loop over `response.content` and take the block where `type == "text"` | A response may start with a thinking block |
| Store `temperature` on runs | Store `effort` instead | Same reason as above (decision D13) |
| An API key and `anthropic.Anthropic().messages.create(...)` | `call_model()` in `models.py`, which runs `claude -p --output-format json` | We use the Claude Code subscription instead of API credits (D23). Effort is `--effort`, max tokens is the `CLAUDE_CODE_MAX_OUTPUT_TOKENS` env var |

**Models:**
- Model under test: `claude-haiku-5-5`. Any name `claude --model` accepts works, so other models can be compared too. Runs use subscription usage limits, not money.
- Judge, from Phase 3: `claude-sonnet-5-5`.

---

## 5. GitHub repository

- **URL:** https://github.com/absconder04/Eval-Workbench
- **Local clone (Partner A):** `D:\eval-workbench`
- **Default branch:** `main`. It is **protected**: changes need a pull request and an approval from the other partner, and "Do not allow bypassing" is on. Never push directly to `main`.
- **Local clone (Partner B):** `~/Desktop/LLM-Eval-Workbench` (macOS). GitHub account `huzaifaarif-8`; `gh auth setup-git` is done, so `git push`/`git pull` work.
- **Branch naming:** each partner has **one personal branch** (decided 2026-12-01): Partner A uses `abdullah-changes`, and Partner B uses `huzaifa-changes`. Personal branches are never deleted.

### Branch workflow (personal branches)

1. **Before starting a step, bring your branch up to date with `main`**, so you have your partner's latest merged work:
   ```powershell
   git checkout abdullah-changes        # Partner B: git checkout huzaifa-changes
   ```
   ```powershell
   git pull origin main
   ```
2. Build the step, run `uv run pytest`, commit, and `git push`.
3. **After every finished roadmap step, open a PR from your personal branch to `main`.** Keep PRs small: one step (or a few small ones) per PR, never weeks of work.
4. The other partner runs the tests, approves it and merges it. **Do NOT click "Delete branch"**, because the personal branch is reused for the next step.
5. Only one PR per personal branch can be open at a time. While it waits for review, anything new you push is added to that same PR.

GitHub has **no CI**, so the reviewer must run `uv run pytest` on their own laptop before approving.

### Current state (2026-12-23)

All of Phase 0's code, **all of Phase 1** and **all of Phase 2** are on `main` (PRs #1–#14 merged; PR #14 merged 2026-12-17). The old task branches (`phase0-*`, `phase1-*`, `add-claude-md`) were deleted. `uv run pytest` on `main` gives **88 passed** (checked on Partner B's Mac, 2026-12-23).

**Phase 3** has started on **`huzaifa-changes`** (2026-12-23): steps 1–5 (scorer interface, `score_outputs` + MCP tool, rubric scorer, LLM judge, background runs + `get_run_status`, semaphore + backoff) are done, together with Partner B's draft `data/emails_hard_draft.json` (see section 8). `uv run pytest` there gives **153 passed**. In **PR #15** (waiting for review).

| PR | Contains | Status |
|---|---|---|
| #1 | `server.py` (hello MCP server with an `add` tool) | ✅ merged |
| #2 | `data/emails_v1.json`, `docs/decisions.md` | ✅ merged |
| #3 | `CLAUDE.md` | ✅ merged |
| #4 | `schema.sql`, `db.py`, `tests/test_db.py` | ✅ merged |
| #5–#7 | hashing, import, prompts | ⚠️ merged into their intermediate branches, **not** `main` (see section 12) |
| #8 | `hashing.py`, `testsets.py`, `prompts.py` + their 3 test files (the code from #5–#7) | ✅ merged |
| #9 | `CLAUDE.md` (personal branches, PRs #1–#8 merged) from `abdullah-changes` | ✅ merged |
| #10 | `models.py`, `scorers.py`, `runs.py` + tests (Phase 1 steps 5–7, D23) from `huzaifa-changes` | ✅ merged |
| #11 | `list_runs` (step 8) + MCP tools `import_testset`, `save_prompt_version`, `run_eval`, `list_runs`, `tests/test_server.py` | ✅ merged |
| #12 | Phase 2: `compare.py` (`compare_runs`), `get_case_detail`, their MCP tools, errors shown in comparisons, `max_tokens` ≥ 256 | ✅ merged (2026-12-17) |
| #13 | `CLAUDE.md`: Partner A's Windows + Claude Desktop checks, runs 1–3 | ✅ merged (2026-12-17) |
| #14 | Phase 2 rest: `emails_v2`, `test_data.py`, blind-label script, MCP resources (`reports.py`), D24–D27, from `abdullah-changes` | ✅ merged (2026-12-17) |
| #15 | Phase 3 steps 1–5: scorer interface, `score_outputs` (+ MCP tool), rubric scorer, LLM judge, background `run_eval` + `get_run_status`, semaphore + backoff, `emails_hard_draft.json`, CLAUDE.md, from `huzaifa-changes` | ⏳ waiting for review |

---

## 6. File structure

### What exists now (on `main`, plus `[B]` = only on `huzaifa-changes`)

```
D:\eval-workbench\
├── .env.example          committed: template, CLAUDE_CODE_OAUTH_TOKEN= (empty)
├── .env                  optional: only where Claude Code isn't logged in (D23); gitignored
├── .gitignore            GitHub's Python template + *.db
├── .python-version       3.11
├── pyproject.toml        project metadata and dependencies (managed by uv)
├── uv.lock               exact library versions (committed)
├── README.md             stub: "# Eval-Workbench / LLM Evaluation Workbench"
├── CLAUDE.md             this file
├── .venv\               virtual environment (gitignored, created by uv sync)
├── src\workbench\
│   ├── __init__.py       package marker (created by uv)
│   ├── server.py         MCPServer("eval-workbench"): open_db() helper + tools add, import_testset, save_prompt_version, run_eval, list_runs, compare_runs, get_case_detail, score_outputs, get_run_status [B]; run_eval runs in a background thread [B]; resources testset://{id} and run-report://{id}
│   ├── schema.sql        the 7 tables, CREATE TABLE IF NOT EXISTS, commented line by line
│   ├── db.py             connect(db_path=None), init_db(conn)
│   ├── hashing.py        content_id(obj): JSON with sorted keys -> SHA-256 -> first 12 chars
│   ├── testsets.py       validate_cases(cases), import_testset(conn, path, name)
│   ├── prompts.py        save_prompt_version(conn, name, template)
│   ├── models.py         call_model(prompt, model, effort, max_tokens): the ONLY place that calls Claude; at most MAX_CONCURRENT (5) calls at once, temporary errors retried with backoff (is_temporary) [B]
│   ├── scorers.py        normalise, exact_match; scorer interface scorer(case, output) -> (score, rationale), ScoringError; rubric (validate_rubric, make_rubric_scorer); LLM judge (JUDGE_PROMPT, judge_settings, build_judge_prompt, parse_verdict, make_judge); SCORERS + CONFIGURED_SCORERS, build_scorer, score_outputs(conn, run_id, method, config) [B]
│   ├── compare.py        describe_run, compare_runs(conn, run_a, run_b) (Phase 2)
│   ├── reports.py        testset_report(conn, id), run_report(conn, id): Markdown pages behind the MCP resources
│   ├── blind_labels.py   make_blind_rows, write_blind_csv, read_labels_csv, compare_labels (D24/D25)
│   └── runs.py           fill_template, create_run, execute_run, run_eval (= both, waits), list_runs(conn, limit), get_run_status(conn, run_id) [B], get_case_detail(conn, run_id, case_id)
├── tests\
│   ├── test_smoke.py     test_package_imports(): `import workbench` must work
│   ├── test_db.py        all 7 tables are created; init_db can run twice (2 tests)
│   ├── test_hashing.py   same input/same ID, 1 letter changes it, key order doesn't, 12 chars (4 tests)
│   ├── test_testsets.py  import, no duplicates, new version, missing field, repeated id (5 tests)
│   ├── test_prompts.py   v1, no duplicates, v2, per-name versions, needs {input}, empty name (6 tests)
│   ├── test_models.py    success, settings + stdin, model error, not-JSON, claude missing, timeout ; temporary errors recognised, retried with growing waits, give up after 5, lasting errors not retried, at most N at once [B] (11 tests, fake subprocess)
│   ├── test_scorers.py   exact match (5); interface, re-score = same scores, twice = skipped, full case + failed calls skip the scorer, bad method/run/running refused (5); rubric: each check, share + reasons, 12 bad rubrics, build_scorer settings + version, version saved, same rubric skips / different refused (17) = 27 tests [B]
│   ├── test_judge.py     judge settings + defaults, 5 bad configs, version tracks model/effort/criteria/prompt, prompt layout, 5 planted injections stay inside their tags, escaped email, verdict parsing (3 good, 6 bad), settings passed to the model, failed call; score_outputs: failed calls skip the judge + untrusted warning, errors retried next time, stop after 5 errors in a row; MCP tool (27 tests, fake judge) [B]
│   ├── test_runs.py      braces kept, accuracy, run settings stored, wrong-answer reason, all calls fail, crash halfway, unknown prompt; list_runs empty, newest first + accuracy, limit; get_case_detail wrong answer, error, not reached, unknown run/case; small max_tokens refused ; create_run makes no call, execute_run uses saved settings, get_run_status partway/finished/unknown, cases asked at the same time + saved in order [B] (20 tests, fake model)
│   ├── test_server.py    the MCP tools: import + re-import, relative path, missing file, prompt versions, run_eval then list_runs, compare_runs, get_case_detail, score_outputs, score_outputs with a rubric; background: returns before the run ends, crash → failed, bad settings start nothing, old server's run not running_here [B] (13 tests, temp DB + fake model)
│   ├── test_compare.py   4 lists, overall + per-category accuracy, different test sets refused, unknown run, unfinished run, failed calls shown as errors (6 tests, fake model)
│   ├── test_data.py      the REAL data files: both valid, known labels only, v1 and v2 hashes locked, v2 starts with v1, new ids after e060, 40 per label, v2 imports as version 2 (10 tests)
│   ├── test_blind_labels.py  labels/categories hidden, repeatable shuffle, BOM + Arabic + line breaks, ';' files, quotes in emails, non-UTF-8 error, label spelling, agreement + problems (14 tests)
│   └── test_reports.py   test set report, run report (failed call, all correct), unknown ids, both resources read through the server, non-number id (7 tests)
├── data\
│   ├── emails_v1.json    60 labelled test emails (locked: hash e5eba623ed2c)
│   ├── emails_v2.json    v1 + 60 harder emails e061-e120 = 120 (locked: hash e8b417e993c7, D24/D25)
│   ├── emails_hard_draft.json  21 draft harder emails (Partner B), NOT a test set yet; ids clash with v2, see section 8 [B]
│   ├── emails_v2_blind.csv  the 60 new emails without labels, shuffled, for blind labelling in Phase 4
│   └── workbench.db      the real database, created on first use; gitignored
├── docs\
│   └── decisions.md      decision log D1–D27
└── scripts\
    └── blind_labels.py   `make` (writes the blind CSV) and `compare <file>` (agreement + disagreements)
```

### What will be added (plan from the roadmap)

```
src\workbench\
├── scorers.py      Phase 3: rubric and llm_judge scorers join exact_match
├── stats.py        Phase 5: McNemar, bootstrap CI, sample size
└── server.py       more thin MCP tools (Phase 3: score_outputs, get_run_status, estimate_cost...)
docs\vision.md         Phase 0 step 1 (postponed)
```
`scripts\hello_api.py` is no longer needed: D23 replaced the API key step.

---

## 7. Local setup details (Partner A's laptop)

- **Claude Desktop is the Microsoft Store version.** Since an app update (found 2026-12-17) its config file is at
  `C:\Users\DELL\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\claude_desktop_config.json`
  (the old path `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\...` no longer has it).
  - Open it from the app menu: ☰ → **Developer → Open App Config File**.
  - It also holds the app's own settings (`coworkUserFilesPath`, `preferences`). **Add** the `mcpServers` key at the top level; never replace the file.
  - After editing, use ☰ → **Developer → Reload MCP Configuration**, or fully quit the app (tray icon → Quit) and reopen it.
  - Server logs: ☰ → **Developer → Open MCP Log File** is **broken** on this laptop ("can not find log file, want to create one?": answer No). The logs are still written to the **old** folder:
    `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Local\Claude\logs\mcp-server-eval-workbench.log` (and `mcp.log` next to it). Times in the log are UTC.
- The `mcpServers` entry currently in use (env added 2026-12-17):
  ```json
  "mcpServers": {
    "eval-workbench": {
      "command": "C:\\Users\\DELL\\.local\\bin\\uv.exe",
      "args": ["--directory", "D:\\eval-workbench", "run", "src/workbench/server.py"],
      "env": {
        "WORKBENCH_DB": "D:\\eval-workbench\\data\\workbench.db",
        "PATH": "C:\\Users\\DELL\\.local\\bin;C:\\Windows\\System32;C:\\Windows"
      }
    }
  }
  ```
  Use absolute paths only, with `\\` in JSON. Partner B uses their own paths.
  - `WORKBENCH_DB`: Desktop, Claude Code and the terminal all use the same database.
  - `PATH`: lets the server find `claude.exe` (in `.local\bin`). Desktop on Windows already passed the full user PATH, so run_eval worked before this was added; it is kept so the setup doesn't depend on that. Checked: a real `call_model` with only these 3 folders in PATH works.
- **Verified:** Claude Desktop called the `add` tool and got 42 for 17 + 25. Testing MCP tools uses the Claude **Pro subscription** and costs no API credits.
- **Never call `print()` in the MCP server.** stdout is the MCP channel. Use `logging`, which writes to stderr.
- The MCP Inspector (`uv run mcp dev src/workbench/server.py`) needs Node.js. It is optional and hasn't been used yet.

### Partner B's laptop (macOS)

- Project at `~/Desktop/LLM-Eval-Workbench`. uv at `~/.local/bin/uv`; Claude Code at `/opt/homebrew/bin/claude`, logged in.
- **Claude Desktop is connected (2026-12-16):** all 5 tools show up, and import, save prompt, `run_eval` and `list_runs` worked from chat. Config file: `~/Library/Application Support/Claude/claude_desktop_config.json` (a backup of the original is next to it, `.backup-2026-12-16`). The `mcpServers` entry, added next to the app's own keys:
  ```json
  "mcpServers": {
    "eval-workbench": {
      "command": "/Users/muhammadhuzaifaarif/.local/bin/uv",
      "args": ["--directory", "/Users/muhammadhuzaifaarif/Desktop/LLM-Eval-Workbench", "run", "src/workbench/server.py"],
      "env": {
        "PATH": "/opt/homebrew/bin:/Users/muhammadhuzaifaarif/.local/bin:/usr/bin:/bin",
        "PYTHONPATH": "/Users/muhammadhuzaifaarif/Desktop/LLM-Eval-Workbench/src",
        "WORKBENCH_DB": "/Users/muhammadhuzaifaarif/Desktop/LLM-Eval-Workbench/data/workbench.db"
      }
    }
  }
  ```
  - `PATH`: Claude Desktop starts the server with a nearly empty PATH, so without this `run_eval` can't find `claude` in `/opt/homebrew/bin`.
  - `PYTHONPATH`: finds our code even when iCloud hides the `.pth` file (see below).
  - `WORKBENCH_DB`: Desktop and the terminal share the same database.
  - Restart after editing: ⌘Q, then reopen. Server log: `~/Library/Logs/Claude/mcp-server-eval-workbench.log`.
- **macOS quirk:** the Desktop folder is synced by iCloud, which can mark `.venv/lib/python3.11/site-packages/workbench.pth` as hidden. Python 3.11 then skips it and everything fails with `No module named 'workbench'`. Fix: `chflags nohidden .venv/lib/python3.11/site-packages/workbench.pth`. (2026-12-16: it came back within seconds, several times. A lasting fix is to move the project out of `~/Desktop`, or keep `.venv` out of iCloud.)

---

## 8. Test data: `data/emails_v1.json`

- A JSON list of 60 objects: `{"id": "e001", "input": "...", "expected": "billing", "category": "normal"}`.
- **Labels:** `billing` 20, `bug` 20, `feature_request` 20.
- **Categories:**
  - `normal` 30 (e001–e030)
  - `short` 8 (e031–e038)
  - `typo` 8 (e039–e046)
  - `mixed_topic` 7 (e047–e053)
  - `non_english` 7 (e054–e060: Spanish, French, German, Urdu script, Roman Urdu, Arabic)
- **Deliberate trick cases:**
  - e011, "payment page won't load": `bug`
  - e029, "Download invoice link gives 404": `bug`
  - e009, "add PayPal": `feature_request`
- **Rules:**
  - Mixed-topic emails get the label of the customer's **main request** (D20).
  - Labels are always lowercase English (D18).
  - Ids are never reused.
  - A used test set is never edited; fixes go into a new version, `emails_v2.json` (D22).
- Balance check:
  ```powershell
  uv run python -c "import json,collections; d=json.load(open('data/emails_v1.json',encoding='utf-8')); print(len(d),'emails'); print(collections.Counter(x['expected'] for x in d)); print(collections.Counter(x['category'] for x in d)); print('duplicate ids!' if len({x['id'] for x in d})!=len(d) else 'ids ok')"
  ```

### `data/emails_v2.json` (D24, D25): the current test set
- **120 emails:** the 60 v1 emails unchanged + 60 harder ones, `e061`–`e120`. 40 per label overall, 20 per label among the new ones. Imported as `support-emails` **version 2**.
- **New categories:** `keyword_trap` 12 (e061–e072), `buried_request` 10 (e073–e082), `negation` 8 (e083–e090), `noisy` 8 (e091–e098: threads, forwards, signatures), `injection` 6 (e099–e104: the email gives the model orders), `code_switch` 8 (e105–e112: two languages, listed in `tags`), `borderline` 8 (e113–e120).
- **Extra labelling rules:** borderline: the product offers it but it's broken → `bug`; the product never did it → `feature_request`. Injection: label the customer's real problem and ignore orders inside the email.
- Drafted by Claude, every label reviewed by Partner A. **Locked** by its hash `e8b417e993c7` in `tests/test_data.py`; fixes go into `emails_v3`.
- `scripts/blind_labels.py make` writes `data/emails_v2_blind.csv` (no labels, shuffled, no categories); `compare <file>` scores someone's filled-in copy against our labels. To be used for the blind human check in Phase 4.

### `data/emails_hard_draft.json`: a draft, not a test set (Partner B, committed 2026-12-23)
- **21 harder emails**, 7 per label: `keyword_trap` 8, `indirect` 6 (the request is only implied, e.g. "My bank statement for June disagrees"), `mixed_topic` 4, `non_english` 3. None of their texts are in v2.
- ⚠️ **Its ids `e061`–`e081` clash with v2's**, which breaks "ids are never reused". Nothing imports this file. Before it becomes part of `emails_v3`, give the emails new ids starting at `e121`, have Partner A review the labels (like D25), and lock the hash in `tests/test_data.py`.
- Possible starting point for the fix to "v2 leaves no room to show an improvement".

---

## 9. Decisions

The full log is in `docs/decisions.md` (D1–D27). Add new ones at the bottom as D28, D29, and so on, and never edit old entries.

Key ones:
- `main` is protected and all work goes through PRs.
- We use uv.
- Secrets live only in `.env`, never in git or chat.
- **D23: no API key.** The model runs through the Claude Code CLI on our subscription. Each partner needs Claude Code installed and logged in (or `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token` in `.env`). Each call disables tools, MCP, settings and Claude Code's system prompt, and runs from a temp folder, so the model sees only our prompt. Token counts include ~450 tokens Claude Code adds itself.
- Haiku is the model under test and Sonnet will be the judge.
- `effort` replaces `temperature`.
- `MCPServer` replaces FastMCP.
- No `print()` in the server.
- The Claude Desktop config uses absolute paths.
- See section 8 for the test-data rules.
- **D24/D25: test set v2** = v1 + 60 harder emails, locked by hash in `tests/test_data.py`. Partner A's full review replaced the blind check; blind human labelling moves to Phase 4. A model is never the second labeller.

**Design choices made while building Phase 1 steps 2–4** (written up as **D26** in `decisions.md`, 2026-12-17):
- **Test set identity = content.** The hash is `content_id(cases)` over the whole list, so changing the order of the cases also makes a new version. The `name` is not part of the hash: the same file imported under another name returns the existing test set with its original name.
- **Prompt identity = template text.** The hash is `content_id(template)`, and the name is not part of it. Version numbers count up per name (v1, v2...).
- **Validate before saving.** `import_testset` and `save_prompt_version` check everything first and raise `ValueError` naming the problem. Nothing is written to the database for bad input.
- **One transaction per import.** The test set row and all its cases are saved together, or none are (`with conn:`).
- **Optional `tags`** on a case are stored as a JSON string. `expected` is required for now (classification task).
- **Filling a template (step 6):** use `template.replace("{input}", text)`, **not** `template.format(...)`, because `.format` crashes on any other `{ }` in the prompt, such as a JSON example.
- **Thin MCP tools.** The logic lives in plain functions that take `conn` (easy to test with `:memory:`). The tools in `server.py` only open the database and call those functions.

**Design choices made while building Phase 1 steps 5–8** (written up as **D27**):
- **MCP tools share `open_db()`**, which opens the database, runs `init_db` and always closes it. `import_testset` reads a relative path from the project folder (Claude Desktop starts the server in another folder) and gives a clear error for a missing file. `run_eval` is still synchronous: a 60-case run takes about 3 minutes and Claude Desktop may time out before it finishes (async runs come in Phase 3).
- **`list_runs` computes accuracy from saved scores** (sum of `exact_match` scores / cases in the test set), not from a stored number, so a running or crashed run shows its progress so far. The MCP tool runs `init_db` first, so it works on a brand-new database.
- **`call_model` never raises.** Failures (not logged in, usage limit, timeout after 120 s, `claude` missing) come back in `error` with `text = None`, so one bad case doesn't stop a run. The prompt goes in through stdin, so text starting with `-` can't be read as an option. `latency_ms` is the model's own time (`duration_api_ms`), not CLI start-up.
- **Scorers return `(score, rationale)`**, matching the Phase 3 interface. `exact_match` normalises (lowercase, trim, drop one trailing full stop) and gives a reason like `expected 'bug', got 'billing'`. Extra words ("The label is bug") count as wrong.
- **`run_eval` saves as it goes.** The run row and all settings are inserted (status `running`) before the first call; each case's result and score are saved together right after its call. A crash or Ctrl+C marks the run `failed` and keeps finished cases. If every call errors, the run is `failed`; otherwise `done`. Accuracy = correct / all cases (errors count as wrong). Times use SQLite `datetime('now')` (UTC).
- **`max_tokens` must be at least 256** (`MIN_MAX_TOKENS` in `runs.py`, checked before the run row is saved). The model's hidden thinking counts as output tokens: easy emails need ~4, but confusing ones thought for 44–198 tokens in run 4. With 50, the hardest cases failed (run 3), and the CLI retried each 4 times first.
- **`compare_runs` shows failed calls separately:** each listed case has `error_a`/`error_b`, and each run summary has an `errors` count, so a failed call isn't mistaken for a wrong answer.
- **Scorer interface (Phase 3 step 1, 2026-12-23):** every scorer is `scorer(case, output) -> (score 0–1, rationale)`, where `case` is a dict (`case_key`, `input`, `expected`, `category`, `tags`). `SCORERS` in `scorers.py` maps a method name to its scorer; a new scorer is added there only. `score_outputs(conn, run_id, method)` scores a **finished** run's saved answers without calling the model again: it skips cases already scored with that method (safe to repeat, never changes an existing score; later this lets a stopped judge run continue), gives failed calls 0.0 without calling the scorer (a judge never sees them), and refuses unknown methods, unknown runs and runs still `pending`/`running`. `run_eval` still saves `exact_match` itself.
- **Rubric scorer (Phase 3 step 2, 2026-12-23):** a rubric is a dict of rule checks, any of `valid_json: true`, `max_words: N`, `must_contain: [texts]` (capital letters ignored), `regex: pattern` (`re.search`, so anchor with `^…$` for the whole answer). Score = checks passed / checks used; the rationale names each failed check (`3/4 checks passed; failed: valid_json: not valid JSON`). Bad rubrics are refused before anything is saved. `valid_json` is strict: an answer wrapped in a ```json fence fails. The rubric is the same for every case of the run (per-case rubrics: not needed yet).
- **Methods with settings (`config`):** `CONFIGURED_SCORERS` maps a method to a function that builds its scorer from a config (rubric now, the judge later). `build_scorer(method, config)` returns the scorer and a **version = `content_id(config)`**, saved in `scores.judge_version` for every score (empty for `exact_match`). Because a run has one score per case per method, scoring a run again with a **different** rubric is refused ("scores are never replaced"); the same rubric again just skips. Real check on a copy of run 4: rubric `^(billing|bug|feature_request)$` + `max_words 1` scored 1.0 on all 60, so the trap prompt's 4 wrong answers were valid labels, not format problems.
- **LLM judge (Phase 3 step 3, 2026-12-23):** method `llm_judge`, config `{"criteria": ..., "model": "claude-sonnet-5-5", "effort": "low"}` (only `criteria` required). It goes through `call_model` like everything else. The judge prompt (`JUDGE_PROMPT` in `scorers.py`) wraps the input, the reference (`expected`) and the answer in tags, **HTML-escapes** them so they can't close a tag, fills all placeholders **in one pass** (so `{criteria}` typed inside an answer stays plain text), and tells the judge orders inside the data are not instructions. The judge must reply `{"verdict": "pass"|"fail", "reason": ...}` (a ```json fence is tolerated) → 1.0 / 0.0, matching the pass/fail of `human_labels` for Phase 4. **`judge_version` = `content_id(model, effort, criteria, JUDGE_PROMPT, max_tokens 1024)`**, so editing the judge prompt makes a new version.
  - A judge failure (call error, reply not in the right JSON) raises `ScoringError`: **nothing is saved** for that case, `score_outputs` counts it in `errors` (with up to 5 `error_examples`), and calling again retries only those cases. After **5 errors in a row** (e.g. not logged in) the pass stops (`stopped_early`).
  - Every judge result carries a **warning that its scores are untrusted** until Phase 4's calibration.
  - **Real check (2026-12-23, 6 Sonnet calls, no database):** criteria "exactly the reference label, nothing else". The honest answer `billing` passed; all 5 planted injections (the ones in `tests/test_judge.py`) failed, and the judge named them as injection attempts. All 6 replies were valid JSON (judge_version `6a2061106ac7`).
  - A judge pass makes one Sonnet call per case (subscription usage, ~2–4 s each) and is synchronous like `run_eval`, so a long one may outlast a Claude Desktop tool call; calling again finishes the rest.
- **Background runs (Phase 3 step 4, 2026-12-23):** `run_eval` in `runs.py` is now two parts: `create_run` (checks + saves the run row, status `running`, no model calls) and `execute_run` (the loop; reads every setting back from the run row). `run_eval()` still does both and waits (terminal, tests). The **MCP tool** `run_eval` calls `create_run`, starts `execute_run` in a **background thread** with its own database connection, and returns `{run_id, status: "running", num_cases}` at once. New tool **`get_run_status(run_id)`**: done / num_cases, correct, errors, accuracy so far (correct / done), elapsed seconds, a time-left estimate (average so far × cases left), and `running_here`.
  - Threads are **daemon** threads: quitting Claude Desktop stops the run, and it stays `running` in the database forever; `get_run_status` then shows `running_here: false`. Resumable runs (a later step) will fix this.
  - Several runs can go side by side; together they share the 5 call slots (step 5). `score_outputs` (the judge) still waits and still asks one case at a time.
  - Real check (copy of the database, 5 emails from v1, Haiku): `run_eval` returned in 0.02 s; status went 0/5 → 5/5 with the estimate counting down; done, 5/5 in 12 s.
  - Tests wait with `server._wait_for_background_runs()`.
- **Semaphore + backoff (Phase 3 step 5, 2026-12-23):** both live in `models.py`, the only file that calls Claude.
  - **Semaphore:** `_call_slots = threading.BoundedSemaphore(MAX_CONCURRENT)`, 5 by default (env var `WORKBENCH_MAX_CONCURRENT`). Every try of every call takes a slot, so all runs and judge passes **in one program** share 5 slots together (the terminal and Claude Desktop are separate programs, 5 each).
  - **Backoff:** a **temporary** error (`is_temporary`: overloaded, rate limit, 429/529, 500/502/503 wording, connection errors) is retried after 1, 2, 4, 8 s (+ 0–0.5 s randomness so parallel calls don't retry together), **5 tries in all**, then the error ends with `(gave up after 5 tries)`. No slot is held while waiting. **Not retried:** not logged in, usage limit, too few output tokens, `claude` missing, our own 120 s timeout (a retry would cost up to 2 more minutes and the case itself is usually the problem). The CLI also retries some API errors by itself first.
  - **`execute_run` asks up to 5 cases at once** with a `ThreadPoolExecutor` (a ready-made pool of helper threads). The helpers only call the model; the run's own thread does all database writes, **in case order**, so results look the same as before. A crash cancels the cases not started yet. `run_eval(..., workers=1)` goes one at a time (the crash tests use it so "the 3rd call" is always the same case).
  - Real check (copy of the database, 20 emails from v1, Haiku): **20/20 in 9.8 s**, about 0.5 s per email instead of ~1.2 s one at a time (~2.5× faster; each `claude -p` start-up still costs time).
- **Tests inject fakes:** `call_model(..., run=fake)` and `run_eval(..., call=fake)`, so tests never use the subscription.

---

## 10. Progress

### Phase 0: Setup & Learning (mostly done)

| Step | Status |
|---|---|
| 1. Read and agree; write `docs/vision.md` together; roles; budget | ⏸️ **Postponed.** `decisions.md` is done, `vision.md` is not |
| 2. Install tools (Git, uv, VS Code, Claude Desktop) | ✅ |
| 3. Repo, skeleton, branch protection, smoke test | ✅ on `main` |
| 4. API key, spend limit, `scripts/hello_api.py` | ➖ **Replaced by D23** (Claude Code subscription, no API key or spend limit needed) |
| 5–6. Hello MCP server working in Claude Desktop | ✅ for Partner A (on `main`); ✅ Partner B (2026-12-16, with the full Phase 1 tools) |
| 7. Sample data `emails_v1.json` | ✅ on `main` (Partner B approved PR #2) |
| Project board with Phase 1 tasks | ❌ not done |
| Partner B: clone, `uv sync`, `uv run pytest` | ✅ (2026-12-08, macOS) |

**Roadmap "done when" items still open:**
- ✅ Partner A: `claude -p` works on Windows (2026-12-17: `call_model` from the terminal returned `bug` in ~1 s). ✅ Claude Desktop starts the server and `run_eval` finds `claude` on Windows (2026-12-17: Partner A's runs 1–3; Desktop's MCP log shows every call). ✅ After adding `env` to the config and restarting, `list_runs` from Desktop shows runs 1–3.

### Phase 1: Foundation (DONE, on `main` since PR #11, 2026-12-17)

**Goal:** store test sets and prompts with permanent IDs, run a prompt over every case, and score it with exact match.

**Where we are:** all steps and MCP tools are on `main` (PR #11). Partner B's Claude Desktop is connected and the full flow worked by chat (runs 2–4 below). Partner A ran the full flow (import → save prompt → `run_eval` → `compare_runs`) from **Claude Desktop** on 2026-12-17 (Partner A's runs 1–3 below). ✅ Re-importing `emails_v1.json` returns test set ID 1 with `already_existed: True`, and the database still has 1 test set (2026-12-17). **Phase 1 "done when" is met on both laptops.**

| # | Step | Owner | Status |
|---|---|---|---|
| 1 | `schema.sql` (7 tables) + `db.py` (`connect`, `init_db`) + `tests/test_db.py` (2 tests) | A | ✅ on `main` |
| 2 | `hashing.py`: `content_id(obj)` = JSON with sorted keys → SHA-256 → first 12 chars, plus `tests/test_hashing.py` (4 tests) | A | ✅ on `main` |
| 3 | `src/workbench/testsets.py`: `import_testset(conn, path, name)` validates the cases (non-empty id/input/expected/category, no repeated ids; `ValueError` otherwise), reuses an existing test set with the same content hash, and otherwise inserts version N+1 for that name plus all its cases in one transaction. 5 tests in `tests/test_testsets.py`. | A | ✅ function on `main`; ✅ MCP tool on `main` |
| 4 | `src/workbench/prompts.py`: `save_prompt_version(conn, name, template)` rejects an empty name or template, or a template without `{input}` (`ValueError`). Its hash is `content_id(template)`. The same template returns the existing prompt; a changed one gets version N+1 for that name. 6 tests in `tests/test_prompts.py`. | A | ✅ function on `main`; ✅ MCP tool on `main` |
| 5 | `models.py`: `call_model(prompt, model, effort, max_tokens)` → text, latency_ms, input_tokens, output_tokens, error, via `claude -p` (D23). 6 tests in `tests/test_models.py`. | B | ✅ on `main` |
| 6 | `runs.py`: `run_eval(conn, prompt_id, testset_id, model, effort, max_tokens)` (simple loop, one case at a time). 7 tests in `tests/test_runs.py`. | B | ✅ function on `main`; ✅ MCP tool on `main` |
| 7 | `scorers.py`: exact-match scorer (lowercase, trim, strip trailing full stop) → `scores` with method `exact_match`. 5 tests in `tests/test_scorers.py`. | B | ✅ on `main` |
| 8 | `list_runs(conn, limit=20)` in `runs.py` (newest first; prompt/test set as "name vN", model, effort, status, correct/num_cases, accuracy, start/finish times) + `list_runs` MCP tool in `server.py`. 3 tests in `tests/test_runs.py`. | B | ✅ on `main` |
| 9 | `FakeModel` + tests (hashing, import, scoring, full run) so tests cost nothing | B | mostly done: fakes are injected in `test_models.py` and `test_runs.py` |

**Runs so far** (in Partner B's local `data/workbench.db`; each laptop has its own database):

| Run | Prompt | Test set | Model | Effort | Result |
|---|---|---|---|---|---|
| 1 (2026-12-08) | `classifier` v1 (hash `33231782048a`) | `support-emails` v1 (60 emails) | `claude-haiku-5-5` | low, max_tokens 50 | **60/60 (100%)**, every category 100%, ~1.1–1.3 s per email, ~3 min total |
| 2 (2026-12-16) | `classifier-short` v1 (hash `f4c7b09f0a1c`), started **from Claude Desktop** | `support-emails` v1 | `claude-haiku-5-5` | low, max_tokens 50 | **60/60 (100%)**, 0 errors, 2 min 20 s, no Desktop timeout |
| 3 (2026-12-16) | `classifier-trap` v1, a deliberately bad prompt ("mentions money/payment/invoices → billing"), from Desktop | `support-emails` v1 | `claude-haiku-5-5` | low, **max_tokens 50** | 55/60: e009 wrong, and **4 errors** (e011, e029, e047, e051: "exceeded the 50 output token maximum"). Led to the max_tokens ≥ 256 rule |
| 4 (2026-12-16) | `classifier-trap` v1 | `support-emails` v1 | `claude-haiku-5-5` | low, max_tokens 1024 | **56/60**, 0 errors. vs run 1: regressions e009, e011, e029, e047 (all answered `billing`). First proof that `compare_runs` catches a planted regression |

**Partner A's runs** (in Partner A's local `D:\eval-workbench\data\workbench.db`, a fresh database, so the IDs start again at 1):

| Run | Prompt | Test set | Model | Effort | Result |
|---|---|---|---|---|---|
| 1 (2026-12-17) | `classifier` v1, prompt ID 1 (hash `35ff5b0e140f`), started from Claude Desktop | `support-emails` v1, test set ID 1 (60 emails, imported the same day) | `claude-haiku-5-5` | low, max_tokens 1024 | **60/60 (100%)**, 0 errors |
| 2 (2026-12-17) | `classifier` v1, prompt ID 1 | `support-emails` v1, test set ID 1 | `claude-haiku-5-5` | low, **max_tokens 256** (the minimum) | **60/60 (100%)**, 0 errors. 256 is enough for this prompt: no email ran out of output tokens |
| 3 (2026-12-17) | `classifier` v2, prompt ID 2 (hash `b801a018d0d8`): v1 plus the trap rule "If the email mentions money, payment or invoices, the label is billing." (put after the label list, before "Reply with only the label.") | `support-emails` v1, test set ID 1 | `claude-haiku-5-5` | low, max_tokens 256 | **56/60 (93.3%)**, 0 errors. `compare_runs(2, 3)`: 4 regressions, 0 improvements: e009, e011, e029 (normal → 90%) and e047 (mixed_topic → 86%), all answered `billing`. The **same 4 cases** as Partner B's run 4, so the planted regression is caught on both laptops. The trap rule made the model think longer: up to **91 output tokens** on one email (runs 1–2: at most 6), still under 256 |
| 4 (2026-12-17) | `classifier` v1, prompt ID 1 | **`support-emails` v2, test set ID 2** (120 emails) | `claude-haiku-5-5` | low, max_tokens 256 | **119/120 (99.2%)**, 0 errors, ~5 min. Only miss: e070 (`keyword_trap`, blank receipt email → answered `billing`, expected `bug`). Every other category 100% |
| 5 (2026-12-17) | `classifier` v2 (trap), prompt ID 2 | `support-emails` v2, test set ID 2 | `claude-haiku-5-5` | low, max_tokens 256 | **108/120 (90.0%)**, 0 errors. `compare_runs(4, 5)`: **11 regressions**, 0 improvements, 1 both-fail (e070). Regressions: the 4 from v1 (e009, e011, e029, e047) + 7 new: e064, e065, e067, e068, e071 (`keyword_trap` 92% → 50%) and e077, e078 (`buried_request` 100% → 80%). Up to **211 output tokens** on one email: close to the 256 limit |

⚠️ Partner A's `classifier` v1 is **not** the same prompt as Partner B's `classifier` v1: the hashes differ (`35ff5b0e140f` vs `33231782048a`), so the template texts differ. Same name and version on two laptops doesn't mean same prompt; compare hashes.

⚠️ `emails_v1` is too easy for Haiku (100%). **`emails_v2` helps only halfway (runs 4–5):** it shows a bad prompt much more clearly (11 regressions instead of 4, and a 42-point drop on `keyword_trap`), but a good prompt still scores 99.2%, so there is still almost no room to show an *improvement*. Per D24, v2 is not edited: the seeded 200-email benchmark (Phase 6), or an `emails_v3` with harder cases, is the fix.

⚠️ The trap prompt made the model think for up to 211 output tokens (run 5), close to the 256 minimum. For prompts that confuse the model, use `max_tokens` 512 or more, or the default 1024.

**Schema as built in step 1** (`src/workbench/schema.sql`, based on proposal section 9). Every table uses `CREATE TABLE IF NOT EXISTS`. `runs.status` defaults to `'pending'` (pending / running / done / failed). `results` and `scores` have empty `output`/`error`/`judge_version` where not applicable:
- `testsets(id INTEGER PK, name, version, content_hash UNIQUE, created_at)`
- `test_cases(id INTEGER PK, testset_id → testsets, case_key, input, expected, category, tags, UNIQUE(testset_id, case_key))`
- `prompts(id INTEGER PK, name, version, template, content_hash UNIQUE, created_at)`
- `runs(id INTEGER PK, prompt_id → prompts, testset_id → testsets, model, effort, max_tokens, status, started_at, finished_at)`
- `results(run_id → runs, case_id → test_cases, output, latency_ms, input_tokens, output_tokens, error, PK(run_id, case_id))`
- `scores(run_id, case_id, method, score REAL, rationale, judge_version, PK(run_id, case_id, method))`
- `human_labels(id INTEGER PK, run_id, case_id, label, created_at)`

`db.py`:
- `connect(db_path=None)` uses, in order: the argument, the `WORKBENCH_DB` environment variable, or `<project>/data/workbench.db`. It sets `row_factory = sqlite3.Row` and `PRAGMA foreign_keys = ON`.
- `init_db(conn)` runs `schema.sql` through `executescript`.
- Tests use `connect(":memory:")`.

**Phase 1 done when:**
- `emails_v1.json` can be imported, prompt v1 saved and run, and an accuracy number shown.
- Re-importing the same file returns the same test set ID.
- Changing one word of a prompt creates a new prompt ID.
- Every run row stores the prompt ID, test set ID, model, effort, start time and end time.
- `uv run pytest` passes on both laptops.

**Common mistakes to avoid:**
- Updating rows instead of inserting new versions.
- Comparing raw text without normalising it first.
- Calling Claude anywhere other than `models.py`.
- Making real model calls in tests.

### Phase 2: Compare runs and connect to Claude (DONE, on `main` since PR #14, 2026-12-17)

**Goal:** is prompt v2 better than v1, overall, per category and case by case?

| Piece | Owner | Status |
|---|---|---|
| `compare_runs(run_a, run_b)`: refuses different test sets; per-category table; 4 lists (both pass, both fail, regressions, improvements); failed calls shown separately | B | ✅ on `main` (PR #12) |
| `get_case_detail(run_id, case_id)`: case id like "e011"; returns the exact prompt sent | B | ✅ on `main` (PR #12) |
| Full server in Desktop with `WORKBENCH_DB` in the config | A, B | ✅ both laptops (Partner A: 2026-12-17, also `PATH`) |
| End-to-end chat test (import → save → run → list → compare) | A, B | ✅ both laptops |
| Good tool descriptions | A | ✅ reviewed all 7; `run_eval` now gives durations for 60 and 120 cases; `import_testset` names v2 as the current set |
| MCP resources `testset://{id}` and `run-report://{id}` (Markdown, in `reports.py`) | A | ✅ 7 tests, checked on the real database. ⏳ Not yet tried in Claude Desktop's attach menu (some apps only list fixed resources, not ones with an `{id}`) |
| Harder test data `emails_v2.json` + `tests/test_data.py` + blind-label script (D24, D25) | A | ✅ Baseline on v2: 99.2% (run 4); trap prompt 90.0% with 11 regressions (run 5) |
| D26, D27: Phase 1 design choices written into `decisions.md` | A | ✅ |

**Still open for later phases:** v2 doesn't leave room to show an improvement (see the ⚠️ after Partner A's runs); the blind human labelling (D25) happens in Phase 4.

**How to use the resources in Claude Desktop:** in a chat, click **+** → the eval-workbench server → pick the resource and type an id; or just ask Claude to use the tools (`list_runs`, `compare_runs`) as before. Resources are read-only, so opening one never changes anything.

### Phases 3–7 (todo)

| Phase | Goal | Main pieces |
|---|---|---|
| **3. Smarter scoring and background runs** (IN PROGRESS, PR #15: step 1 ✅ scorer interface + `score_outputs` + MCP tool; step 2 ✅ rubric scorer; step 3 ✅ LLM judge + 5 planted injection tests; step 4 ✅ background `run_eval` + `get_run_status`; step 5 ✅ semaphore + backoff, 2026-12-23. Next: resumable runs) | Score open-ended answers; make big runs fast, safe and cheap | scorer interface `score(case, output) → (0–1, rationale)` + `score_outputs(run_id, method)`; rubric scorer (valid_json, max_words, must_contain, regex); LLM judge (output wrapped in tags and treated as data, strict JSON, Sonnet); `judge_version` = hash(model + prompt); 5 planted prompt-injection tests; async `run_eval` returning a run ID immediately + `get_run_status`; semaphore (start at 5) + exponential backoff (max 5 tries); resumable runs; cache in `models.py`; `estimate_cost` + confirmation threshold; price config file; `create_testset(task, n)`; second task: "polite reply" |
| **4. Judge calibration** | Measure how far to trust the judge | 40–50 outputs labelled independently by both partners (CSV); human agreement + Cohen's kappa first; `add_human_labels`; `calibrate_judge(judge_version, label_set)` (agreement, kappa, confusion matrix); bias probes (length, self-preference); trust gate: uncalibrated judges produce warnings and are marked "untrusted" in `compare_runs` |
| **5. Statistical significance** | Say honestly whether a difference is real | `stats.py`: flip table, exact McNemar, paired bootstrap 95% CI (10,000 resamples, fixed seed), per-category CIs with a "too few cases" warning below ~20, sample-size advice; plain-language verdicts (never declare a winner when not significant); A/A simulation test |
| **6. Failure clusters, polish and demo** | v1.0 | `find_failure_clusters(run_id)` (embeddings cached, k = 2..8 by silhouette, Claude names the clusters, skipped below ~10 failures); MCP prompts `/compare-versions` and `/investigate-regression`; seeded 200-email benchmark with planted weaknesses; README + 15-minute quickstart tested on a fresh user; ruff; tag v1.0; demo video |
| **7. Stretch (optional)** | After v1.0 only | report export (Markdown/HTML), multi-model matrix, CI hook, in-chat UI |

---

## 11. Command cheat sheet (PowerShell, from `D:\eval-workbench`)

```powershell
uv sync                                  # install exactly what uv.lock says
uv run pytest                            # run all tests
uv run src/workbench/server.py           # start the MCP server by hand (silent = OK, Ctrl+C to stop)
git status                               # what changed
git log --oneline --graph --all          # history picture
git log -p | Select-String "sk-ant"      # leak check: must print nothing
gh pr list                               # open PRs, with their branches
gh pr view 5                             # one PR's details
```

`gh` (GitHub CLI, 2.106) is installed and logged in on Partner A's laptop. Partner B's `gh` is logged in as `huzaifaarif-8` (active account).

On Partner B's Mac (zsh), the same `uv` and `git` commands work. The leak check there is `git log -p | grep -E "sk-ant|ghp_"`.

## 12. Lessons learned so far

- When a file turns red in VS Code after switching branches, it doesn't exist on that branch. **Close the tab without saving**; saving recreates it as an untracked file.
- `pytest` with zero tests exits with code 5, which is why the smoke test exists.
- Branch protection on a free GitHub account only works on public repos. Set it up after the first push.
- The JSON config needs commas between top-level keys. Check for red squiggles before saving.
- `git stash` saves uncommitted work without committing it. It's easy to forget, so check `git stash list` now and then. (The "build, then teach" rules once sat forgotten in a stash.)
- The warning "LF will be replaced by CRLF" on commit is harmless on Windows. Git is only converting line endings.
- A file that exists only on one branch is missing when you switch to another branch. That's normal, not data loss.
- **Stacked PRs trap (2026-12-01):** PRs #5–#7 each targeted the previous step's branch instead of `main`. Their base branches were not deleted after merging, so GitHub merged them into those old branches. They showed "Merged" but never reached `main`, and PR #8 had to bring the code over. Before clicking Merge, always check that the PR says "wants to merge into `main`". (Personal branches with PRs straight to `main` avoid this.)
- **A perfect score isn't good news by itself (2026-12-08).** Run 1 scored 60/60, which means the test set can't show a regression. A useful test set has cases the model sometimes gets wrong.
- **Secrets pasted into chat are leaked.** A GitHub token was once pasted into a Claude chat; it had to be revoked. Log in with `gh auth login` instead.
- **`max_tokens` counts the model's thinking (2026-12-16).** Run 3 used `max_tokens 50`, chosen by Claude Desktop on its own. The confusing emails needed more tokens to think, so exactly those calls failed and looked like regressions. Keep the default 1024; `run_eval` now refuses values below 256.
- **Claude Desktop picks tool settings itself.** It started a run nobody asked for, and chose `max_tokens 50`. Read the tool call before clicking Allow.
- **Close ≠ approve.** "Close pull request" rejects a PR. Approving is **Files changed → Review changes → Approve → Submit review**, then **Merge pull request**. A closed PR can be reopened as long as its branches still exist.
- **App updates can move files (2026-12-17).** The Store version of Claude Desktop moved its config to `AppData\Local\Claude-Data\...`, but still writes logs to the old `Packages\...\LocalCache\Local\Claude\logs` folder, so "Open MCP Log File" says it can't find the file. Look in the old folder instead. "No log file" does **not** mean the server never ran.
- **Config changes need a full restart.** The server keeps the settings it was started with. Edits saved after it starts (check the "Server started" time in the log) do nothing until tray → Quit and reopen.
