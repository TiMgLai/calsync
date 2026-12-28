"""SQLite persistence for events, operation state, backups and logs."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

from .config import now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calendar_state (
    calendar_id TEXT PRIMARY KEY,
    last_attempt_at TEXT,
    last_sync_at TEXT,
    last_success_at TEXT,
    last_status TEXT NOT NULL DEFAULT 'never',
    last_error TEXT,
    duration_ms INTEGER,
    event_count INTEGER NOT NULL DEFAULT 0,
    parse_errors INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    calendar_id TEXT NOT NULL,
    uid TEXT,
    recurrence_id TEXT,
    summary TEXT,
    start_at TEXT,
    end_at TEXT,
    is_recurring INTEGER NOT NULL DEFAULT 0,
    recurrence_rule TEXT,
    organizer_json TEXT,
    attendees_json TEXT,
    meeting_room TEXT,
    location TEXT,
    checkin_required INTEGER,
    checkin_time TEXT,
    description TEXT,
    attachments_json TEXT,
    attachment_count INTEGER NOT NULL DEFAULT 0,
    source_file TEXT,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_calendar ON events(calendar_id);
CREATE INDEX IF NOT EXISTS idx_events_start ON events(start_at);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    level TEXT NOT NULL,
    source TEXT NOT NULL,
    message TEXT NOT NULL,
    detail TEXT
);
CREATE INDEX IF NOT EXISTS idx_logs_ts ON logs(ts);
CREATE TABLE IF NOT EXISTS backups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    trigger TEXT NOT NULL DEFAULT 'manual',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT,
    event_count INTEGER NOT NULL DEFAULT 0,
    calendar_count INTEGER NOT NULL DEFAULT 0,
    attachment_count INTEGER NOT NULL DEFAULT 0,
    recurring_count INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_backups_created ON backups(created_at);
"""

_EVENT_COLUMNS = (
    "event_id", "calendar_id", "uid", "recurrence_id", "summary", "start_at",
    "end_at", "is_recurring", "recurrence_rule", "organizer_json",
    "attendees_json", "meeting_room", "location", "checkin_required",
    "checkin_time", "description", "attachments_json", "attachment_count",
    "source_file", "updated_at",
)


def _loads(value: str | None, default: Any) -> Any:
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.path), timeout=20)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout = 20000")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            yield conn
        finally:
            conn.close()

    # ------------------------------------------------------------------ meta
    def get_meta(self, key: str, default: Any = None) -> Any:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except (TypeError, ValueError):
            return default

    def get_all_meta(self) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM meta").fetchall()
        out: dict[str, Any] = {}
        for row in rows:
            try:
                out[row["key"]] = json.loads(row["value"])
            except (TypeError, ValueError):
                out[row["key"]] = None
        return out

    def set_meta(self, key: str, value: Any) -> None:
        self.set_meta_many({key: value})

    def set_meta_many(self, values: dict[str, Any]) -> None:
        if not values:
            return
        with self._connect() as conn:
            with conn:
                conn.executemany(
                    "INSERT INTO meta(key, value) VALUES(?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    [(k, json.dumps(v, ensure_ascii=False)) for k, v in values.items()],
                )

    # -------------------------------------------------------- calendar state
    def update_calendar_state(self, calendar_id: str, **fields: Any) -> None:
        if not fields:
            return
        allowed = {
            "last_attempt_at", "last_sync_at", "last_success_at", "last_status",
            "last_error", "duration_ms", "event_count", "parse_errors",
        }
        clean = {k: v for k, v in fields.items() if k in allowed}
        if not clean:
            return
        with self._connect() as conn:
            with conn:
                conn.execute(
                    "INSERT OR IGNORE INTO calendar_state(calendar_id) VALUES(?)",
                    (calendar_id,),
                )
                assignments = ", ".join(f"{k} = ?" for k in clean)
                conn.execute(
                    f"UPDATE calendar_state SET {assignments} WHERE calendar_id = ?",
                    [*clean.values(), calendar_id],
                )

    def get_calendar_state(self, calendar_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM calendar_state WHERE calendar_id = ?", (calendar_id,)
            ).fetchone()
        if row is None:
            return {
                "calendar_id": calendar_id, "last_attempt_at": None,
                "last_sync_at": None, "last_success_at": None,
                "last_status": "never", "last_error": None, "duration_ms": None,
                "event_count": 0, "parse_errors": 0,
            }
        return dict(row)

    def list_calendar_states(self) -> dict[str, dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM calendar_state").fetchall()
        return {row["calendar_id"]: dict(row) for row in rows}

    def delete_calendar_state(self, calendar_id: str) -> None:
        with self._connect() as conn:
            with conn:
                conn.execute("DELETE FROM calendar_state WHERE calendar_id = ?", (calendar_id,))
                conn.execute("DELETE FROM events WHERE calendar_id = ?", (calendar_id,))

    # ---------------------------------------------------------------- events
    def replace_calendar_events(self, calendar_id: str, events: Iterable[dict[str, Any]]) -> int:
        """Atomically replace all indexed events of one calendar."""
        rows = []
        stamp = now_iso()
        for ev in events:
            rows.append((
                ev["event_id"], calendar_id, ev.get("uid") or "", ev.get("recurrence_id"),
                ev.get("summary"), ev.get("start"), ev.get("end"),
                1 if ev.get("is_recurring") else 0, ev.get("recurrence_rule"),
                json.dumps(ev.get("organizer"), ensure_ascii=False)
                if ev.get("organizer") is not None else None,
                json.dumps(ev.get("attendees") or [], ensure_ascii=False),
                ev.get("meeting_room"), ev.get("location"),
                None if ev.get("checkin_required") is None
                else (1 if ev.get("checkin_required") else 0),
                ev.get("checkin_time"), ev.get("description"),
                json.dumps(ev.get("attachments") or [], ensure_ascii=False),
                len(ev.get("attachments") or []), ev.get("source_file"), stamp,
            ))
        with self._connect() as conn:
            with conn:
                conn.execute("DELETE FROM events WHERE calendar_id = ?", (calendar_id,))
                conn.executemany(
                    f"INSERT INTO events({', '.join(_EVENT_COLUMNS)}) "
                    f"VALUES({', '.join('?' for _ in _EVENT_COLUMNS)})",
                    rows,
                )
        return len(rows)

    @staticmethod
    def _row_to_event(row: sqlite3.Row) -> dict[str, Any]:
        checkin = row["checkin_required"]
        return {
            "event_id": row["event_id"],
            "calendar_id": row["calendar_id"],
            "uid": row["uid"],
            "recurrence_id": row["recurrence_id"],
            "summary": row["summary"],
            "start": row["start_at"],
            "end": row["end_at"],
            "is_recurring": bool(row["is_recurring"]),
            "recurrence_rule": row["recurrence_rule"],
            "organizer": _loads(row["organizer_json"], None),
            "attendees": _loads(row["attendees_json"], []),
            "meeting_room": row["meeting_room"],
            "location": row["location"],
            "checkin_required": None if checkin is None else bool(checkin),
            "checkin_time": row["checkin_time"],
            "description": row["description"],
            "attachments": _loads(row["attachments_json"], []),
            "source_file": row["source_file"],
        }

    def calendar_events(self, calendar_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE calendar_id = ? "
                "ORDER BY (start_at IS NULL OR start_at = ''), start_at, uid, recurrence_id",
                (calendar_id,),
            ).fetchall()
        return [self._row_to_event(r) for r in rows]

    @staticmethod
    def _like_escape(term: str) -> str:
        return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    def _event_filters(
        self,
        calendar_ids: list[str] | None = None,
        search: str | None = None,
        recurring: bool | None = None,
    ) -> tuple[list[str], list[Any]]:
        """Shared WHERE fragments for event list and per-day aggregation."""
        where: list[str] = []
        params: list[Any] = []
        if calendar_ids is not None:
            where.append(f"calendar_id IN ({', '.join('?' for _ in calendar_ids)})")
            params.extend(calendar_ids)
        if search:
            pattern = f"%{self._like_escape(search.strip())}%"
            cols = (
                "summary", "description", "location", "meeting_room", "uid",
                "organizer_json", "attendees_json", "attachments_json",
            )
            where.append("(" + " OR ".join(f"{c} LIKE ? ESCAPE '\\'" for c in cols) + ")")
            params.extend([pattern] * len(cols))
        if recurring is not None:
            where.append("is_recurring = ?")
            params.append(1 if recurring else 0)
        return where, params

    def list_events(
        self,
        calendar_ids: list[str] | None = None,
        search: str | None = None,
        recurring: bool | None = None,
        limit: int = 100,
        offset: int = 0,
        date: str | None = None,
        order: str = "desc",
    ) -> tuple[list[dict[str, Any]], int]:
        if calendar_ids is not None and not calendar_ids:
            return [], 0
        where, params = self._event_filters(calendar_ids, search, recurring)
        if date:
            # date is YYYY-MM-DD; start_at starts with the same ISO date part.
            where.append("substr(start_at, 1, 10) = ?")
            params.append(date)
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        direction = "ASC" if order == "asc" else "DESC"
        with self._connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS n FROM events{clause}", params
            ).fetchone()["n"]
            rows = conn.execute(
                f"SELECT * FROM events{clause} "
                f"ORDER BY (start_at IS NULL OR start_at = ''), start_at {direction}, "
                "summary, uid, recurrence_id "
                "LIMIT ? OFFSET ?",
                [*params, max(1, min(limit, 500)), max(0, offset)],
            ).fetchall()
        return [self._row_to_event(r) for r in rows], int(total)

    def day_counts(
        self,
        calendar_ids: list[str] | None = None,
        search: str | None = None,
        recurring: bool | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[dict[str, Any]]:
        """Count events per start date (YYYY-MM-DD); undated events are skipped."""
        if calendar_ids is not None and not calendar_ids:
            return []
        where, params = self._event_filters(calendar_ids, search, recurring)
        where.append("start_at IS NOT NULL AND start_at <> ''")
        if date_from:
            where.append("substr(start_at, 1, 10) >= ?")
            params.append(date_from)
        if date_to:
            where.append("substr(start_at, 1, 10) <= ?")
            params.append(date_to)
        clause = " WHERE " + " AND ".join(where)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT substr(start_at, 1, 10) AS day, COUNT(*) AS n "
                f"FROM events{clause} GROUP BY day ORDER BY day",
                params,
            ).fetchall()
        return [{"date": r["day"], "count": int(r["n"])} for r in rows]

    def stats(self, calendar_ids: list[str] | None = None) -> dict[str, int]:
        where = ""
        params: list[Any] = []
        if calendar_ids is not None:
            if not calendar_ids:
                return {"events": 0, "recurring": 0, "attachments": 0}
            where = f" WHERE calendar_id IN ({', '.join('?' for _ in calendar_ids)})"
            params = list(calendar_ids)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS events, "
                "COALESCE(SUM(is_recurring), 0) AS recurring, "
                "COALESCE(SUM(attachment_count), 0) AS attachments "
                f"FROM events{where}",
                params,
            ).fetchone()
        return {
            "events": int(row["events"]),
            "recurring": int(row["recurring"]),
            "attachments": int(row["attachments"]),
        }

    # ------------------------------------------------------------------ logs
    def add_log(self, level: str, source: str, message: str, detail: str | None = None) -> int:
        with self._connect() as conn:
            with conn:
                cur = conn.execute(
                    "INSERT INTO logs(ts, level, source, message, detail) VALUES(?, ?, ?, ?, ?)",
                    (now_iso(), level.upper(), source, message, detail),
                )
                return int(cur.lastrowid)

    def prune_logs(self, keep: int = 5000) -> None:
        with self._connect() as conn:
            with conn:
                conn.execute(
                    "DELETE FROM logs WHERE id NOT IN "
                    "(SELECT id FROM logs ORDER BY id DESC LIMIT ?)",
                    (keep,),
                )

    def query_logs(
        self,
        level: str | None = None,
        source: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        where: list[str] = []
        params: list[Any] = []
        if level:
            levels = [x.strip().upper() for x in level.split(",") if x.strip()]
            if levels:
                where.append(f"level IN ({', '.join('?' for _ in levels)})")
                params.extend(levels)
        if source:
            where.append("source = ?")
            params.append(source)
        if search:
            pattern = f"%{self._like_escape(search.strip())}%"
            where.append("(message LIKE ? ESCAPE '\\' OR COALESCE(detail, '') LIKE ? ESCAPE '\\')")
            params.extend([pattern, pattern])
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        with self._connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS n FROM logs{clause}", params
            ).fetchone()["n"]
            rows = conn.execute(
                f"SELECT * FROM logs{clause} ORDER BY id DESC LIMIT ? OFFSET ?",
                [*params, max(1, min(limit, 1000)), max(0, offset)],
            ).fetchall()
        return [dict(r) for r in rows], int(total)

    def clear_logs(self) -> None:
        with self._connect() as conn:
            with conn:
                conn.execute("DELETE FROM logs")

    # --------------------------------------------------------------- backups
    def add_backup(self, record: dict[str, Any]) -> int:
        with self._connect() as conn:
            with conn:
                cur = conn.execute(
                    "INSERT INTO backups(filename, created_at, trigger, size_bytes, sha256, "
                    "event_count, calendar_count, attachment_count, recurring_count) "
                    "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        record["filename"], record["created_at"], record["trigger"],
                        record["size_bytes"], record["sha256"], record["event_count"],
                        record["calendar_count"], record["attachment_count"],
                        record["recurring_count"],
                    ),
                )
                return int(cur.lastrowid)

    def list_backups(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM backups ORDER BY created_at DESC, id DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_backup(self, backup_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM backups WHERE id = ?", (backup_id,)).fetchone()
        return dict(row) if row else None

    def delete_backup(self, backup_id: int) -> None:
        with self._connect() as conn:
            with conn:
                conn.execute("DELETE FROM backups WHERE id = ?", (backup_id,))

    def reconcile_backups(self, backup_dir: Path) -> list[dict[str, Any]]:
        """Drop DB rows whose files no longer exist; return remaining rows."""
        backup_dir = Path(backup_dir)
        rows = self.list_backups()
        kept: list[dict[str, Any]] = []
        for row in rows:
            path = backup_dir / row["filename"]
            if path.is_file():
                kept.append(row)
            else:
                self.delete_backup(row["id"])
        return kept
