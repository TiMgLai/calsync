"""Shared fixtures and sample calendar data for CalSync tests."""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from calsync.config import AccountInput, CalendarInput, ConfigStore  # noqa: E402
from calsync.db import Database  # noqa: E402
from calsync.logstore import LogStore  # noqa: E402
from calsync.service import AppService  # noqa: E402


def crlf(text: str) -> bytes:
    """Normalize a triple-quoted ICS snippet to RFC 5545 CRLF line endings.

    Common indentation is removed while a single leading space is preserved so
    that folded continuation lines inside the snippets stay folded.
    """
    body = textwrap.dedent(text).strip("\n")
    lines = [line.rstrip() for line in body.splitlines()]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


# A deliberately hostile event: Chinese text, RFC 5545 folding, escaped commas,
# semicolons, backslashes and quotes, a weekly recurrence, two attendees plus a
# ROOM resource, a room attendee, check-in custom properties and three
# attachments (two URI forms with Chinese/encoded names and one inline BASE64).
RICH_ICS = crlf("""
BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//CalSync Tests//CN
CALSCALE:GREGORIAN
BEGIN:VEVENT
UID:rich-event-001@example.com
DTSTAMP:20261228T060000Z
DTSTART;TZID=Asia/Shanghai:20261229T100000
DTEND;TZID=Asia/Shanghai:20261229T113000
SUMMARY:产品评审会，第一版
 续行：100%_完成
DESCRIPTION:第一行：中文、emoji 🚀\\n第二行，含逗号; 分号\\, 反斜杠\\\\ 与"双引号"\\n第三行 <b>不是HTML</b> & 符号
LOCATION:上海市浦东新区世纪大道 100 号，A 座 8 层
RRULE:FREQ=WEEKLY;BYDAY=MO,WE;COUNT=6
ORGANIZER;CN="王芳":mailto:wangfang@example.com
ATTENDEE;CN="张三";ROLE=REQ-PARTICIPANT;PARTSTAT=ACCEPTED;CUTYPE=INDIVIDUAL:mailto:zhangsan@example.com
ATTENDEE;CN="李四";ROLE=OPT-PARTICIPANT;PARTSTAT=TENTATIVE:mailto:lisi@example.com
ATTENDEE;CN="上海厅";CUTYPE=ROOM;ROLE=REQ-PARTICIPANT:mailto:shanghai-room@rooms.example.com
X-CHECKIN-REQUIRED:TRUE
X-CHECKIN-TIME;TZID=Asia/Shanghai:20261229T094500
ATTACH;FILENAME="议程，终版.pdf":https://example.com/files/%E8%AE%AE%E7%A8%8B.pdf?token=abc
ATTACH;FILENAME="会议材料（第1版）.docx";ENCODING=BASE64;VALUE=BINARY:SGVsbG8gV29ybGQhIFRoaXMgaXMgYXR0YWNobWVudCBjb250ZW50
ATTACH:https://example.com/files/%E9%99%84%E4%BB%B6%20%E4%BA%8C.xlsx?download=1
END:VEVENT
END:VCALENDAR
""")

MINIMAL_ICS = crlf("""
BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//CalSync Tests//CN
BEGIN:VEVENT
UID:minimal-001@example.com
DTSTAMP:20261228T060000Z
DTSTART;VALUE=DATE:20270101
DTEND;VALUE=DATE:20270102
SUMMARY:元旦假期
END:VEVENT
END:VCALENDAR
""")

BARE_ICS = crlf("""
BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//CalSync Tests//CN
BEGIN:VEVENT
UID:bare-001@example.com
DTSTAMP:20261228T060000Z
END:VEVENT
END:VCALENDAR
""")


def add_account_and_calendar(
    service: AppService,
    name: str = "测试账户",
    url: str = "http://127.0.0.1:1/",
    username: str = "alice",
    password: str | None = "secret",
    calendar_name: str = "工作日历",
    remote_url: str = "http://127.0.0.1:1/calendars/alice/work/",
) -> tuple[dict, dict]:
    account = service.add_account(AccountInput(
        name=name, url=url, username=username, password=password, ca_cert="", enabled=True,
    ))
    calendar = service.add_calendar(CalendarInput(
        account_id=account["id"], name=calendar_name, remote_url=remote_url,
        color="#0f766e", enabled=True,
    ))
    return account, calendar


@pytest.fixture()
def data_dir(tmp_path: Path) -> Path:
    d = tmp_path / "data"
    d.mkdir()
    return d


@pytest.fixture()
def store(data_dir: Path) -> ConfigStore:
    return ConfigStore(data_dir)


@pytest.fixture()
def db(data_dir: Path) -> Database:
    return Database(data_dir / "state.db")


@pytest.fixture()
def logs(db: Database, data_dir: Path) -> LogStore:
    return LogStore(db, data_dir / "logs")


@pytest.fixture()
def service(data_dir: Path) -> AppService:
    return AppService(data_dir, startup_delay_seconds=3600)
