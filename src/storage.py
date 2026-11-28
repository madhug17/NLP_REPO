import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path("artifacts/clauselens.db")


def db_path() -> Path:
    return Path(os.environ.get("CLAUSELENS_DB", str(DEFAULT_DB_PATH)))


def _connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                source_name TEXT NOT NULL,
                clause_id TEXT NOT NULL,
                page INTEGER,
                category TEXT NOT NULL,
                confidence REAL NOT NULL,
                risk_score INTEGER NOT NULL,
                decision TEXT NOT NULL,
                note TEXT NOT NULL,
                quote TEXT NOT NULL,
                model TEXT NOT NULL,
                integrity_sha256 TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                event TEXT NOT NULL,
                detail TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                source_name TEXT NOT NULL,
                engine TEXT NOT NULL,
                context_json TEXT NOT NULL,
                payload TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT OR IGNORE INTO settings(key, value) VALUES ('local_only', '1')"
        )
        connection.execute(
            "INSERT OR IGNORE INTO settings(key, value) VALUES ('retention_days', '90')"
        )


def get_setting(key: str, default: str = "") -> str:
    init_db()
    with _connect() as connection:
        row = connection.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    init_db()
    with _connect() as connection:
        connection.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def log_event(event: str, detail: str) -> None:
    init_db()
    with _connect() as connection:
        connection.execute(
            "INSERT INTO audit_logs(created_at, event, detail) VALUES (?, ?, ?)",
            (now(), event, detail[:2000]),
        )


def list_logs(limit: int = 100) -> list[dict[str, Any]]:
    init_db()
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def add_review(audit, result, decision: str, note: str = "") -> None:
    init_db()
    with _connect() as connection:
        connection.execute(
            """
            INSERT INTO reviews(
                created_at, source_name, clause_id, page, category, confidence,
                risk_score, decision, note, quote, model, integrity_sha256
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now(),
                audit.source_name,
                result.clause.id,
                result.clause.page,
                result.category,
                result.confidence,
                result.risk_score,
                decision,
                note[:2000],
                result.clause.text[:4000],
                result.model,
                audit.to_dict().get("integrity_sha256", ""),
            ),
        )
    result.review_decision = decision
    result.review_note = note
    log_event("review_saved", f"{audit.source_name} {result.clause.id} {decision}")


def list_reviews(limit: int = 200) -> list[dict[str, Any]]:
    init_db()
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM reviews ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def export_feedback_jsonl() -> bytes:
    rows = list_reviews(limit=100000)
    lines = [json.dumps(row, ensure_ascii=False) for row in rows]
    return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")


def save_project(audit) -> int:
    init_db()
    payload = json.dumps(audit.to_dict(), ensure_ascii=False)
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO projects(created_at, source_name, engine, context_json, payload)
            VALUES (?, ?, ?, ?, ?)
            """,
            (now(), audit.source_name, audit.engine, json.dumps(audit.context), payload),
        )
        project_id = int(cursor.lastrowid)
    log_event("project_saved", f"{audit.source_name} #{project_id}")
    return project_id


def list_projects(limit: int = 100) -> list[dict[str, Any]]:
    init_db()
    with _connect() as connection:
        rows = connection.execute(
            "SELECT id, created_at, source_name, engine, context_json FROM projects "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def load_project(project_id: int) -> dict[str, Any] | None:
    init_db()
    with _connect() as connection:
        row = connection.execute(
            "SELECT payload FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
    return json.loads(row["payload"]) if row else None


def purge_expired(days: int | None = None) -> int:
    init_db()
    if days is None:
        days = int(get_setting("retention_days", "90"))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    removed = 0
    with _connect() as connection:
        for table in ("reviews", "audit_logs", "projects"):
            cursor = connection.execute(f"DELETE FROM {table} WHERE created_at < ?", (cutoff,))
            removed += cursor.rowcount
    log_event("retention_purge", f"Removed {removed} rows older than {days} days")
    return removed


def clear_all() -> None:
    init_db()
    with _connect() as connection:
        for table in ("reviews", "audit_logs", "projects"):
            connection.execute(f"DELETE FROM {table}")
        connection.execute(
            "INSERT INTO settings(key, value) VALUES ('cleared_at', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (now(),),
        )
