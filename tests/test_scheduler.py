"""Pure scheduling functions and SchedulerService rescheduling."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from calsync.config import AppSettings, BackupSchedule, SyncSettings
from calsync.scheduler import (
    SchedulerService,
    next_backup_time,
    next_sync_time,
    parse_iso_dt,
)

from conftest import add_account_and_calendar

TZ = timezone(timedelta(hours=8))
MONDAY = datetime(2026, 12, 28, 10, 0, 0, tzinfo=TZ)  # verified: 2026-12-28 is a Monday


def test_parse_iso_dt_handles_naive_aware_and_garbage():
    assert parse_iso_dt(None, TZ) is None
    assert parse_iso_dt("not-a-date", TZ) is None
    assert parse_iso_dt(123, TZ) is None
    naive = parse_iso_dt("2026-12-28T10:00:00", TZ)
    assert naive == MONDAY
    utc = parse_iso_dt("2026-12-28T02:00:00+00:00", TZ)
    assert utc == MONDAY and utc.tzinfo == TZ


def test_next_sync_time():
    assert next_sync_time(MONDAY, None, 15, startup_delay_seconds=5) == MONDAY + timedelta(seconds=5)
    last = MONDAY - timedelta(minutes=5)
    assert next_sync_time(MONDAY, last, 15) == last + timedelta(minutes=15)
    # A missed schedule lies in the past so the loop runs immediately.
    stale = MONDAY - timedelta(hours=3)
    assert next_sync_time(MONDAY, stale, 15) == stale + timedelta(minutes=15) < MONDAY


def test_next_backup_disabled_returns_none():
    assert next_backup_time(MONDAY, None, BackupSchedule(enabled=False)) is None


def test_next_backup_interval():
    schedule = BackupSchedule(enabled=True, frequency="interval", interval_minutes=30)
    assert next_backup_time(MONDAY, None, schedule) == MONDAY + timedelta(minutes=30)
    last = MONDAY - timedelta(minutes=10)
    assert next_backup_time(MONDAY, last, schedule) == last + timedelta(minutes=30)
    stale = MONDAY - timedelta(hours=2)
    assert next_backup_time(MONDAY, stale, schedule) < MONDAY


def test_next_backup_daily():
    schedule = BackupSchedule(enabled=True, frequency="daily", time="02:00")
    # Never run: today's 02:00 already passed -> tomorrow 02:00.
    assert next_backup_time(MONDAY, None, schedule) == datetime(2026, 12, 29, 2, 0, tzinfo=TZ)
    # Never run, later today -> today.
    morning = datetime(2026, 12, 28, 0, 30, tzinfo=TZ)
    assert next_backup_time(morning, None, schedule) == datetime(2026, 12, 28, 2, 0, tzinfo=TZ)
    # Last run yesterday 03:00 -> today 02:00 (in the past: missed, catch up).
    last = datetime(2026, 12, 27, 3, 0, tzinfo=TZ)
    assert next_backup_time(MONDAY, last, schedule) == datetime(2026, 12, 28, 2, 0, tzinfo=TZ)
    # Last run today 01:00 -> today 02:00.
    last = datetime(2026, 12, 28, 1, 0, tzinfo=TZ)
    assert next_backup_time(MONDAY, last, schedule) == datetime(2026, 12, 28, 2, 0, tzinfo=TZ)
    # Last run exactly at 02:00 -> next day (strictly after).
    last = datetime(2026, 12, 28, 2, 0, tzinfo=TZ)
    assert next_backup_time(MONDAY, last, schedule) == datetime(2026, 12, 29, 2, 0, tzinfo=TZ)
    # Last run 5 days ago -> the very next day after that run (missed slot).
    last = datetime(2026, 12, 23, 2, 30, tzinfo=TZ)
    assert next_backup_time(MONDAY, last, schedule) == datetime(2026, 12, 24, 2, 0, tzinfo=TZ)
    # A last run in a different timezone is converted to local time.
    last_utc = datetime(2026, 12, 28, 0, 0, tzinfo=timezone.utc)  # 08:00 local, after 02:00
    assert next_backup_time(MONDAY, last_utc, schedule) == datetime(2026, 12, 29, 2, 0, tzinfo=TZ)


def test_next_backup_weekly():
    schedule = BackupSchedule(enabled=True, frequency="weekly", weekday=2, time="03:30")  # Wednesday
    # Never run on Monday -> this Wednesday.
    assert next_backup_time(MONDAY, None, schedule) == datetime(2026, 12, 30, 3, 30, tzinfo=TZ)
    # Never run on Wednesday 01:00 -> same day.
    wed_early = datetime(2026, 12, 30, 1, 0, tzinfo=TZ)
    assert next_backup_time(wed_early, None, schedule) == datetime(2026, 12, 30, 3, 30, tzinfo=TZ)
    # Never run on Wednesday 04:00 -> next week.
    wed_late = datetime(2026, 12, 30, 4, 0, tzinfo=TZ)
    assert next_backup_time(wed_late, None, schedule) == datetime(2027, 1, 6, 3, 30, tzinfo=TZ)
    # Last run on Wednesday 03:00 -> same day 03:30.
    last = datetime(2026, 12, 30, 3, 0, tzinfo=TZ)
    assert next_backup_time(last, last, schedule) == datetime(2026, 12, 30, 3, 30, tzinfo=TZ)
    # Last run on Wednesday 03:30 -> next week.
    last = datetime(2026, 12, 30, 3, 30, tzinfo=TZ)
    assert next_backup_time(last, last, schedule) == datetime(2027, 1, 6, 3, 30, tzinfo=TZ)
    # Last run on Monday -> that week's Wednesday.
    last = datetime(2026, 12, 28, 9, 0, tzinfo=TZ)
    assert next_backup_time(MONDAY, last, schedule) == datetime(2026, 12, 30, 3, 30, tzinfo=TZ)
    # Weekday 0 (Monday) at 02:00, last run Monday 01:00 -> same day.
    schedule = BackupSchedule(enabled=True, frequency="weekly", weekday=0, time="02:00")
    last = datetime(2026, 12, 28, 1, 0, tzinfo=TZ)
    assert next_backup_time(MONDAY, last, schedule) == datetime(2026, 12, 28, 2, 0, tzinfo=TZ)


def test_scheduler_reschedule_without_calendars(service):
    nxt_sync, nxt_backup = service.scheduler.next_times()
    assert nxt_sync is None and nxt_backup is None
    assert service.scheduler.running is False


def test_scheduler_reschedule_tracks_settings(service):
    account, cal = add_account_and_calendar(service)
    nxt_sync, nxt_backup = service.scheduler.next_times()
    assert nxt_sync is not None
    # Default schedule is daily at 02:00, so a backup time is computed as well.
    assert nxt_backup is not None

    service.update_settings(AppSettings(
        sync=SyncSettings(auto_sync=False, interval_minutes=5),
        backup_schedule=BackupSchedule(enabled=False),
    ))
    nxt_sync, nxt_backup = service.scheduler.next_times()
    assert nxt_sync is None and nxt_backup is None

    service.update_settings(AppSettings(
        sync=SyncSettings(auto_sync=True, interval_minutes=5),
        backup_schedule=BackupSchedule(enabled=True, frequency="interval", interval_minutes=10),
    ))
    nxt_sync, nxt_backup = service.scheduler.next_times()
    assert nxt_sync is not None and nxt_backup is not None
    assert nxt_backup > datetime.now().astimezone()


def test_scheduler_start_stop_thread(service):
    scheduler: SchedulerService = service.scheduler
    assert scheduler.running is False
    scheduler.start()
    try:
        assert scheduler.running is True
        scheduler.start()  # idempotent
        assert scheduler.running is True
    finally:
        scheduler.stop()
    assert scheduler.running is False
    scheduler.stop()  # idempotent
