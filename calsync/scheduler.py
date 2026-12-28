"""Background scheduler for periodic sync and backup runs.

The scheduler is a small, dependency-free thread with an injectable clock-free
API: all next-run calculations are pure functions that can be unit-tested.
"""

from __future__ import annotations

import threading
from datetime import date, datetime, time as dtime, timedelta
from typing import Any

from .config import BackupSchedule
from .errors import OperationBusy, OperationError


def local_now() -> datetime:
    return datetime.now().astimezone()


def parse_iso_dt(value: Any, tz) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def next_sync_time(
    now: datetime,
    last_sync: datetime | None,
    interval_minutes: int,
    startup_delay_seconds: int = 3,
) -> datetime:
    """First run happens shortly after startup; later runs every N minutes."""
    if last_sync is None:
        return now + timedelta(seconds=startup_delay_seconds)
    return last_sync + timedelta(minutes=interval_minutes)


def _at(day: date, hhmm: str, tz) -> datetime:
    hour, minute = (int(part) for part in hhmm.split(":"))
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=tz)


def next_backup_time(
    now: datetime,
    last_backup: datetime | None,
    schedule: BackupSchedule,
) -> datetime | None:
    """Next scheduled backup time.

    - interval: last run (or now, if never run) + N minutes.
    - daily: next HH:MM strictly after the last run; if never run, the next
      upcoming HH:MM.
    - weekly: next weekday+HH:MM strictly after the last run; if never run,
      the next upcoming occurrence.

    A returned time in the past means the schedule was missed (e.g. the
    service was stopped) and the scheduler should catch up immediately.
    """
    if not schedule.enabled:
        return None
    tz = now.tzinfo
    if schedule.frequency == "interval":
        base = last_backup.astimezone(tz) if last_backup else now
        return base + timedelta(minutes=schedule.interval_minutes)

    if schedule.frequency == "daily":
        if last_backup is None:
            candidate = _at(now.date(), schedule.time, tz)
            if candidate <= now:
                candidate += timedelta(days=1)
            return candidate
        last_local = last_backup.astimezone(tz)
        candidate = _at(last_local.date(), schedule.time, tz)
        if candidate <= last_local:
            candidate += timedelta(days=1)
        return candidate

    # weekly (weekday: 0 = Monday)
    if last_backup is None:
        candidate = _at(now.date(), schedule.time, tz)
        candidate += timedelta(days=(schedule.weekday - now.weekday()) % 7)
        if candidate <= now:
            candidate += timedelta(days=7)
        return candidate
    last_local = last_backup.astimezone(tz)
    candidate = _at(last_local.date(), schedule.time, tz)
    candidate += timedelta(days=(schedule.weekday - last_local.weekday()) % 7)
    if candidate <= last_local:
        candidate += timedelta(days=7)
    return candidate


class SchedulerService:
    def __init__(self, service: Any, startup_delay_seconds: int = 3):
        self.service = service
        self.startup_delay_seconds = startup_delay_seconds
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._next_sync: datetime | None = None
        self._next_backup: datetime | None = None
        self.reschedule()

    # ------------------------------------------------------------- scheduling
    def reschedule(self) -> None:
        now = local_now()
        tz = now.tzinfo
        cfg = self.service.store.get()
        has_calendars = self.service.has_enabled_calendars()
        last_sync = parse_iso_dt(self.service.db.get_meta("last_sync_at"), tz)
        last_backup = parse_iso_dt(self.service.db.get_meta("last_backup_at"), tz)

        nxt_sync = None
        if cfg.sync.auto_sync and has_calendars:
            nxt_sync = next_sync_time(
                now, last_sync, cfg.sync.interval_minutes, self.startup_delay_seconds
            )
        nxt_backup = None
        if has_calendars:
            nxt_backup = next_backup_time(now, last_backup, cfg.backup_schedule)
        with self._lock:
            self._next_sync = nxt_sync
            self._next_backup = nxt_backup
        self._wake.set()

    def next_times(self) -> tuple[datetime | None, datetime | None]:
        with self._lock:
            return self._next_sync, self._next_backup

    def _defer(self, attr: str, seconds: int) -> None:
        with self._lock:
            setattr(self, attr, local_now() + timedelta(seconds=seconds))

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self.reschedule()
        self._thread = threading.Thread(
            target=self._loop, name="calsync-scheduler", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=5)
        self._thread = None

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    # ------------------------------------------------------------------ loop
    def _loop(self) -> None:  # pragma: no cover - timing loop covered by integration tests
        while not self._stop.is_set():
            now = local_now()
            nxt_sync, nxt_backup = self.next_times()

            if nxt_sync is not None and now >= nxt_sync:
                try:
                    self.service.start_sync("auto")
                    self._defer("_next_sync", 5)
                except OperationBusy:
                    self._defer("_next_sync", 2)
                except OperationError:
                    self._defer("_next_sync", 60)
                except Exception as exc:  # noqa: BLE001
                    self._defer("_next_sync", 10)
                    self.service.logs.error("scheduler", "自动同步调度异常", str(exc))

            if nxt_backup is not None and now >= nxt_backup:
                try:
                    self.service.start_backup("auto")
                    self._defer("_next_backup", 5)
                except OperationBusy:
                    self._defer("_next_backup", 2)
                except OperationError:
                    self._defer("_next_backup", 60)
                except Exception as exc:  # noqa: BLE001
                    self._defer("_next_backup", 10)
                    self.service.logs.error("scheduler", "自动备份调度异常", str(exc))

            nxt_sync, nxt_backup = self.next_times()
            candidates = [t for t in (nxt_sync, nxt_backup) if t is not None]
            if candidates:
                wait = (min(candidates) - local_now()).total_seconds()
                wait = max(0.05, min(1.0, wait))
            else:
                wait = 1.0
            self._wake.wait(timeout=wait)
            self._wake.clear()
