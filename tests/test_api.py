"""HTTP API tests against the FastAPI application (no network, no vdirsyncer)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from calsync.api import create_app
from calsync.config import AppSettings

from calsync.indexer import index_calendar

from conftest import BARE_ICS, MINIMAL_ICS, RICH_ICS


@pytest.fixture()
def client(service):
    app = create_app(service=service, start_scheduler=False)
    with TestClient(app) as c:
        yield c


def _create_account(client, **overrides):
    payload = {
        "name": "测试账户", "url": "http://127.0.0.1:1/", "username": "alice",
        "password": "secret", "ca_cert": "", "enabled": True,
    }
    payload.update(overrides)
    return client.post("/api/accounts", json=payload)


def _create_calendar(client, account_id, **overrides):
    payload = {
        "account_id": account_id, "name": "工作日历",
        "remote_url": "http://127.0.0.1:1/calendars/alice/work/",
        "color": "#0f766e", "enabled": True,
    }
    payload.update(overrides)
    return client.post("/api/calendars", json=payload)


def test_health_index_and_static(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["name"] == "CalSync"

    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "CalSync" in r.text

    for asset in ("/static/app.js", "/static/styles.css", "/static/favicon.svg"):
        assert client.get(asset).status_code == 200, asset
    assert client.get("/api/status").headers["cache-control"] == "no-store"
    assert client.get("/api/openapi.json").status_code == 200


def test_initial_status_and_config(client, service):
    st = client.get("/api/status").json()
    assert st["service"]["name"] == "CalSync"
    assert st["service"]["data_dir"] == str(service.data_dir)
    assert st["service"]["scheduler_running"] is False
    assert st["sync"]["last_status"] == "never" and st["sync"]["running"] is False
    assert st["backup"]["last_status"] == "never" and st["backup"]["running"] is False
    assert st["backup"]["retention"]["keep_last"] == 30
    assert st["stats"] == {
        "accounts": 0, "enabled_accounts": 0, "calendars": 0, "enabled_calendars": 0,
        "events": 0, "recurring_events": 0, "attachments": 0, "backups": 0,
    }
    assert st["calendars"] == []

    cfg = client.get("/api/config").json()
    assert cfg["accounts"] == [] and cfg["calendars"] == []
    assert cfg["storage"]["local_sync_dir"] == "sync"
    assert cfg["sync"]["auto_sync"] is True


def test_account_crud_and_validation(client, service):
    # Invalid URL and unknown fields are rejected with a Chinese message.
    r = _create_account(client, url="not-a-url")
    assert r.status_code == 400
    assert "URL" in r.json()["detail"]
    r = _create_account(client, unknown="x")
    assert r.status_code == 400

    r = _create_account(client)
    assert r.status_code == 201
    acc = r.json()
    assert acc["has_password"] is True and "password_enc" not in acc
    assert acc["url"] == "http://127.0.0.1:1/"

    r = client.put(f"/api/accounts/{acc['id']}", json={
        "name": "改名账户", "url": "http://127.0.0.1:1/", "username": "alice",
        "password": None, "ca_cert": "", "enabled": True,
    })
    assert r.status_code == 200
    assert r.json()["name"] == "改名账户" and r.json()["has_password"] is True

    assert client.put("/api/accounts/ghost", json={
        "name": "x", "url": "http://127.0.0.1:1/",
    }).status_code == 404

    # Account with a calendar cannot be deleted.
    cal = _create_calendar(client, acc["id"]).json()
    r = client.delete(f"/api/accounts/{acc['id']}")
    assert r.status_code == 400
    assert "请先删除这些日历" in r.json()["detail"]

    assert client.delete(f"/api/calendars/{cal['id']}").status_code == 200
    assert client.delete(f"/api/accounts/{acc['id']}").status_code == 200
    assert client.get("/api/config").json()["accounts"] == []


def test_calendar_crud(client):
    acc = _create_account(client).json()
    r = _create_calendar(client, "ghost")
    assert r.status_code == 400 and "所选账户不存在" in r.json()["detail"]

    r = _create_calendar(client, acc["id"])
    assert r.status_code == 201
    cal = r.json()
    assert cal["account_name"] == "测试账户"
    assert cal["effective_url"] == "http://127.0.0.1:1/calendars/alice/work/"
    assert cal["local_dir"].endswith(cal["id"])

    r = client.put(f"/api/calendars/{cal['id']}", json={
        "account_id": acc["id"], "name": "新名字", "remote_url": "",
        "color": "#123456", "enabled": False,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "新名字" and body["enabled"] is False
    assert body["effective_url"] == "http://127.0.0.1:1/"

    r = client.put(f"/api/calendars/{cal['id']}", json={
        "account_id": acc["id"], "name": "x", "color": "blue",
    })
    assert r.status_code == 400

    assert client.put("/api/calendars/ghost", json={"account_id": acc["id"], "name": "x"}).status_code == 404
    assert client.delete("/api/calendars/ghost").status_code == 404


def test_settings_endpoint(client):
    r = client.put("/api/settings", json={
        "sync": {"auto_sync": False, "interval_minutes": 60},
        "storage": {"local_sync_dir": "data-sync", "backup_dir": "data-backups"},
        "backup_schedule": {"enabled": True, "frequency": "weekly", "interval_minutes": 720, "time": "04:15", "weekday": 6},
        "retention": {"keep_last": 7, "max_age_days": 0},
    })
    assert r.status_code == 200
    body = r.json()
    assert body["sync"] == {"auto_sync": False, "interval_minutes": 60}
    assert body["backup_schedule"]["frequency"] == "weekly"
    assert body["backup_schedule"]["weekday"] == 6
    assert body["retention"] == {"keep_last": 7, "max_age_days": 0}
    assert body["storage"]["local_sync_dir"] == "data-sync"

    # Overlapping directories and out-of-range values are rejected.
    r = client.put("/api/settings", json={
        "storage": {"local_sync_dir": "same", "backup_dir": "same"},
    })
    assert r.status_code == 400
    assert "不能相同" in r.json()["detail"]

    r = client.put("/api/settings", json={"sync": {"interval_minutes": 0}})
    assert r.status_code == 400
    r = client.put("/api/settings", json={"backup_schedule": {"frequency": "hourly"}})
    assert r.status_code == 400
    r = client.put("/api/settings", json={"backup_schedule": {"time": "25:61"}})
    assert r.status_code == 400

    # Rejected updates leave the stored settings untouched.
    cfg = client.get("/api/config").json()
    assert cfg["sync"]["interval_minutes"] == 60


def test_sync_and_backup_preconditions(client, service):
    # No enabled calendar -> 400.
    assert client.post("/api/sync?wait=true").status_code == 400
    assert client.post("/api/backup?wait=true").status_code == 400

    acc = _create_account(client).json()
    _create_calendar(client, acc["id"])

    # A running task makes new operations return 409.
    with service._state_lock:
        service._sync_running = True
    try:
        r = client.post("/api/sync")
        assert r.status_code == 409
        r = client.post("/api/backup?wait=true")
        assert r.status_code == 409
        r = client.put("/api/settings", json={"sync": {"interval_minutes": 5}})
        assert r.status_code == 409
        r = client.post("/api/accounts", json={"name": "x", "url": "http://127.0.0.1:1/"})
        assert r.status_code == 409
    finally:
        with service._state_lock:
            service._sync_running = False

    # Backup works purely on local files.
    assert client.post("/api/backup").status_code == 202
    # The async task finishes quickly; poll the status endpoint.
    import time

    for _ in range(100):
        st = client.get("/api/status").json()
        if not st["backup"]["running"] and st["backup"]["last_status"] != "never":
            break
        time.sleep(0.05)
    assert st["backup"]["last_status"] == "success"
    assert st["backup"]["running"] is False
    assert st["backup"]["last_file"].startswith("calsync-backup-")
    assert st["stats"]["backups"] == 1


def test_backup_download_and_delete(client, service):
    acc = _create_account(client).json()
    cal = _create_calendar(client, acc["id"]).json()
    directory = service.store.calendar_dir(cal["id"])
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "rich.ics").write_bytes(RICH_ICS)

    r = client.post("/api/backup?wait=true")
    assert r.status_code == 200
    result = r.json()
    assert result["status"] == "success" and result["event_count"] == 1

    listing = client.get("/api/backups").json()
    assert listing["total"] == 1
    item = listing["items"][0]
    assert item["id"] == result["backup_id"]
    assert item["trigger_label"] == "手动"
    assert item["sha256"] == result["sha256"]

    dl = client.get(f"/api/backups/{item['id']}/download")
    assert dl.status_code == 200
    assert "attachment" in dl.headers.get("content-disposition", "")
    assert hashlib.sha256(dl.content).hexdigest() == result["sha256"]
    doc = json.loads(dl.content.decode("utf-8"))
    assert doc["calendars"][0]["events"][0]["summary"].startswith("产品评审会")

    assert client.get("/api/backups/999/download").status_code == 404
    assert client.delete("/api/backups/999").status_code == 404

    # A DB row pointing at a missing file yields 404 and is cleaned up.
    missing = service.db.add_backup({
        "filename": "calsync-backup-20200101-000000.json", "created_at": "2020-01-01T00:00:00+08:00",
        "trigger": "manual", "size_bytes": 0, "sha256": "", "event_count": 0,
        "calendar_count": 0, "attachment_count": 0, "recurring_count": 0,
    })
    assert client.get(f"/api/backups/{missing}/download").status_code == 404
    assert service.db.get_backup(missing) is None

    assert client.delete(f"/api/backups/{item['id']}").status_code == 200
    assert client.get("/api/backups").json()["total"] == 0


def test_events_query_and_filters(client, service):
    acc = _create_account(client).json()
    cal = _create_calendar(client, acc["id"]).json()
    other = _create_calendar(client, acc["id"], name="第二个日历").json()
    directory = service.store.calendar_dir(cal["id"])
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "rich.ics").write_bytes(RICH_ICS)
    (directory / "minimal.ics").write_bytes(MINIMAL_ICS)
    other_dir = service.store.calendar_dir(other["id"])
    other_dir.mkdir(parents=True, exist_ok=True)
    (other_dir / "minimal2.ics").write_bytes(MINIMAL_ICS.replace(b"minimal-001", b"minimal-002"))

    assert client.post("/api/backup?wait=true").json()["event_count"] == 3

    all_events = client.get("/api/events").json()
    assert all_events["total"] == 3
    assert {e["calendar_name"] for e in all_events["items"]} == {"工作日历", "第二个日历"}
    assert all("calendar_color" in e for e in all_events["items"])

    # Search hits summary, description, attendees, attachments and location.
    for term in ("评审", "王芳", "张三", "议程", "世纪大道", "xlsx"):
        r = client.get("/api/events", params={"q": term}).json()
        assert r["total"] == 1, term
        assert r["items"][0]["summary"].startswith("产品评审会")

    # LIKE wildcards are treated literally: only the event whose summary
    # actually contains "%" or "_" matches (unescaped they would match all 3).
    assert client.get("/api/events", params={"q": "%"}).json()["total"] == 1
    assert client.get("/api/events", params={"q": "_"}).json()["total"] == 1
    assert client.get("/api/events", params={"q": "~"}).json()["total"] == 0
    # A backslash in the query is matched literally (the rich event's
    # description contains one literal backslash).
    assert client.get("/api/events", params={"q": "\\"}).json()["total"] == 1
    assert client.get("/api/events", params={"q": "反斜杠\\"}).json()["total"] == 1

    assert client.get("/api/events", params={"recurring": "true"}).json()["total"] == 1
    assert client.get("/api/events", params={"recurring": "false"}).json()["total"] == 2

    by_cal = client.get("/api/events", params={"calendar_id": cal["id"]}).json()
    assert by_cal["total"] == 2
    assert {e["calendar_id"] for e in by_cal["items"]} == {cal["id"]}

    paged = client.get("/api/events", params={"limit": 1, "offset": 1}).json()
    assert paged["total"] == 3 and len(paged["items"]) == 1
    assert paged["limit"] == 1 and paged["offset"] == 1

    assert client.get("/api/events", params={"calendar_id": "ghost"}).status_code == 404
    assert client.get("/api/events", params={"limit": 0}).status_code == 400
    assert client.get("/api/events", params={"limit": 9999}).status_code == 400

    event = next(e for e in all_events["items"] if e["summary"].startswith("产品评审会"))
    assert event["is_recurring"] is True
    assert [a["name"] for a in event["attendees"]] == ["张三", "李四"]
    assert event["organizer"]["email"] == "wangfang@example.com"
    assert event["meeting_room"] == "上海厅"
    assert event["attachments"] == ["议程，终版.pdf", "会议材料（第1版）.docx", "附件 二.xlsx"]
    assert event["checkin_required"] is True


def test_logs_query_filter_and_clear(client, service):
    service.logs.info("sync", "同步成功：工作日历", "日程 2 条")
    service.logs.warning("caldav", "连接测试失败：测试账户", "401 Unauthorized")
    service.logs.error("backup", "备份失败：磁盘已满", "OSError: disk full")

    r = client.get("/api/logs").json()
    assert r["total"] >= 3
    # Newest first.
    assert r["items"][0]["message"] == "备份失败：磁盘已满"

    r = client.get("/api/logs", params={"level": "error"}).json()
    assert r["total"] == 1 and r["items"][0]["source"] == "backup"

    r = client.get("/api/logs", params={"level": "warning,error"}).json()
    assert r["total"] == 2

    r = client.get("/api/logs", params={"source": "sync"}).json()
    assert r["total"] >= 1
    assert all(item["source"] == "sync" for item in r["items"])

    r = client.get("/api/logs", params={"q": "磁盘"}).json()
    assert r["total"] == 1

    r = client.get("/api/logs", params={"limit": 1, "offset": 1}).json()
    assert r["limit"] == 1 and len(r["items"]) == 1 and r["total"] >= 3

    assert client.get("/api/logs", params={"limit": 0}).status_code == 400
    assert client.get("/api/logs", params={"limit": 5000}).status_code == 400

    assert client.delete("/api/logs").status_code == 200
    after = client.get("/api/logs").json()
    # Clearing writes a single audit entry; the previous entries are gone.
    assert after["total"] == 1
    assert after["items"][0]["message"] == "日志已清空"
    assert all("磁盘" not in item["message"] for item in after["items"])


def test_unknown_route_returns_404(client):
    assert client.get("/api/does-not-exist").status_code == 404


def test_events_sorting_date_filter_and_day_counts(client, service):
    acc = _create_account(client).json()
    cal = _create_calendar(client, acc["id"]).json()
    directory = service.store.calendar_dir(cal["id"])
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "rich.ics").write_bytes(RICH_ICS)
    (directory / "minimal.ics").write_bytes(MINIMAL_ICS)
    (directory / "bare.ics").write_bytes(BARE_ICS)
    index_calendar(service.store, service.db, service.logs, cal["id"])

    # Default order is newest first; undated events sink to the end.
    items = client.get("/api/events").json()["items"]
    assert [e["uid"] for e in items] == [
        "minimal-001@example.com", "rich-event-001@example.com", "bare-001@example.com",
    ]
    assert items[0]["start"] == "2027-01-01"
    assert client.get("/api/events").json()["order"] == "desc"

    # Ascending order feeds the per-day list panel.
    asc = client.get("/api/events", params={"order": "asc"}).json()
    assert asc["order"] == "asc"
    assert [e["uid"] for e in asc["items"]] == [
        "rich-event-001@example.com", "minimal-001@example.com", "bare-001@example.com",
    ]

    # Filter by an exact start date.
    day = client.get("/api/events", params={"date": "2026-12-29", "order": "asc"}).json()
    assert day["total"] == 1 and day["items"][0]["uid"] == "rich-event-001@example.com"
    assert client.get("/api/events", params={"date": "2026-12-30"}).json()["total"] == 0

    # Invalid parameters are rejected with 400.
    assert client.get("/api/events", params={"order": "down"}).status_code == 400
    assert client.get("/api/events", params={"date": "2026/12/29"}).status_code == 400
    assert client.get("/api/events/days", params={"start": "2027-01-02", "end": "2027-01-01"}).status_code == 400
    assert client.get("/api/events/days", params={"start": "bad"}).status_code == 400

    # Per-day counts over a range; undated events are excluded.
    days = client.get("/api/events/days", params={"start": "2026-12-01", "end": "2027-01-31"}).json()
    assert days["items"] == [
        {"date": "2026-12-29", "count": 1},
        {"date": "2027-01-01", "count": 1},
    ]
    assert days["total"] == 2

    # The same filters apply to the aggregation.
    hit = client.get("/api/events/days", params={"q": "评审"}).json()
    assert hit["items"] == [{"date": "2026-12-29", "count": 1}]
    single = client.get("/api/events/days", params={"recurring": "false"}).json()
    assert single["items"] == [{"date": "2027-01-01", "count": 1}]
    assert client.get("/api/events/days", params={"calendar_id": "ghost"}).status_code == 404
    assert client.get("/api/events/days", params={"calendar_id": cal["id"]}).json()["total"] == 2
