import sqlite3
import os
from pathlib import Path

_DB_PATH: Path | None = None


def get_db_path() -> Path:
    if _DB_PATH:
        return _DB_PATH
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Snapitty"
    else:
        base = Path.home() / ".local" / "share" / "Snapitty"
    base.mkdir(parents=True, exist_ok=True)
    return base / "data" / "snapitty.db"


def set_db_path(path: Path) -> None:
    global _DB_PATH
    _DB_PATH = path


def get_connection() -> sqlite3.Connection:
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    conn = get_connection()
    with conn:
        conn.executescript(_SCHEMA)
    conn.close()


_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY
);
INSERT OR IGNORE INTO schema_version VALUES (1);

-- One batch run = one Jira ticket + shared metadata
CREATE TABLE IF NOT EXISTS batch_run (
    id              TEXT PRIMARY KEY,          -- UUID
    jira_id         TEXT NOT NULL,
    jira_name       TEXT NOT NULL DEFAULT '',
    release_sprint  TEXT NOT NULL DEFAULT '',
    build_number    TEXT NOT NULL DEFAULT '',
    app_module      TEXT NOT NULL DEFAULT '',
    environment     TEXT NOT NULL DEFAULT '',
    facility        TEXT NOT NULL DEFAULT '',
    tester_name     TEXT NOT NULL DEFAULT '',
    export_mode     TEXT NOT NULL DEFAULT 'split',  -- split | combined | hybrid
    naming_format   TEXT NOT NULL DEFAULT '{jira_id}_{case_id}_{short_title}',
    output_root     TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'active', -- active | paused | completed | abandoned
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

-- Each queued test case inside a batch
CREATE TABLE IF NOT EXISTS batch_case (
    id                   TEXT PRIMARY KEY,   -- UUID
    batch_run_id         TEXT NOT NULL REFERENCES batch_run(id) ON DELETE CASCADE,
    execution_order      INTEGER NOT NULL DEFAULT 0,
    test_case_id         TEXT NOT NULL DEFAULT '',
    test_case_name       TEXT NOT NULL DEFAULT '',
    case_group           TEXT NOT NULL DEFAULT '',
    priority             TEXT NOT NULL DEFAULT '',
    preconditions        TEXT NOT NULL DEFAULT '',
    expected_result      TEXT NOT NULL DEFAULT '',
    tags                 TEXT NOT NULL DEFAULT '',  -- semicolon-separated
    assignee             TEXT NOT NULL DEFAULT '',
    export_mode_override TEXT NOT NULL DEFAULT '', -- '' means use batch default
    status               TEXT NOT NULL DEFAULT 'pending',   -- pending | in_progress | done | skipped | blocked
    outcome              TEXT NOT NULL DEFAULT '',          -- pass | fail | blocked | skipped
    notes                TEXT NOT NULL DEFAULT '',
    started_at           TEXT,
    finished_at          TEXT,
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL
);

-- Each screenshot + title = one evidence step
CREATE TABLE IF NOT EXISTS evidence_item (
    id                   TEXT PRIMARY KEY,   -- UUID
    batch_case_id        TEXT NOT NULL REFERENCES batch_case(id) ON DELETE CASCADE,
    step_number          INTEGER NOT NULL DEFAULT 1,
    title                TEXT NOT NULL DEFAULT '',
    note                 TEXT NOT NULL DEFAULT '',
    image_path           TEXT NOT NULL DEFAULT '',  -- relative to run folder
    thumbnail_path       TEXT NOT NULL DEFAULT '',
    active_window_title  TEXT NOT NULL DEFAULT '',
    screen_width         INTEGER NOT NULL DEFAULT 0,
    screen_height        INTEGER NOT NULL DEFAULT 0,
    captured_at          TEXT NOT NULL,
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL
);

-- Additional screenshots under one evidence step
CREATE TABLE IF NOT EXISTS evidence_attachment (
    id              TEXT PRIMARY KEY,   -- UUID
    evidence_item_id TEXT NOT NULL REFERENCES evidence_item(id) ON DELETE CASCADE,
    image_path      TEXT NOT NULL DEFAULT '',
    thumbnail_path  TEXT NOT NULL DEFAULT '',
    display_order   INTEGER NOT NULL DEFAULT 1,
    screen_width    INTEGER NOT NULL DEFAULT 0,
    screen_height   INTEGER NOT NULL DEFAULT 0,
    captured_at     TEXT NOT NULL,
    created_at      TEXT NOT NULL
);

-- Track export jobs and their output locations
CREATE TABLE IF NOT EXISTS export_job (
    id           TEXT PRIMARY KEY,   -- UUID
    batch_run_id TEXT NOT NULL REFERENCES batch_run(id) ON DELETE CASCADE,
    export_mode  TEXT NOT NULL,      -- split | combined | hybrid
    output_path  TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL DEFAULT 'pending',  -- pending | running | done | failed
    error_msg    TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    completed_at TEXT
);

-- Key-value settings store
CREATE TABLE IF NOT EXISTS app_setting (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

-- Reusable metadata lookup values the user builds up over time
CREATE TABLE IF NOT EXISTS lookup_value (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    category   TEXT NOT NULL,   -- jira_id | environment | facility | module | tester
    value      TEXT NOT NULL,
    used_count INTEGER NOT NULL DEFAULT 0,
    UNIQUE(category, value)
);

-- Performance indexes
CREATE INDEX IF NOT EXISTS idx_batch_case_run ON batch_case(batch_run_id);
CREATE INDEX IF NOT EXISTS idx_evidence_case ON evidence_item(batch_case_id);
CREATE INDEX IF NOT EXISTS idx_attachment_evidence ON evidence_attachment(evidence_item_id);
CREATE INDEX IF NOT EXISTS idx_export_job_run ON export_job(batch_run_id);
"""
