"""JSON backup generation, retention policy and backup bookkeeping."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from calsync.backup_service import BACKUP_RE, BackupEngine
from calsync.config import (
    AccountInput,
    AppSettings,
    RetentionPolicy,
    StorageSettings,
)
from calsync.errors import OperationBusy, OperationError

from conftest import BARE_ICS, MINIMAL_ICS, RICH_ICS, add_account_and_calendar


def _write_ics(service, calendar_id: str, name: str, payload: bytes) -> Path:
    directory = service.store.calendar_dir(calendar_id)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(payload)
    return path


def test_backup_contains_all_fields_and_survives_roundtrip(service, data_dir: Path):
    _, cal = add_account_and_calendar(service)
    _write_ics(service, cal["id"], "rich.ics", RICH_ICS)
    _write_ics(service, cal["id"], "minimal.ics", MINIMAL_ICS)
    _write_ics(service, cal["id"], "bare.ics", BARE_ICS)
    _write_ics(service, cal["id"], "broken.ics", b"this is not iCalendar data")
    _write_ics(service, cal["id"], "ignored.txt", b"not an ics file")

    result = service.backup_now("manual")
    assert result["status"] == "success"
    assert result["calendar_count"] == 1
    assert result["event_count"] == 3
    assert result["recurring_count"] == 1
    assert result["attachment_count"] == 3
    assert BACKUP_RE.match(result["filename"])
    assert result["removed"] == []

    backup_path = service.store.backup_dir / result["filename"]
    payload = backup_path.read_bytes()
    assert len(payload) == result["size_bytes"]
    assert hashlib.sha256(payload).hexdigest() == result["sha256"]
    # UTF-8 with real Chinese characters (not \uXXXX escapes).
    assert "产品评审会".encode("utf-8") in payload

    doc = json.loads(payload.decode("utf-8"))
    assert doc["schema_version"] == 1
    assert doc["format"] == "calsync-calendar-backup"
    assert doc["trigger"] == "manual"
    assert doc["generator"].startswith("CalSync ")
    assert doc["summary"] == {
        "calendars": 1, "events": 3, "recurring_events": 1, "attachments": 3,
    }
    assert len(doc["calendars"]) == 1
    cal_doc = doc["calendars"][0]
    assert cal_doc["id"] == cal["id"]
    assert cal_doc["name"] == "工作日历"
    assert cal_doc["account"]["name"] == "测试账户"
    assert cal_doc["event_count"] == 3

    by_uid = {e["uid"]: e for e in cal_doc["events"]}
    rich = by_uid["rich-event-001@example.com"]
    assert rich["summary"] == "产品评审会，第一版续行：100%_完成"
    assert rich["start"] == "2026-12-29T10:00:00+08:00"
    assert rich["end"] == "2026-12-29T11:30:00+08:00"
    assert rich["is_recurring"] is True
    assert rich["recurrence_rule"] == "FREQ=WEEKLY;COUNT=6;BYDAY=MO,WE"  # icalendar normalizes order
    assert rich["organizer"]["name"] == "王芳"
    assert rich["organizer"]["email"] == "wangfang@example.com"
    assert [a["name"] for a in rich["attendees"]] == ["张三", "李四"]
    assert rich["attendees"][0]["status"] == "ACCEPTED"
    assert rich["attendees"][1]["role"] == "OPT-PARTICIPANT"
    assert rich["meeting_room"] == "上海厅"
    assert rich["location"] == "上海市浦东新区世纪大道 100 号，A 座 8 层"
    assert rich["checkin_required"] is True
    assert rich["checkin_time"] == "2026-12-29T09:45:00+08:00"
    assert '第一行：中文、emoji 🚀\n第二行，含逗号; 分号, 反斜杠\\ 与"双引号"\n第三行 <b>不是HTML</b> & 符号' == rich["description"]
    assert rich["attachments"] == ["议程，终版.pdf", "会议材料（第1版）.docx", "附件 二.xlsx"]
    assert rich["recurrence_id"] is None

    minimal = by_uid["minimal-001@example.com"]
    assert minimal["summary"] == "元旦假期"
    assert minimal["start"] == "2027-01-01" and minimal["end"] == "2027-01-02"
    assert minimal["is_recurring"] is False
    assert minimal["organizer"] is None
    assert minimal["attendees"] == []
    assert minimal["meeting_room"] is None
    assert minimal["location"] is None
    assert minimal["checkin_required"] is None
    assert minimal["checkin_time"] is None
    assert minimal["description"] is None
    assert minimal["attachments"] == []

    bare = by_uid["bare-001@example.com"]
    assert bare["summary"] is None and bare["start"] is None and bare["end"] is None
    assert bare["is_recurring"] is False
    assert bare["attendees"] == [] and bare["attachments"] == []

    # Attachment payloads are never stored, only their names.
    text = payload.decode("utf-8")
    assert "SGVsbG8gV29ybGQhIFRoaXMgaXMgYXR0YWNobWVudCBjb250ZW50" not in text
    assert "data:text/plain" not in text

    # Indexed state and metadata were updated, and the parse error is tracked.
    state = service.db.get_calendar_state(cal["id"])
    assert state["event_count"] == 3 and state["parse_errors"] == 1
    assert service.db.get_meta("last_backup_status") == "success"
    assert service.db.get_meta("last_backup_file") == result["filename"]
    backups = service.list_backups()
    assert len(backups) == 1 and backups[0]["sha256"] == result["sha256"]


def test_backup_requires_enabled_calendar(service):
    with pytest.raises(OperationError, match="没有已启用的日历"):
        service.backup_now("manual")
    assert service.db.get_meta("last_backup_status") is None


def test_backup_and_sync_are_mutually_exclusive(service):
    _, cal = add_account_and_calendar(service)
    _write_ics(service, cal["id"], "minimal.ics", MINIMAL_ICS)
    service.lock.acquire()
    try:
        with pytest.raises(OperationBusy):
            service.backup_now("manual")
        with pytest.raises(OperationBusy):
            service.sync_now("manual")
    finally:
        service.lock.release()
    # The engine is usable again once the lock is released.
    assert service.backup_now("manual")["status"] == "success"

    # Configuration changes are refused while a task is in progress.
    with service._state_lock:
        service._sync_running = True
    try:
        with pytest.raises(OperationBusy):
            service.add_account(AccountInput(name="X", url="https://e.com/"))
        with pytest.raises(OperationBusy):
            service.delete_calendar(cal["id"])
        with pytest.raises(OperationBusy):
            service.backup_now("manual")
    finally:
        with service._state_lock:
            service._sync_running = False


def test_backup_failure_is_reported(service, monkeypatch):
    _, cal = add_account_and_calendar(service)
    _write_ics(service, cal["id"], "minimal.ics", MINIMAL_ICS)

    def boom(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("calsync.backup_service.index_calendar", boom)
    result = service.backup_now("auto")
    assert result["status"] == "error"
    assert "disk full" in result["error"]
    assert service.db.get_meta("last_backup_status") == "error"
    assert "disk full" in service.db.get_meta("last_backup_error")
    assert service.db.get_meta("last_backup_trigger") == "auto"


def test_backup_retention_keep_last_and_protect_newest(service, data_dir: Path):
    _, cal = add_account_and_calendar(service)
    _write_ics(service, cal["id"], "minimal.ics", MINIMAL_ICS)
    service.update_settings(AppSettings(
        storage=StorageSettings(local_sync_dir="sync", backup_dir="backups"),
        retention=RetentionPolicy(keep_last=2, max_age_days=0),
    ))

    first = service.backup_now("manual")
    second = service.backup_now("manual")
    third = service.backup_now("manual")
    names = [first["filename"], second["filename"], third["filename"]]
    assert len(set(names)) == 3  # same-second collisions get a -NN suffix

    remaining = sorted(p.name for p in service.store.backup_dir.iterdir() if p.is_file())
    assert len(remaining) == 2
    assert third["filename"] in remaining
    assert second["filename"] in remaining
    assert first["filename"] not in remaining
    assert set(third["removed"]) == {first["filename"]}
    listed = [b["filename"] for b in service.list_backups()]
    assert set(listed) == {second["filename"], third["filename"]}

    # keep_last=1 protects the just-created backup even if it is the only one.
    service.update_settings(AppSettings(
        storage=StorageSettings(local_sync_dir="sync", backup_dir="backups"),
        retention=RetentionPolicy(keep_last=1, max_age_days=0),
    ))
    fourth = service.backup_now("manual")
    remaining = [p.name for p in service.store.backup_dir.iterdir() if p.is_file()]
    assert remaining == [fourth["filename"]]


def test_backup_retention_max_age_removes_old_files(service, data_dir: Path):
    _, cal = add_account_and_calendar(service)
    _write_ics(service, cal["id"], "minimal.ics", MINIMAL_ICS)
    service.update_settings(AppSettings(
        storage=StorageSettings(local_sync_dir="sync", backup_dir="backups"),
        retention=RetentionPolicy(keep_last=10, max_age_days=30),
    ))
    backup_dir = service.store.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)

    old_stamp = (datetime.now().astimezone() - timedelta(days=45)).strftime("%Y%m%d-%H%M%S")
    old_name = f"calsync-backup-{old_stamp}.json"
    old_path = backup_dir / old_name
    old_path.write_text('{"old": true}', encoding="utf-8")
    old_created = (datetime.now().astimezone() - timedelta(days=45)).isoformat(timespec="seconds")
    service.db.add_backup({
        "filename": old_name, "created_at": old_created, "trigger": "manual",
        "size_bytes": old_path.stat().st_size, "sha256": "x", "event_count": 0,
        "calendar_count": 0, "attachment_count": 0, "recurring_count": 0,
    })

    recent_stamp = (datetime.now().astimezone() - timedelta(days=3)).strftime("%Y%m%d-%H%M%S")
    recent_name = f"calsync-backup-{recent_stamp}.json"
    recent_path = backup_dir / recent_name
    recent_path.write_text('{"recent": true}', encoding="utf-8")
    recent_created = (datetime.now().astimezone() - timedelta(days=3)).isoformat(timespec="seconds")
    service.db.add_backup({
        "filename": recent_name, "created_at": recent_created, "trigger": "manual",
        "size_bytes": recent_path.stat().st_size, "sha256": "y", "event_count": 0,
        "calendar_count": 0, "attachment_count": 0, "recurring_count": 0,
    })

    result = service.backup_now("manual")
    assert result["status"] == "success"
    remaining = {p.name for p in backup_dir.iterdir() if p.is_file()}
    assert old_name not in remaining and not old_path.exists()
    assert recent_name in remaining
    assert result["filename"] in remaining
    assert old_name in result["removed"]


def test_prune_ignores_foreign_files_and_missing_files(service):
    _, cal = add_account_and_calendar(service)
    _write_ics(service, cal["id"], "minimal.ics", MINIMAL_ICS)
    backup_dir = service.store.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)
    foreign = backup_dir / "manual-export.json"
    foreign.write_text("{}", encoding="utf-8")
    # DB row whose file vanished is reconciled away.
    service.db.add_backup({
        "filename": "calsync-backup-20200101-000000.json",
        "created_at": "2020-01-01T00:00:00+08:00", "trigger": "manual",
        "size_bytes": 1, "sha256": "z", "event_count": 0, "calendar_count": 0,
        "attachment_count": 0, "recurring_count": 0,
    })
    engine = BackupEngine(service.store, service.db, service.logs, threading.Lock())
    removed = engine.prune(backup_dir, RetentionPolicy(keep_last=1, max_age_days=1))
    assert removed == []
    assert foreign.exists()
    assert service.db.get_backup(1) is None


def test_backup_delete_updates_metadata(service, data_dir: Path):
    _, cal = add_account_and_calendar(service)
    _write_ics(service, cal["id"], "minimal.ics", MINIMAL_ICS)
    first = service.backup_now("manual")
    second = service.backup_now("manual")

    service.delete_backup(second["backup_id"])
    assert not (service.store.backup_dir / second["filename"]).exists()
    assert [b["id"] for b in service.list_backups()] == [first["backup_id"]]
    assert service.db.get_meta("last_backup_file") == first["filename"]
    assert service.db.get_meta("last_backup_status") == "success"

    service.delete_backup(first["backup_id"])
    assert service.list_backups() == []
    assert service.db.get_meta("last_backup_status") == "never"
    assert service.db.get_meta("last_backup_at") is None

    with pytest.raises(KeyError):
        service.delete_backup(9999)
    with pytest.raises(KeyError):
        service.get_backup_file(9999)


def test_backup_disabled_calendars_are_excluded(service):
    account, cal = add_account_and_calendar(service)
    _write_ics(service, cal["id"], "minimal.ics", MINIMAL_ICS)
    from calsync.config import CalendarInput

    service.update_calendar(cal["id"], CalendarInput(
        account_id=account["id"], name=cal["name"], remote_url=cal["remote_url"],
        color=cal["color"], enabled=False,
    ))
    with pytest.raises(OperationError):
        service.backup_now("manual")


def test_backup_filename_regex():
    assert BACKUP_RE.match("calsync-backup-20261228-143000.json")
    assert BACKUP_RE.match("calsync-backup-20261228-143000-01.json")
    assert not BACKUP_RE.match("calsync-backup-20261228-143000.json.bak")
    assert not BACKUP_RE.match("../calsync-backup-20261228-143000.json")
    assert re.match(r"^\d{8}-\d{6}$", "20261228-143000")
