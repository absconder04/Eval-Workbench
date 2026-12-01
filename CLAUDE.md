# CLAUDE.md: LLM Eval Workbench (project context)

> Context file for Claude Code. It describes the project, what is done, what is left,
> and how the repo is set up. **Last updated: 2026-12-01.**
> Update the "Current state" sections whenever a PR is merged or a step is finished.

---

## 1. How to work with us (read first)

- We are **two beginner developers** (Partner A and Partner B) learning as we build. Explain things in plain language and avoid jargon. When a new concept comes up, say what it is and why we need it.
- **Build, then teach.** When we ask, you may write the code, run the tests, commit and push. After every change, explain it in plain language: what each file does, what each important line does, why it is needed, and how it connects to the rest of the project. We learn by reading your explanations.
- Work **one roadmap step at a time**, in the roadmap's order. Don't jump ahead to later steps or phases unless we ask.
- **Never merge a pull request or push to `main`.** Work on a branch and push it. Open the PR with `gh pr create` only when we ask, and pick the right base branch (see "Stacked PRs" in section 5). The other partner approves it on GitHub.
- Until PR #3 is merged, `CLAUDE.md` exists only on the `add-claude-md` branch. Read it with `git show origin/add-claude-md:CLAUDE.md`, and update it only on that branch, never on feature branches.
- Never commit `.env` or the untracked `src/workbench/server.py` leftover (see section 5).
- After finishing a step, update the "Progress" section of this file.
- We use **Windows 10, PowerShell and VS Code**. Give PowerShell commands, one command per code block.
- Never ask us to paste an API key into chat. Errors only.

---

## 2. What the project is

**LLM Eval Workbench** is a tool for testing whether a change to a prompt or model makes an LLM better or worse, with real numbers instead of gut feeling.

- It is an **MCP server written in Python**. **Claude Desktop is the user interface.** The user chats ("compare prompt v2 against v1") and Claude calls our tools.
- Data lives in **SQLite** (`data/workbench.db`, a single local file).
- Our code calls the **Anthropic API** to run the model under test, and later an LLM judge.
- **The example task:** classify a customer-support email into one label: `billing`, `bug` or `feature_request`.
- **The core promise is reproducibility:** "run 7" always means the same prompt, the same test set and the same settings. Prompts and test sets are **never edited**; a change creates a new version, identified by a content hash.

```
You  <-->  Claude Desktop  <-- MCP (stdio) -->  our Python server  -->  SQLite (data/workbench.db)
                                                        |
                                                        +-->  Anthropic API (model under test, judge)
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
| Package manager | **uv**, at `C:\Users\DELL\.local\bin\uv.exe` |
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

**Models:**
- Model under test: `claude-haiku-5-5` (about $0.10 per million input tokens and $0.50 per million output tokens).
- Judge, from Phase 3: `claude-sonnet-5-5`.

---

## 5. GitHub repository

- **URL:** https://github.com/absconder04/Eval-Workbench
- **Local clone (Partner A):** `D:\eval-workbench`
- **Default branch:** `main`. It is **protected**: changes need a pull request and an approval from the other partner, and "Do not allow bypassing" is on. Never push directly to `main`.
- **Workflow:** `git checkout main` → `git pull` → `git checkout -b phaseN-topic` → commit → `git push -u origin phaseN-topic` → open a PR on GitHub → partner approves → merge → `git checkout main` → `git pull`.
- **Branch naming:** `phase0-...`, `phase1-...` and so on, one branch per task.

### Current state (2026-12-01)

Nothing has been merged yet. `main` is still the skeleton commit, and all 7 PRs are open and waiting for Partner B's approval.

```
* 8efdf87  Add save_prompt_version ...            (phase1-prompts)    -> PR #7, base phase1-import
* 364ba48  Add import_testset ...                 (phase1-import)     -> PR #6, base phase1-hashing
* e5abe48  Add content_id hashing helper ...      (phase1-hashing)    -> PR #5, base phase1-schema
* ce94d09  Add database schema and init_db        (phase1-schema)     -> PR #4, base main
| * (4 commits) CLAUDE.md                         (add-claude-md)     -> PR #3, base main
|/
| * 93f60d8  Add test set v1 and decisions log    (phase0-emails)     -> PR #2, base main
|/
| * bc4642f  Add hello MCP server with add tool   (phase0-mcp-server) -> PR #1, base main
|/
* 57769dc  Project skeleton: uv project, libraries, smoke test   <- main
* b2004d6  Initial commit
```

| PR | Branch → base | Contains | Status |
|---|---|---|---|
| #1 | `phase0-mcp-server` → `main` | `src/workbench/server.py` (hello MCP server with an `add` tool) | Open. **Merge soon:** the Phase 1 MCP tools wait for it |
| #2 | `phase0-emails` → `main` | `data/emails_v1.json`, `docs/decisions.md` | Open (B should spot-check 20 random emails) |
| #3 | `add-claude-md` → `main` | `CLAUDE.md` (this file) | Open |
| #4 | `phase1-schema` → `main` | `schema.sql`, `db.py`, `tests/test_db.py` | Open |
| #5 | `phase1-hashing` → `phase1-schema` | `hashing.py`, `tests/test_hashing.py` | Open, stacked on #4 |
| #6 | `phase1-import` → `phase1-hashing` | `testsets.py`, `tests/test_testsets.py` | Open, stacked on #5 |
| #7 | `phase1-prompts` → `phase1-import` | `prompts.py`, `tests/test_prompts.py` | Open, stacked on #6 |

No two PRs touch the same file, so the PRs don't conflict with each other. GitHub has **no CI**, so the reviewer must run `uv run pytest` on their own laptop before approving. On `phase1-prompts`, the expected result is 18 passed.

### Stacked PRs (how the Phase 1 chain works)

Each Phase 1 step builds on the previous one, so each branch is created from the previous step's branch, and its PR targets that branch instead of `main`. That way each PR shows only its own new files.
- **Merge order:** #4 → #5 → #6 → #7.
- After merging each one, click **"Delete branch"** on GitHub. GitHub then automatically switches the next PR's base to `main`. If the branch is not deleted, change the next PR's base by hand (PR page → Edit next to the title).
- A new Phase 1 step branches from the latest step branch (currently `phase1-prompts`) until the chain is merged. After that, branch from `main` again.

**Known local quirk:** Partner A's working copy has an **untracked** `src/workbench/server.py`, identical to the file in PR #1. VS Code re-saved it after a branch switch. **Before pulling the merged PR #1, delete it with `Remove-Item src\workbench\server.py`**, or `git pull` will refuse with "untracked working tree files would be overwritten". Never `git add` it from another branch.

---

## 6. File structure

### What exists now (on `main` plus the open PRs)

```
D:\eval-workbench\
├── .env.example          committed: template, ANTHROPIC_API_KEY= (empty)
├── .env                  NOT created yet (API key postponed, see D10); gitignored
├── .gitignore            GitHub's Python template + *.db
├── .python-version       3.11
├── pyproject.toml        project metadata and dependencies (managed by uv)
├── uv.lock               exact library versions (committed)
├── README.md             stub: "# Eval-Workbench / LLM Evaluation Workbench"
├── CLAUDE.md             this file [PR #3]
├── .venv\               virtual environment (gitignored, created by uv sync)
├── src\workbench\
│   ├── __init__.py       package marker (created by uv)
│   ├── server.py         hello MCP server: MCPServer("eval-workbench") + add(a, b) tool [PR #1]
│   ├── schema.sql        the 7 tables, CREATE TABLE IF NOT EXISTS, commented line by line [PR #4]
│   ├── db.py             connect(db_path=None), init_db(conn) [PR #4]
│   ├── hashing.py        content_id(obj): JSON with sorted keys -> SHA-256 -> first 12 chars [PR #5]
│   ├── testsets.py       validate_cases(cases), import_testset(conn, path, name) [PR #6]
│   └── prompts.py        save_prompt_version(conn, name, template) [PR #7]
├── tests\
│   ├── test_smoke.py     test_package_imports(): `import workbench` must work
│   ├── test_db.py        all 7 tables are created; init_db can run twice (2 tests) [PR #4]
│   ├── test_hashing.py   same input/same ID, 1 letter changes it, key order doesn't, 12 chars (4 tests) [PR #5]
│   ├── test_testsets.py  import, no duplicates, new version, missing field, repeated id (5 tests) [PR #6]
│   └── test_prompts.py   v1, no duplicates, v2, per-name versions, needs {input}, empty name (6 tests) [PR #7]
├── data\
│   └── emails_v1.json    60 labelled test emails [PR #2]
├── docs\
│   └── decisions.md      decision log D1–D22 [PR #2]
└── scripts\              empty (hello_api.py comes with the API key step)
```

### What will be added (plan from the roadmap)

```
src\workbench\
├── models.py       Phase 1: call_model(...): the ONLY place that calls the API
├── scorers.py      Phase 1/3: exact_match, later rubric and llm_judge
├── stats.py        Phase 5: McNemar, bootstrap CI, sample size
└── server.py       grows into the real server: thin MCP tool wrappers around
                    import_testset, save_prompt_version, run_eval, list_runs...
scripts\hello_api.py   Phase 0 step 4 (postponed)
docs\vision.md         Phase 0 step 1 (postponed)
data\workbench.db      created automatically, gitignored
```

---

## 7. Local setup details (Partner A's laptop)

- **Claude Desktop is the Microsoft Store version.** Its config file is at
  `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json`.
  - Open it from the app menu: ☰ → **Developer → Open App Config File**.
  - It also holds the app's own settings. **Add** the `mcpServers` key at the top level; never replace the file.
  - After editing, use ☰ → **Developer → Reload MCP Configuration**, or fully quit the app (tray icon → Quit) and reopen it.
  - Server logs: ☰ → **Developer → Open MCP Log File**.
- The `mcpServers` entry currently in use:
  ```json
  "mcpServers": {
    "eval-workbench": {
      "command": "C:\\Users\\DELL\\.local\\bin\\uv.exe",
      "args": ["--directory", "D:\\eval-workbench", "run", "src/workbench/server.py"]
    }
  }
  ```
  Use absolute paths only, with `\\` in JSON. Partner B uses their own paths.
- **Verified:** Claude Desktop called the `add` tool and got 42 for 17 + 25. Testing MCP tools uses the Claude **Pro subscription** and costs no API credits.
- **Never call `print()` in the MCP server.** stdout is the MCP channel. Use `logging`, which writes to stderr.
- The MCP Inspector (`uv run mcp dev src/workbench/server.py`) needs Node.js. It is optional and hasn't been used yet.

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

---

## 9. Decisions

The full log is in `docs/decisions.md` (D1–D22). Add new ones at the bottom as D23, D24, and so on, and never edit old entries.

Key ones:
- `main` is protected and all work goes through PRs.
- We use uv.
- The key lives only in `.env`, and each partner has their own key and a spend limit.
- **The API key is postponed until Phase 1 step 5.**
- Haiku is the model under test and Sonnet will be the judge.
- `effort` replaces `temperature`.
- `MCPServer` replaces FastMCP.
- No `print()` in the server.
- The Claude Desktop config uses absolute paths.
- See section 8 for the test-data rules.

**Design choices made while building Phase 1 steps 2–4 (not yet in `decisions.md`).** If both partners agree, add them to `docs/decisions.md` as D23 onwards once PR #2 is merged:
- **Test set identity = content.** The hash is `content_id(cases)` over the whole list, so changing the order of the cases also makes a new version. The `name` is not part of the hash: the same file imported under another name returns the existing test set with its original name.
- **Prompt identity = template text.** The hash is `content_id(template)`, and the name is not part of it. Version numbers count up per name (v1, v2...).
- **Validate before saving.** `import_testset` and `save_prompt_version` check everything first and raise `ValueError` naming the problem. Nothing is written to the database for bad input.
- **One transaction per import.** The test set row and all its cases are saved together, or none are (`with conn:`).
- **Optional `tags`** on a case are stored as a JSON string. `expected` is required for now (classification task).
- **Filling a template (step 6):** use `template.replace("{input}", text)`, **not** `template.format(...)`, because `.format` crashes on any other `{ }` in the prompt, such as a JSON example.
- **Thin MCP tools.** The logic lives in plain functions that take `conn` (easy to test with `:memory:`). The tools in `server.py` only open the database and call those functions.

---

## 10. Progress

### Phase 0: Setup & Learning (mostly done)

| Step | Status |
|---|---|
| 1. Read and agree; write `docs/vision.md` together; roles; budget | ⏸️ **Postponed.** `decisions.md` is done, `vision.md` is not |
| 2. Install tools (Git, uv, VS Code, Claude Desktop) | ✅ |
| 3. Repo, skeleton, branch protection, smoke test | ✅ on `main` |
| 4. API key, spend limit, `scripts/hello_api.py` | ⏸️ **Postponed to Phase 1 step 5** (D10) |
| 5–6. Hello MCP server working in Claude Desktop | ✅ for Partner A (PR #1 open); ⏳ Partner B still has to configure their Desktop |
| 7. Sample data `emails_v1.json` | ✅ written (PR #2 open); ⏳ Partner B's review of 20 emails |
| Project board with Phase 1 tasks | ❌ not done |
| Partner B: clone, `uv sync`, `uv run pytest` | ⏳ unconfirmed |

**Roadmap "done when" items still open:**
- Partner B calls the hello tool.
- Both partners run the API hello script.
- A spend limit is set.
- The test set is reviewed by the second partner.

### Phase 1: Foundation (IN PROGRESS)

**Goal:** store test sets and prompts with permanent IDs, run a prompt over every case, and score it with exact match.

**Where we are:** Partner A's functions for steps 1–4 are built and tested (`uv run pytest` gives 18 passed on `phase1-prompts`), and they wait in PRs #4–#7. **Next:** step 5 (Partner B, starts with the API key). Separately, once PR #1 is merged, wrap `import_testset` and `save_prompt_version` as MCP tools in `server.py`.

| # | Step | Owner | Status |
|---|---|---|---|
| 1 | `schema.sql` (7 tables) + `db.py` (`connect`, `init_db`) + `tests/test_db.py` (2 tests) on branch `phase1-schema` | A | ✅ done (PR #4 open, waiting for approval) |
| 2 | `hashing.py`: `content_id(obj)` = JSON with sorted keys → SHA-256 → first 12 chars, plus `tests/test_hashing.py` (4 tests), on branch `phase1-hashing` (based on `phase1-schema`) | A | ✅ done (PR #5 open, targets `phase1-schema`; merge it after PR #4) |
| 3 | `src/workbench/testsets.py`: `import_testset(conn, path, name)` validates the cases (non-empty id/input/expected/category, no repeated ids; `ValueError` otherwise), reuses an existing test set with the same content hash, and otherwise inserts version N+1 for that name plus all its cases in one transaction. 5 tests in `tests/test_testsets.py`. Branch `phase1-import` (based on `phase1-hashing`). The MCP tool wrapper in `server.py` comes after PR #1 is merged. | A | ✅ function done (PR #6, targets `phase1-hashing`; merge after PR #5); ⏳ MCP tool |
| 4 | `src/workbench/prompts.py`: `save_prompt_version(conn, name, template)` rejects an empty name or template, or a template without `{input}` (`ValueError`). Its hash is `content_id(template)`. The same template returns the existing prompt; a changed one gets version N+1 for that name. 6 tests in `tests/test_prompts.py`. Branch `phase1-prompts` (based on `phase1-import`). | A | ✅ function done (PR #7, targets `phase1-import`; merge after PR #6); ⏳ MCP tool |
| 5 | `models.py`: `call_model(prompt, model, effort, max_tokens)` → text, latency_ms, tokens, error. **Set up the API key, spend limit and `hello_api.py` here first.** | B | todo |
| 6 | Tool `run_eval` (simple loop, one case at a time) | B | todo |
| 7 | Exact-match scorer (lowercase, trim, strip trailing full stop) → `scores` with method `exact_match` | B | todo |
| 8 | Tool `list_runs`: run ID, prompt version, test set, model, accuracy, date | A | todo |
| 9 | `FakeModel` + tests (hashing, import, scoring, full run) so tests cost nothing | B | todo |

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
- Calling the API anywhere other than `models.py`.
- Making real API calls in tests.

### Phases 2–7 (todo)

| Phase | Goal | Main pieces |
|---|---|---|
| **2. Compare runs and connect to Claude** | Is v2 better than v1, overall, per category and case by case? | `compare_runs(run_a, run_b)` (refuses if the test sets differ; per-category table; 4 lists: both pass, both fail, regressions, improvements); `get_case_detail(run_id, case_id)`; good tool descriptions; full server in Desktop with `WORKBENCH_DB` set in the config; end-to-end chat test; optional MCP resources `testset://{id}` and `run-report://{id}` |
| **3. Smarter scoring and background runs** | Score open-ended answers; make big runs fast, safe and cheap | scorer interface `score(case, output) → (0–1, rationale)` + `score_outputs(run_id, method)`; rubric scorer (valid_json, max_words, must_contain, regex); LLM judge (output wrapped in tags and treated as data, strict JSON, Sonnet); `judge_version` = hash(model + prompt); 5 planted prompt-injection tests; async `run_eval` returning a run ID immediately + `get_run_status`; semaphore (start at 5) + exponential backoff (max 5 tries); resumable runs; cache in `models.py`; `estimate_cost` + confirmation threshold; price config file; `create_testset(task, n)`; second task: "polite reply" |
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
git show origin/add-claude-md:CLAUDE.md  # read this file from any branch (until PR #3 is merged)
```

`gh` (GitHub CLI, 2.106) is installed and logged in on Partner A's laptop.

## 12. Lessons learned so far

- When a file turns red in VS Code after switching branches, it doesn't exist on that branch. **Close the tab without saving**; saving recreates it as an untracked file.
- `pytest` with zero tests exits with code 5, which is why the smoke test exists.
- Branch protection on a free GitHub account only works on public repos. Set it up after the first push.
- The JSON config needs commas between top-level keys. Check for red squiggles before saving.
- `git stash` saves uncommitted work without committing it. It's easy to forget, so check `git stash list` now and then. (The "build, then teach" rules sat in a stash until they were committed to PR #3.)
- The warning "LF will be replaced by CRLF" on commit is harmless on Windows. Git is only converting line endings.
- A file that exists only on one branch (such as `CLAUDE.md` before PR #3 is merged) is missing when you switch to another branch. That's normal, not data loss.
