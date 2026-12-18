import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS business (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    timezone TEXT,
    assistant_state TEXT NOT NULL DEFAULT 'off'
        CHECK (assistant_state IN ('off', 'enabled', 'paused')),
    monthly_reply_cap INTEGER,
    fallback_language TEXT,
    has_ready_knowledge INTEGER NOT NULL DEFAULT 0,
    owner_test_passed INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS membership (
    business_id TEXT NOT NULL REFERENCES business(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('owner', 'sales', 'member')),
    PRIMARY KEY (business_id, user_id)
);

CREATE TABLE IF NOT EXISTS stated_hours_window (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id TEXT NOT NULL REFERENCES business(id) ON DELETE CASCADE,
    weekday INTEGER NOT NULL,
    start_local TEXT NOT NULL,
    end_local TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS extra_escalation_rule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id TEXT NOT NULL REFERENCES business(id) ON DELETE CASCADE,
    topic TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_membership_user ON membership(user_id);
"""


def connect(db_path: Path | str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()