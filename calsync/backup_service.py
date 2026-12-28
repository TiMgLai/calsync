"""JSON backup export with checksums and retention pruning.

JSON was chosen over CSV because calendar records contain nested/repeated
values (attendees, attachment names) and explicit nulls. See README.md for the
full trade-off analysis.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from . import APP_NAME, __version__
from .config import ConfigStore, RetentionPolicy, now_iso
from .db import Database
from .errors import OperationBusy, OperationError
from .indexer import index_calendar
from .logstore import LogStore

BACKUP_PREFIX = "calsync-backup-"
BACKUP_RE = re.compile(r"^calsync-backup-\d{8}-\d{6}(?:-\d{2})?\.json$")
_TRIGGER_LABELS = {"manual": "手动", "auto": "自动", "startup": "启动补跑"}

_BACKUP_EVENT_FIELDS = (
    "uid", "recurrence_id", "summary", "start", "end", "is_recurring",
    "recurrence_rule", "organizer", "attendees", "meeting_room", "location",
    "checkin_required", "checkin_time", "description", "attachments",
)


def _backup_event(ev: dict[str, Any]) -> dict[str, Any]:
    return {key: ev.get(key) for key in _BACKUP_EVENT_FIELDS}


class BackupEngine:
    def __init__(
        self,
        store: ConfigStore,
        db: Database,
        logs: LogStore,
        lock: threading.Lock,
    ):
        self.store = store
        self.db = db
        self.logs = logs
        self.lock = lock

    # ---------------------------------------------------------------- helpers
    def _unique_filename(self, backup_dir: Path) -> str:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        candidate = f"{BACKUP_PREFIX}{stamp}.json"
        counter = 0
        while (backup_dir / candidate).exists() or self._filename_in_db(candidate):
            counter += 1
            candidate = f"{BACKUP_PREFIX}{stamp}-{counter:02d}.json"
            if counter > 99:
                raise RuntimeError("同一秒内生成的备份过多")
        return candidate

    def _filename_in_db(self, filename: str) -> bool:
        return any(b["filename"] == filename for b in self.db.list_backups())

    def prune(self, backup_dir: Path, policy: RetentionPolicy, protect: str | None = None) -> list[str]:
        """Delete backups outside the retention window. Returns filenames removed.

        A backup is kept when it is among the newest ``keep_last`` backups AND
        (if ``max_age_days > 0``) not older than that many days. The backup
        just created (``protect``) is always kept.
        """
        backup_dir = Path(backup_dir)
        now = datetime.now().astimezone()
        removed: list[str] = []
        rows = self.db.reconcile_backups(backup_dir)
        for index, row in enumerate(rows):
            filename = row["filename"]
            if not BACKUP_RE.match(filename):
                continue
            if protect and filename == protect:
                continue
            created = None
            try:
                created = datetime.fromisoformat(row["created_at"])
                if created.tzinfo is None:
                    created = created.astimezone()
            except (TypeError, ValueError):
                created = None
            too_old = False
            if policy.max_age_days > 0 and created is not None:
                too_old = (now - created) > timedelta(days=policy.max_age_days)
            keep = index < policy.keep_last and not too_old
            if keep:
                continue
            path = backup_dir / filename
            try:
                if path.exists():
                    os.remove(path)
            except OSError as exc:
                self.logs.warning("backup", f"无法删除过期备份 {filename}", str(exc))
                continue
            self.db.delete_backup(row["id"])
            removed.append(filename)
        if removed:
            self.logs.info(
                "backup",
                f"保留策略清理了 {len(removed)} 个旧备份",
                "、".join(removed),
            )
        return removed

    # -------------------------------------------------------------------- run
    def run(self, trigger: str = "manual", on_progress: Callable[[str | None], None] | None = None) -> dict:
        if not self.lock.acquire(blocking=False):
            raise OperationBusy("已有同步或备份任务正在运行，请稍后再试")
        try:
            return self._run_locked(trigger, on_progress)
        finally:
            if on_progress:
                on_progress(None)
            self.lock.release()

    def _run_locked(self, trigger: str, on_progress) -> dict:
        cfg = self.store.get()
        pairs = [
            (cal, cfg.account(cal.account_id))
            for cal in cfg.calendars
            if cal.enabled
        ]
        pairs = [(cal, acc) for cal, acc in pairs if acc is not None and acc.enabled]
        if not pairs:
            raise OperationError("没有已启用的日历，无法生成备份")

        backup_dir = self.store.backup_dir
        backup_dir.mkdir(parents=True, exist_ok=True)
        label = _TRIGGER_LABELS.get(trigger, trigger)
        started_at = now_iso()
        t0 = time.perf_counter()
        self.logs.info("backup", f"开始{label}备份")

        try:
            # Always rebuild the index from the current local .ics files so a
            # backup reflects the files on disk even if they changed outside
            # CalSync's own sync runs.
            calendars_payload: list[dict[str, Any]] = []
            total_events = total_recurring = total_attachments = 0
            for cal, acc in pairs:
                if on_progress:
                    on_progress(f"正在整理：{cal.name}")
                idx = index_calendar(self.store, self.db, self.logs, cal.id)
                self.db.update_calendar_state(
                    cal.id, event_count=idx["events"], parse_errors=idx["parse_errors"]
                )
                events = [_backup_event(e) for e in self.db.calendar_events(cal.id)]
                total_events += len(events)
                total_recurring += sum(1 for e in events if e["is_recurring"])
                total_attachments += sum(len(e["attachments"] or []) for e in events)
                calendars_payload.append({
                    "id": cal.id,
                    "name": cal.name,
                    "color": cal.color,
                    "account": {"id": acc.id, "name": acc.name},
                    "event_count": len(events),
                    "events": events,
                })

            generated_at = now_iso()
            document = {
                "schema_version": 1,
                "format": "calsync-calendar-backup",
                "generator": f"{APP_NAME} {__version__}",
                "generated_at": generated_at,
                "trigger": trigger,
                "summary": {
                    "calendars": len(calendars_payload),
                    "events": total_events,
                    "recurring_events": total_recurring,
                    "attachments": total_attachments,
                },
                "calendars": calendars_payload,
            }
            payload = (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            digest = hashlib.sha256(payload).hexdigest()

            if on_progress:
                on_progress("正在写入备份文件")
            filename = self._unique_filename(backup_dir)
            target = backup_dir / filename
            fd, tmp = tempfile.mkstemp(prefix=".calsync-backup-", suffix=".tmp", dir=backup_dir)
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(payload)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp, target)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise

            record = {
                "filename": filename,
                "created_at": generated_at,
                "trigger": trigger,
                "size_bytes": len(payload),
                "sha256": digest,
                "event_count": total_events,
                "calendar_count": len(calendars_payload),
                "attachment_count": total_attachments,
                "recurring_count": total_recurring,
            }
            backup_id = self.db.add_backup(record)

            if on_progress:
                on_progress("正在应用保留策略")
            removed: list[str] = []
            try:
                removed = self.prune(backup_dir, cfg.retention, protect=filename)
            except Exception as exc:  # noqa: BLE001 - cleanup failure must not lose the backup
                self.logs.warning("backup", "保留策略执行失败，新备份已保留", str(exc))

            duration_ms = int((time.perf_counter() - t0) * 1000)
            finished_at = now_iso()
            self.db.set_meta_many({
                "last_backup_at": finished_at,
                "last_backup_status": "success",
                "last_backup_error": None,
                "last_backup_file": filename,
                "last_backup_id": backup_id,
                "last_backup_trigger": trigger,
                "last_backup_duration_ms": duration_ms,
            })
            self.logs.info(
                "backup",
                f"{label}备份成功：{filename}",
                f"日历 {len(calendars_payload)} 个，日程 {total_events} 条，"
                f"重复日程 {total_recurring} 条，附件名称 {total_attachments} 个，"
                f"大小 {len(payload)} 字节，SHA-256 {digest}",
            )
            message = f"备份完成：{filename}（{total_events} 条日程）"
            return {
                "status": "success",
                "backup_id": backup_id,
                "filename": filename,
                "generated_at": generated_at,
                "trigger": trigger,
                "size_bytes": len(payload),
                "sha256": digest,
                "calendar_count": len(calendars_payload),
                "event_count": total_events,
                "recurring_count": total_recurring,
                "attachment_count": total_attachments,
                "removed": removed,
                "duration_ms": duration_ms,
                "message": message,
            }
        except Exception as exc:  # noqa: BLE001
            finished_at = now_iso()
            duration_ms = int((time.perf_counter() - t0) * 1000)
            message = f"备份失败：{exc}"
            self.db.set_meta_many({
                "last_backup_at": finished_at,
                "last_backup_status": "error",
                "last_backup_error": str(exc),
                "last_backup_trigger": trigger,
                "last_backup_duration_ms": duration_ms,
            })
            self.logs.error("backup", f"{label}备份失败", str(exc))
            return {
                "status": "error", "trigger": trigger, "error": str(exc),
                "message": message, "duration_ms": duration_ms,
            }
