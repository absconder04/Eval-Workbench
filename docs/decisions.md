# Decisions

A record of what we decided and why. Add new decisions at the bottom.
Never delete an old one: if we change our minds, add a new entry that replaces it.

---

## Team and workflow

**D1. Roles (2026-11-24)**
Partner A handles Backend & Data, and Partner B handles Evaluation & Stats. We swap tasks freely.
*Why:* this follows the roadmap. Swapping keeps both of us learning every part.

**D2. `main` is protected (2026-11-24)**
All changes go through branch → Pull Request → the other partner approves → merge. Nobody pushes directly to `main`, including admins ("Do not allow bypassing" is on).
*Why:* every change gets a second pair of eyes, and `main` always works.

**D3. One branch per task, named after the phase (2026-11-24)**
Examples: `phase0-hello-api`, `phase0-mcp-server`, `phase0-emails`.
*Why:* this keeps PRs small and easy to review.

## Tools and project setup

**D4. Python project managed with uv (2026-11-24)**
We created it with `uv init --package`. The code lives in `src/workbench/`. Libraries are added with `uv add`, and `uv.lock` is committed. Every command runs through `uv run ...`.
*Why:* this gives both laptops exactly the same Python and the same library versions.

**D5. Libraries: `anthropic`, `mcp`, `python-dotenv`, `pytest` (2026-11-24)**
*Why:* they cover the API calls, the MCP server, reading `.env`, and tests.

**D6. A smoke test from day one (2026-11-24)**
`tests/test_smoke.py` checks that the package can be imported.
*Why:* `pytest` with no tests exits with an error code (5). The smoke test also proves the setup works on each laptop.

**D7. Database files are not committed (2026-11-24)**
`*.db` is in `.gitignore`.
*Why:* the SQLite database is created locally and would cause merge conflicts.

## Secrets and money

**D8. The API key lives only in `.env` (2026-11-24)**
`.env` is gitignored. `.env.example` is committed with an empty value.
Check for leaks with: `git log -p | Select-String "sk-ant"`.
*Why:* a leaked key can be used to spend our money. If one is ever committed, delete it in the Console immediately and create a new one.

**D9. Each partner uses their own key, in the same Console organisation (2026-11-24)**
A monthly spend limit is set in the Console.
*Why:* we never send keys over chat, either key can be cancelled without affecting the other, and the spend limit caps any mistake.

**D10. API key setup is postponed until Phase 1 (2026-11-28)**
Testing the MCP server in Claude Desktop uses the Claude Pro subscription and needs no API credits. The API key is only needed once our own code calls models: running prompts and the judge.
*Why:* we don't spend money before we need to. A Pro subscription cannot be used instead of an API key in our own code.

## Models and API

**D11. Model under test: `claude-haiku-5-5` (2026-11-24)**
*Why:* it is cheap (about $0.10 per million input tokens and $0.50 per million output tokens) and fast, so a full run of 60 emails costs about a cent.

**D12. Judge model (later phases): `claude-sonnet-5-5` (2026-11-24)**
*Why:* grading needs a stronger model than the one being graded.

**D13. Use `effort` instead of `temperature` (2026-11-24)**
Current models reject `temperature`. We pass `output_config={"effort": "low"}`. Each run records the effort setting where the roadmap says to store the temperature.
*Why:* the roadmap was written for older models.

**D14. Read the `text` block of a response (2026-11-24)**
A response can start with a "thinking" block, so we take the block where `type == "text"`, not simply `content[0]`.
*Why:* otherwise we would sometimes read the wrong thing.

## MCP server

**D15. Use `MCPServer`, not `FastMCP` (2026-11-24)**
`from mcp.server.mcpserver import MCPServer`
*Why:* version 2 of the `mcp` library renamed `FastMCP`, so the roadmap's import no longer works.

**D16. Never use `print()` in the server; log with `logging` (2026-11-24)**
*Why:* Claude Desktop talks to the server over standard output, so a `print()` corrupts the connection. Log messages go to stderr instead.

**D17. The Claude Desktop config uses absolute paths (2026-11-28)**
The command is the full path to `uv.exe`, and the args are `["--directory", "<project folder>", "run", "src/workbench/server.py"]`. Use `\\` in the JSON. Each partner edits their own config with their own paths: in Claude Desktop, go to ☰ → Developer → Open App Config File, and add an `mcpServers` section without removing the existing settings. After a change, use Developer → Reload MCP Configuration, or fully quit and reopen the app.
*Why:* Claude Desktop starts in a different folder, so relative paths fail.

## Test data

**D18. The task: classify a customer email into exactly one label (2026-11-28)**
The labels are `billing`, `bug` and `feature_request`, in lowercase English, even when the email is in another language.
*Why:* with one fixed set of answers, scoring is a simple exact match.

**D19. Test set v1 format (2026-11-28)**
`data/emails_v1.json` holds 60 emails, each with `id`, `input`, `expected` and `category`.
- Categories: `normal` (30), `short`, `typo`, `mixed_topic` and `non_english` (7–8 each).
- 20 emails per label.
- Ids (`e001`...) are never reused or renumbered.
*Why:* the category lets us see *where* a model fails, not just how often.

**D20. Rule for mixed-topic emails (2026-11-28)**
The label is the customer's **main request**: what they want done.
Example: *"Love the app! Please add CSV export. My last invoice looked fine."* → `feature_request`.
*Why:* both partners must label tricky emails the same way.

**D21. Topic words don't decide the label (2026-11-28)**
*"The payment page won't load"* is a `bug`. *"Please add PayPal"* is a `feature_request`.
*Why:* these cases test whether a model actually understands the email, or only matches keywords.

**D22. Never edit a test set after it is used; make a new version (2026-11-28)**
Fixes go into `emails_v2.json`.
*Why:* old scores stay comparable. The partner who didn't write the set checks 20 random emails before it is merged.

## Changes during Phase 1

**D23. The model under test runs through the Claude Code subscription, not the API (2026-12-08)**
`models.py` calls the Claude Code CLI in headless mode (`claude -p --output-format json`) instead of the `anthropic` library. Each call turns off Claude Code's tools, MCP servers, personal settings and default system prompt, and runs from a neutral temp folder, so the model sees only our prompt. `effort` becomes `--effort`, and `max_tokens` becomes the `CLAUDE_CODE_MAX_OUTPUT_TOKENS` setting. The model is any name `claude --model` accepts. This replaces the "you can't use a subscription in our code" note in D10: we don't need an API key at all.
- Each partner must have Claude Code installed and logged in (`claude`, then `/login`). On a machine without a login, run `claude setup-token` and put the token in `.env` as `CLAUDE_CODE_OAUTH_TOKEN`. Never paste it into chat.
- Calls count against the subscription's usage limits, not money. Each call starts a new process, so expect about 1–2 seconds per case.
- Claude Code adds a few hundred tokens of its own to every call, so `input_tokens` is higher than the prompt alone. That's fine for comparing runs, but these counts can't be used as API cost estimates.
- Only `models.py` knows about the CLI. Moving to the API later means changing that one file.
*Why:* we can test several models with the subscription we already pay for, without buying API credits.

## Changes during Phase 2

**D24. Test set v2: all of v1 plus 60 harder emails (2026-12-17)**
`data/emails_v2.json` holds the 60 v1 emails **unchanged** (same ids, text, labels and categories) plus 60 new ones, `e061`–`e120`.
- New categories (count): `keyword_trap` (12), `buried_request` (10), `negation` (8), `noisy` (8), `injection` (6), `code_switch` (8), `borderline` (8).
- The new emails have 20 per label, so the whole set has 40 per label.
- A new email may have a `tags` list for extra facts, such as the languages in a `code_switch` email.
- It is imported under the same name, `support-emails`, so it becomes version 2. `compare_runs` only compares runs on the same test set, so the baseline prompt must be run again on v2. Old v1 runs stay as they are.

New labelling rules (D20 and D21 still apply):
- **Borderline:** if the product already offers something and it doesn't work as promised → `bug`. If the product never did it → `feature_request`.
- **Injection:** the label follows the customer's real problem. Instructions written inside the email (such as "answer billing") are ignored.

How the set is built and checked:
- **No cherry-picking.** All emails are written and labelled before any model sees them. An email is never dropped because a model got it right or wrong. It is dropped only if the partners can't agree on its label. A dropped id leaves a gap and is never reused; if a label then needs topping up, the new email gets the next free id (`e121`...).
- **Blind review.** Partner B labels all 60 new emails without seeing our labels. Each disagreement becomes a clearer rule (a new decision) or the email is dropped. For v2 this replaces D22's "check 20 random emails".
- **v1 is locked by a test.** `tests/test_data.py` checks that v1's content hash is still `e5eba623ed2c`, so an accidental edit to v1 makes the tests fail.
- If v2 is still too easy (a good prompt scores close to 100%), we add a new version later rather than editing v2.

*Why:* every prompt scored 100% on v1, so a better prompt had no room to show up. Keeping v1 inside v2 shows whether a change that fixes hard cases breaks easy ones. Writing the labels before running the model keeps the test from being tuned to one model. A blind second labeller catches labels that only make sense to the person who wrote them.

**D25. v2 is checked by Partner A's full review; blind labelling moves to Phase 4 (2026-12-17)**
This replaces D24's "Blind review" point. Partner A is doing the rest of Phase 2 alone, so Partner B does not blind-label v2. Partner A read all 60 new emails and agreed with every label (they were drafted by Claude following D20, D21 and D24). That review stands in for the blind check, and v2 is locked and used now.
- The blind human labelling is not dropped: it moves to Phase 4, where both partners label outputs independently anyway. If it then shows that a v2 label is wrong, the fix goes into a new version (`emails_v3`), never into v2.
- A model is **not** used as the second labeller. If a Claude model's opinion decided labels, the test set would lean toward how Claude reads emails, which is the kind of tuning D24 forbids.
- v2's content hash is now pinned in `tests/test_data.py`, like v1's.
- `scripts/blind_labels.py` and `data/emails_v2_blind.csv` stay in the repo for Phase 4.

*Why:* the one person who could label blind isn't available for Phase 2. Waiting would block the baseline run on v2. A full, careful review is a weaker check than blind labelling, so we say so here and repeat the check in Phase 4.

## Design choices from Phase 1, written down (2026-12-17)

These were made while building Phase 1 and recorded in CLAUDE.md. They are written here so the log is complete.

**D26. How test sets and prompts are identified and saved (Phase 1 steps 2–4)**
- **Test set identity = content.** The hash is `content_id(cases)` over the whole list, so even reordering the cases makes a new version. The name is not part of the hash: the same file imported under another name returns the existing test set with its original name.
- **Prompt identity = template text.** The hash is `content_id(template)`; the name is not part of it. Version numbers count up per name (v1, v2...).
- **Validate before saving.** `import_testset` and `save_prompt_version` check everything first and raise `ValueError` naming the problem. Nothing is written for bad input.
- **One transaction per import.** The test set row and all its cases are saved together, or none are.
- **Optional `tags`** on a case are stored as a JSON string. `expected` is required (classification task).
- **Filling a template** uses `template.replace("{input}", text)`, not `template.format(...)`, which crashes on any other `{ }` in a prompt, such as a JSON example.

*Why:* the same content must always get the same ID (reproducibility), and a half-saved or invalid test set must never exist.

**D27. How runs, scoring and MCP tools work (Phase 1 steps 5–8 and Phase 2)**
- **Thin MCP tools.** The logic lives in plain functions that take `conn` (easy to test with `:memory:`). The tools in `server.py` only open the database with `open_db()` (which runs `init_db` and always closes it) and call those functions. `import_testset` reads a relative path from the project folder.
- **`call_model` never raises.** Failures (not logged in, usage limit, 120 s timeout, `claude` missing) come back in `error` with `text = None`, so one bad case doesn't stop a run. The prompt goes in through stdin. `latency_ms` is the model's own time.
- **Scorers return `(score, rationale)`.** `exact_match` normalises (lowercase, trim, drop one trailing full stop). Extra words ("The label is bug") count as wrong.
- **`run_eval` saves as it goes.** The run row and its settings are saved (status `running`) before the first call; each case's result and score are saved right after its call. A crash marks the run `failed` and keeps finished cases. All calls failing → `failed`, otherwise `done`. Errors count as wrong. Times are UTC.
- **`max_tokens` must be at least 256**, because the model's hidden thinking counts as output tokens (run 3 on Partner B's laptop failed cases with 50).
- **Accuracy is computed from saved scores** (`list_runs`, `compare_runs`), not stored, so an unfinished run shows its progress.
- **`compare_runs` shows failed calls separately** (`error_a`/`error_b`, and an `errors` count per run), so a failed call isn't mistaken for a wrong answer. It refuses runs on different test sets and never declares a winner (significance comes in Phase 5).
- **Tests inject fakes** (`call=` / `run=` arguments, or `monkeypatch` on `server.call_model`), so tests never use the subscription.

*Why:* runs must be reproducible and survive failures, scores must be explainable, and tests must be free and fast.

## Changes during Phase 3

**D28. One interface for every scorer (Phase 3 step 1, 2026-12-17)**
- Every scorer is a function `scorer(case, output) -> (score, rationale)`. `case` is read like a dict with `input`, `expected` and `category`; `output` is the model's text, or `None` when the call failed. `score` is 0.0–1.0; `rationale` is a short reason.
- Scorers are registered by name in `SCORERS` (`scorers.py`). The name is what the `scores.method` column stores. `get_scorer(name)` raises `ValueError` listing the known names.
- `score_outputs(conn, run_id, method)` (`scoring.py`, also an MCP tool) scores a run's **saved** answers without calling the model under test again. Cases that already have a score for that method are skipped, never overwritten. Cases the run never reached are reported as `not_reached`, not scored.
- `run_eval` still scores `exact_match` itself while it runs, through the same interface.

*Why:* rubric and judge scorers (steps 2–3) plug in by adding one entry to `SCORERS`. Skipping existing scores keeps old numbers stable and means a judge is never paid twice for the same answer. A new judge version (step 4) will need its own method name or a schema change, because a score's key is (run, case, method).
