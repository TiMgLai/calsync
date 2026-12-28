"""End-to-end test: real Radicale CalDAV server + vdirsyncer + backup.

Marked ``e2e``; skipped automatically when Radicale is not installed.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from calsync.config import AccountInput, CalendarInput, now_iso

from conftest import MINIMAL_ICS, RICH_ICS

pytestmark = pytest.mark.e2e

try:  # pragma: no cover - import guard
    import radicale  # noqa: F401

    HAS_RADICALE = True
except Exception:  # noqa: BLE001
    HAS_RADICALE = False

pytestmark = [pytest.mark.e2e, pytest.mark.skipif(not HAS_RADICALE, reason="Radicale 未安装")]

RADICALE_RUNNER = '''
import os, shutil, sys

def _rmtree(path, ignore_errors=False, onerror=None, **kwargs):
    try:
        for root, dirs, files in os.walk(path, topdown=False):
            for name in files:
                os.unlink(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        os.rmdir(path)
    except FileNotFoundError:
        pass

shutil.rmtree = _rmtree
from radicale.__main__ import run
sys.argv = ["radicale", "--config", sys.argv[1]]
run()
'''


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_for_port(port: int, proc: subprocess.Popen, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            out = (proc.stdout.read() if proc.stdout else "") + (proc.stderr.read() if proc.stderr else "")
            raise RuntimeError(f"Radicale 提前退出：{out}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("等待 Radicale 启动超时")


@pytest.fixture()
def radicale(tmp_path: Path):
    if not HAS_RADICALE:
        pytest.skip("Radicale 未安装")
    port = _free_port()
    base = tmp_path / "radicale"
    base.mkdir()
    (base / "users").write_text("alice:secret\n", encoding="utf-8")
    config = base / "config"
    config.write_text(
        "[server]\n"
        f"hosts = 127.0.0.1:{port}\n"
        "\n[auth]\n"
        "type = htpasswd\n"
        f"htpasswd_filename = {base / 'users'}\n"
        "htpasswd_encryption = plain\n"
        "\n[storage]\n"
        f"filesystem_folder = {base / 'collections'}\n"
        "\n[logging]\n"
        "level = warning\n",
        encoding="utf-8",
    )
    runner = base / "run_radicale.py"
    runner.write_text(RADICALE_RUNNER, encoding="utf-8")

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    proc = subprocess.Popen(
        [sys.executable, str(runner), str(config)],
        cwd=str(base), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    try:
        _wait_for_port(port, proc)
        yield f"http://127.0.0.1:{port}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:  # pragma: no cover
            proc.kill()
            proc.wait(timeout=5)


def _mkcalendar(base: str, path: str = "/alice/work/") -> None:
    with httpx.Client(auth=("alice", "secret"), timeout=15.0) as client:
        r = client.request("MKCALENDAR", base.rstrip("/") + path)
        assert r.status_code in (201, 405), f"MKCALENDAR 失败: {r.status_code} {r.text}"


def _put_event(base: str, name: str, ics: bytes, path: str = "/alice/work/") -> None:
    with httpx.Client(auth=("alice", "secret"), timeout=15.0) as client:
        r = client.put(
            base.rstrip("/") + path + name,
            content=ics,
            headers={"Content-Type": "text/calendar; charset=utf-8"},
        )
        assert r.status_code in (200, 201, 204), f"PUT 失败: {r.status_code} {r.text}"


def _delete_event(base: str, name: str, path: str = "/alice/work/") -> None:
    with httpx.Client(auth=("alice", "secret"), timeout=15.0) as client:
        r = client.delete(base.rstrip("/") + path + name)
        assert r.status_code in (200, 204, 404), f"DELETE 失败: {r.status_code} {r.text}"


def test_full_sync_backup_and_error_flow(radicale: str, tmp_path: Path):
    from calsync.service import AppService

    _mkcalendar(radicale)
    _put_event(radicale, "rich-event.ics", RICH_ICS)
    _put_event(radicale, "minimal-event.ics", MINIMAL_ICS)

    svc = AppService(tmp_path / "data", startup_delay_seconds=3600)
    try:
        account = svc.add_account(AccountInput(
            name="本地 Radicale", url=radicale + "/", username="alice", password="secret",
        ))
        calendar = svc.add_calendar(CalendarInput(
            account_id=account["id"], name="工作", remote_url=radicale + "/alice/work/",
        ))

        # Connection test and remote discovery work against the real server.
        probe = svc.test_account(account["id"])
        assert probe["ok"] is True and probe["status_code"] == 207
        discovered = svc.discover_calendars(account["id"])
        assert any(c["url"].rstrip("/").endswith("/alice/work") for c in discovered)

        # 1) First sync: discover + sync, Chinese event indexed with all fields.
        first = svc.sync_now("manual")
        assert first["status"] == "success", first
        assert first["calendars"][0]["event_count"] == 2
        events, total = svc.db.list_events()
        assert total == 2
        rich = next(e for e in events if e["uid"] == "rich-event-001@example.com")
        assert rich["summary"] == "产品评审会，第一版续行：100%_完成"
        assert [a["name"] for a in rich["attendees"]] == ["张三", "李四"]
        assert rich["meeting_room"] == "上海厅"
        assert rich["attachments"] == ["议程，终版.pdf", "会议材料（第1版）.docx", "附件 二.xlsx"]
        assert rich["checkin_required"] is True
        local_dir = svc.store.calendar_dir(calendar["id"])
        local_ics = sorted(p.name for p in local_dir.glob("*.ics"))
        assert len(local_ics) == 2, local_ics
        state = svc.db.get_calendar_state(calendar["id"])
        assert state["last_status"] == "success" and state["event_count"] == 2
        assert state["last_success_at"] is not None

        # The generated vdirsyncer config must never contain the password.
        vd_cfg = svc.store.vdirsyncer_config_path().read_text(encoding="utf-8")
        assert '"secret"' not in vd_cfg
        assert "password = " not in vd_cfg
        assert "password.fetch" in vd_cfg

        # 2) Remote change + deletion: update is pulled, deleted event removed.
        updated = RICH_ICS.replace(
            "SUMMARY:产品评审会，第一版\r\n 续行：100%_完成".encode("utf-8"),
            "SUMMARY:产品评审会（已更新）".encode("utf-8"),
        )
        assert updated != RICH_ICS
        _put_event(radicale, "rich-event.ics", updated)
        _delete_event(radicale, "minimal-event.ics")
        second = svc.sync_now("manual")
        assert second["status"] == "success", second
        assert second["calendars"][0]["event_count"] == 1
        events, total = svc.db.list_events()
        assert total == 1
        assert events[0]["summary"] == "产品评审会（已更新）"
        local_ics = sorted(p.name for p in local_dir.glob("*.ics"))
        assert len(local_ics) == 1, local_ics

        # 3) Backup reflects the updated local data with checksum and fields.
        backup = svc.backup_now("manual")
        assert backup["status"] == "success"
        assert backup["event_count"] == 1 and backup["attachment_count"] == 3
        path = svc.store.backup_dir / backup["filename"]
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == backup["sha256"]
        doc = json.loads(raw.decode("utf-8"))
        ev = doc["calendars"][0]["events"][0]
        assert ev["summary"] == "产品评审会（已更新）"
        assert ev["is_recurring"] is True
        assert ev["organizer"] == {
            "name": "王芳", "email": "wangfang@example.com", "display": "王芳 <wangfang@example.com>",
        }
        assert ev["location"] == "上海市浦东新区世纪大道 100 号，A 座 8 层"
        assert ev["checkin_time"] == "2026-12-29T09:45:00+08:00"
        assert ev["attachments"] == ["议程，终版.pdf", "会议材料（第1版）.docx", "附件 二.xlsx"]
        assert "SGVsbG8gV29ybGQh" not in raw.decode("utf-8")

        # 4) Wrong credentials: sync fails with a readable error, local data kept.
        svc.update_account(account["id"], AccountInput(
            name="本地 Radicale", url=radicale + "/", username="alice", password="wrong-password",
        ))
        failed = svc.sync_now("manual")
        assert failed["status"] == "error", failed
        assert failed["error"]
        st = svc.status()
        assert st["sync"]["last_status"] == "error"
        assert st["sync"]["last_error"]
        cal_state = next(c for c in st["calendars"] if c["id"] == calendar["id"])
        assert cal_state["last_status"] == "error"
        assert cal_state["last_error"]
        # Previously synced event is still indexed and visible.
        assert svc.db.list_events()[1] == 1
        bad_probe = svc.test_account(account["id"])
        assert bad_probe["ok"] is False and bad_probe["status_code"] == 401
        # Error details were logged.
        log_items, log_total = svc.logs.query(level="ERROR")
        assert log_total >= 1 and any("同步失败" in item["message"] for item in log_items)
    finally:
        svc.shutdown()


def test_sync_error_when_server_unreachable(service):
    """A dead endpoint must surface as a clean error, not an exception."""
    port = _free_port()
    account = service.add_account(AccountInput(
        name="不可达服务器", url=f"http://127.0.0.1:{port}/", username="alice", password="x",
    ))
    service.add_calendar(CalendarInput(
        account_id=account["id"], name="离线日历", remote_url=f"http://127.0.0.1:{port}/alice/work/",
    ))
    result = service.sync_now("manual")
    assert result["status"] == "error"
    assert result["calendars"][0]["status"] == "error"
    assert result["calendars"][0]["error"]
    state = service.db.get_calendar_state(result["calendars"][0]["calendar_id"])
    assert state["last_status"] == "error"
    assert state["last_error"]
    assert state["last_attempt_at"] is not None
