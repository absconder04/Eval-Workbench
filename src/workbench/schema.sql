-- schema.sql: the 7 tables of the LLM Eval Workbench database.
-- Every table uses CREATE TABLE IF NOT EXISTS, so running this file again is harmless.
-- Rows are never edited: a changed prompt or test set becomes a NEW row (a new version).

-- A test set: one named, versioned collection of test cases (e.g. emails_v1.json).
CREATE TABLE IF NOT EXISTS testsets (
    id            INTEGER PRIMARY KEY,                    -- row number SQLite assigns (1, 2, 3...)
    name          TEXT    NOT NULL,                       -- human name, e.g. "support-emails"
    version       INTEGER NOT NULL,                       -- 1, 2, 3... per name
    content_hash  TEXT    NOT NULL UNIQUE,                -- 12-char fingerprint of the contents; same file = same hash
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))  -- when it was imported (UTC)
);

-- One test case (one email) inside a test set.
CREATE TABLE IF NOT EXISTS test_cases (
    id            INTEGER PRIMARY KEY,                    -- row number SQLite assigns
    testset_id    INTEGER NOT NULL REFERENCES testsets(id),  -- which test set this case belongs to
    case_key      TEXT    NOT NULL,                       -- our own id from the JSON file, e.g. "e001"
    input         TEXT    NOT NULL,                       -- the text given to the model (the email)
    expected      TEXT,                                   -- the correct answer, e.g. "billing" (may be empty for open tasks)
    category      TEXT,                                   -- group for per-category results, e.g. "typo"
    tags          TEXT,                                   -- optional extra labels, stored as a JSON list
    UNIQUE (testset_id, case_key)                         -- "e001" can appear only once per test set
);

-- A prompt template version. Never edited: a changed prompt gets a new row.
CREATE TABLE IF NOT EXISTS prompts (
    id            INTEGER PRIMARY KEY,                    -- row number SQLite assigns
    name          TEXT    NOT NULL,                       -- human name, e.g. "classifier"
    version       INTEGER NOT NULL,                       -- 1, 2, 3... per name
    template      TEXT    NOT NULL,                       -- the prompt text; contains {input} where the email goes
    content_hash  TEXT    NOT NULL UNIQUE,                -- 12-char fingerprint of the template
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))  -- when it was saved (UTC)
);

-- One evaluation run: "this prompt, on this test set, with these settings".
CREATE TABLE IF NOT EXISTS runs (
    id            INTEGER PRIMARY KEY,                    -- the run ID people talk about ("run 7")
    prompt_id     INTEGER NOT NULL REFERENCES prompts(id),   -- which prompt version was used
    testset_id    INTEGER NOT NULL REFERENCES testsets(id),  -- which test set was used
    model         TEXT    NOT NULL,                       -- model name, e.g. "claude-haiku-5-5"
    effort        TEXT    NOT NULL,                       -- effort setting, e.g. "low" (replaces temperature, D13)
    max_tokens    INTEGER NOT NULL,                       -- answer length limit sent to the model
    status        TEXT    NOT NULL DEFAULT 'pending',     -- pending / running / done / failed
    started_at    TEXT,                                   -- when the run started (UTC)
    finished_at   TEXT                                    -- when it ended (UTC); empty while running
);

-- The model's raw answer for one case in one run.
CREATE TABLE IF NOT EXISTS results (
    run_id        INTEGER NOT NULL REFERENCES runs(id),      -- which run
    case_id       INTEGER NOT NULL REFERENCES test_cases(id),-- which test case
    output        TEXT,                                   -- the model's answer text (empty if the call failed)
    latency_ms    INTEGER,                                -- how long the API call took, in milliseconds
    input_tokens  INTEGER,                                -- tokens sent (for cost)
    output_tokens INTEGER,                                -- tokens received (for cost)
    error         TEXT,                                   -- error message if the call failed, else empty
    PRIMARY KEY (run_id, case_id)                         -- one result per case per run
);

-- A score given to one result by one scoring method.
CREATE TABLE IF NOT EXISTS scores (
    run_id        INTEGER NOT NULL REFERENCES runs(id),      -- which run
    case_id       INTEGER NOT NULL REFERENCES test_cases(id),-- which test case
    method        TEXT    NOT NULL,                       -- how it was scored, e.g. "exact_match", "llm_judge"
    score         REAL    NOT NULL,                       -- 0.0 (wrong) to 1.0 (right)
    rationale     TEXT,                                   -- why this score (mainly from the LLM judge)
    judge_version TEXT,                                   -- which judge setup scored it (Phase 3); empty for exact_match
    PRIMARY KEY (run_id, case_id, method)                 -- one score per case, per run, per method
);

-- A label a human gave to an output, used to check how far to trust the judge (Phase 4).
CREATE TABLE IF NOT EXISTS human_labels (
    id            INTEGER PRIMARY KEY,                    -- row number SQLite assigns
    run_id        INTEGER NOT NULL REFERENCES runs(id),      -- which run the output came from
    case_id       INTEGER NOT NULL REFERENCES test_cases(id),-- which test case
    label         TEXT    NOT NULL,                       -- the human's verdict, e.g. "pass" / "fail"
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))  -- when the label was added (UTC)
);
