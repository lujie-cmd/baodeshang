"""SQLite 访问层：建表、导入岗位、会话/画像/追踪的读写。"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from . import config

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  company TEXT NOT NULL,
  company_nature TEXT,
  degree_text TEXT,
  degree_level INTEGER,
  major_text TEXT,
  major_list TEXT,
  grad_year INTEGER,
  position_type TEXT,
  city TEXT,
  province TEXT,
  location_text TEXT,
  deadline_at TEXT,
  deadline_text TEXT,
  published_at TEXT,
  source_badge TEXT,
  detail_url TEXT NOT NULL,
  first_seen_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  source_query TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_deadline ON jobs(deadline_at);
CREATE INDEX IF NOT EXISTS idx_jobs_nature ON jobs(company_nature);
CREATE INDEX IF NOT EXISTS idx_jobs_city ON jobs(city);
CREATE INDEX IF NOT EXISTS idx_jobs_type ON jobs(position_type);

CREATE TABLE IF NOT EXISTS profiles (
  user_id TEXT PRIMARY KEY,
  data TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS profile_diffs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL,
  patch TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  session_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  last_active_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  citations TEXT,
  jobs TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);

CREATE TABLE IF NOT EXISTS tracker (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL,
  job_id TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  updated_at TEXT NOT NULL,
  UNIQUE(user_id, job_id)
);

CREATE TABLE IF NOT EXISTS crawl_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  queries INTEGER DEFAULT 0,
  requests INTEGER DEFAULT 0,
  fetched INTEGER DEFAULT 0,
  unique_jobs INTEGER DEFAULT 0,
  failures INTEGER DEFAULT 0,
  note TEXT
);

CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT
);

CREATE TABLE IF NOT EXISTS uploads (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  filename TEXT,
  mime TEXT,
  size INTEGER,
  sha1 TEXT,
  parsed_at TEXT,
  status TEXT,
  error TEXT,
  extract TEXT
);
"""

JOB_COLUMNS = [
    "id", "title", "company", "company_nature", "degree_text", "degree_level",
    "major_text", "major_list", "grad_year", "position_type", "city", "province",
    "location_text", "deadline_at", "deadline_text", "published_at", "source_badge",
    "detail_url", "first_seen_at", "last_seen_at", "source_query",
]


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    config.ensure_dirs()
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def session() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with session() as conn:
        conn.executescript(SCHEMA)
        # 兼容旧库：messages 表补 jobs 列
        columns = [row[1] for row in conn.execute("PRAGMA table_info(messages)")]
        if "jobs" not in columns:
            conn.execute("ALTER TABLE messages ADD COLUMN jobs TEXT")
    import_jobs()


def import_jobs(force: bool = False) -> int:
    """把 data/jobs.jsonl 导入 jobs 表；文件内容变化时自动重建。"""
    path: Path = config.JOBS_JSONL
    if not path.exists():
        return 0

    import hashlib

    digest = hashlib.sha1(path.read_bytes()).hexdigest()

    with session() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key = 'jobs_hash'").fetchone()
        count = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        if row and row["value"] == digest and count and not force:
            return 0
        conn.execute("DELETE FROM jobs")
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            rows.append(
                tuple(
                    json.dumps(data[c], ensure_ascii=False)
                    if c == "major_list"
                    else data.get(c)
                    for c in JOB_COLUMNS
                )
            )
        placeholders = ",".join("?" for _ in JOB_COLUMNS)
        conn.executemany(
            f"INSERT OR REPLACE INTO jobs ({','.join(JOB_COLUMNS)}) VALUES ({placeholders})",
            rows,
        )
        conn.execute(
            "INSERT INTO meta (key, value) VALUES ('jobs_hash', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (digest,),
        )
        return len(rows)


def row_to_job(row: sqlite3.Row) -> dict:
    job = dict(row)
    try:
        job["major_list"] = json.loads(job.get("major_list") or "[]")
    except json.JSONDecodeError:
        job["major_list"] = []
    return job


def get_job(conn: sqlite3.Connection, job_id: str) -> dict | None:
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return row_to_job(row) if row else None


def jobs_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]


# ---------- profile / session ----------


def get_profile(conn: sqlite3.Connection, user_id: str) -> dict:
    row = conn.execute("SELECT data FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    return json.loads(row["data"]) if row else {}


def save_profile(conn: sqlite3.Connection, user_id: str, data: dict, patch: dict) -> None:
    payload = json.dumps(data, ensure_ascii=False)
    conn.execute(
        """
        INSERT INTO profiles (user_id, data, version, updated_at) VALUES (?, ?, 1, ?)
        ON CONFLICT(user_id) DO UPDATE SET
          data = excluded.data, version = profiles.version + 1, updated_at = excluded.updated_at
        """,
        (user_id, payload, now()),
    )
    conn.execute(
        "INSERT INTO profile_diffs (user_id, patch, created_at) VALUES (?, ?, ?)",
        (user_id, json.dumps(patch, ensure_ascii=False), now()),
    )


def ensure_session(conn: sqlite3.Connection, session_id: str, user_id: str) -> None:
    conn.execute(
        """
        INSERT INTO sessions (session_id, user_id, created_at, last_active_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(session_id) DO UPDATE SET last_active_at = excluded.last_active_at
        """,
        (session_id, user_id, now(), now()),
    )


def session_user(conn: sqlite3.Connection, session_id: str) -> str | None:
    row = conn.execute(
        "SELECT user_id FROM sessions WHERE session_id = ?", (session_id,)
    ).fetchone()
    return row["user_id"] if row else None


def add_message(
    conn: sqlite3.Connection,
    session_id: str,
    role: str,
    content: str,
    citations=None,
    jobs=None,
) -> None:
    conn.execute(
        "INSERT INTO messages (session_id, role, content, citations, jobs, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            session_id,
            role,
            content,
            json.dumps(citations or [], ensure_ascii=False),
            json.dumps(jobs or [], ensure_ascii=False),
            now(),
        ),
    )


def history(conn: sqlite3.Connection, session_id: str, limit: int = 20) -> list[dict]:
    rows = conn.execute(
        "SELECT role, content, citations, jobs, created_at FROM messages "
        "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
        (session_id, limit),
    ).fetchall()
    out = []
    for row in reversed(rows):
        item = dict(row)
        for key in ("citations", "jobs"):
            try:
                item[key] = json.loads(item.get(key) or "[]")
            except json.JSONDecodeError:
                item[key] = []
        out.append(item)
    return out
