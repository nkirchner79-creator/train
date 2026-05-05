"""SQLite open + migrate + connection helpers."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .config import paths

SCHEMA_V1 = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY);

CREATE TABLE IF NOT EXISTS lesson (
    slug TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    track TEXT NOT NULL,
    tier INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS session (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at TEXT,
    lesson_slug TEXT REFERENCES lesson(slug),
    score REAL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS attempt (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER REFERENCES session(id) ON DELETE CASCADE,
    check_id TEXT NOT NULL,
    given TEXT,
    grade INTEGER NOT NULL,
    elapsed_ms INTEGER,
    ts TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS card (
    id TEXT PRIMARY KEY,
    deck TEXT NOT NULL,
    front TEXT NOT NULL,
    back TEXT NOT NULL,
    tags TEXT,
    ease REAL NOT NULL DEFAULT 2.5,
    interval INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    due_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS drill (
    id TEXT PRIMARY KEY,
    source_lesson TEXT NOT NULL REFERENCES lesson(slug),
    source_check_id TEXT NOT NULL,
    description TEXT,
    ease REAL NOT NULL DEFAULT 2.5,
    interval INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    due_at TEXT NOT NULL DEFAULT (datetime('now')),
    fixture_index INTEGER NOT NULL DEFAULT 0,
    fixtures_json TEXT
);

CREATE TABLE IF NOT EXISTS source_doc (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    title TEXT,
    published_at TEXT,
    repo_path TEXT,
    canonical_url TEXT,
    tags_json TEXT,
    body TEXT,
    source_commit TEXT
);

CREATE TABLE IF NOT EXISTS conversation (
    id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    lesson_slug TEXT,
    summary TEXT
);
"""


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    p = db_path if db_path is not None else paths().db_path
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def migrate(conn: sqlite3.Connection) -> int:
    """Run idempotent migrations. Returns current version."""
    # Apply v1 (idempotent — uses IF NOT EXISTS)
    conn.executescript(SCHEMA_V1)
    # additive columns for older DBs created before fixtures landed
    for col, ddl in (
        ("fixture_index", "ALTER TABLE drill ADD COLUMN fixture_index INTEGER NOT NULL DEFAULT 0"),
        ("fixtures_json", "ALTER TABLE drill ADD COLUMN fixtures_json TEXT"),
    ):
        try:
            conn.execute(ddl)
        except sqlite3.OperationalError:
            pass  # column already exists; sqlite has no IF NOT EXISTS for ADD COLUMN
    # Try FTS5 (skip if unsupported)
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS source_doc_fts USING fts5("
            "title, body, tags, content='source_doc', content_rowid='id')"
        )
    except sqlite3.OperationalError:
        # FTS5 unavailable; nettrain sources search will fall back to LIKE
        pass
    cur = conn.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1")
    row = cur.fetchone()
    if row is None:
        conn.execute("INSERT INTO schema_version (version) VALUES (1)")
        conn.commit()
        return 1
    return int(row[0])


@contextmanager
def tx(conn: sqlite3.Connection):
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
