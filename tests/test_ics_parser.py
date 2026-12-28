"""Tests for RFC 5545 field extraction and missing-field semantics."""

from __future__ import annotations

import json

import pytest

from calsync.ics_parser import IcsParseError, parse_ics
from conftest import BARE_ICS, MINIMAL_ICS, RICH_ICS, crlf


def test_rich_event_all_fields_and_chinese_special_characters():
    events = parse_ics(RICH_ICS, "cal_work", "rich-event-001.ics")
    assert len(events) == 1
    ev = events[0]

    assert ev["summary"] == "产品评审会，第一版续行：100%_完成"
    assert ev["start"] == "2026-12-29T10:00:00+08:00"
    assert ev["end"] == "2026-12-29T11:30:00+08:00"
    assert ev["is_recurring"] is True
    assert "FREQ=WEEKLY" in ev["recurrence_rule"]
    assert "BYDAY=MO,WE" in ev["recurrence_rule"]
    assert ev["recurrence_id"] is None

    assert ev["organizer"] == {
        "name": "王芳", "email": "wangfang@example.com",
        "display": "王芳 <wangfang@example.com>",
    }
    # Two human attendees; the CUTYPE=ROOM resource is promoted to meeting_room
    # and is not listed as a participant.
    assert [a["name"] for a in ev["attendees"]] == ["张三", "李四"]
    assert ev["attendees"][0]["status"] == "ACCEPTED"
    assert ev["attendees"][0]["role"] == "REQ-PARTICIPANT"
    assert ev["attendees"][1]["status"] == "TENTATIVE"
    assert all(a["email"] != "shanghai-room@rooms.example.com" for a in ev["attendees"])
    assert ev["meeting_room"] == "上海厅"
    assert ev["location"] == "上海市浦东新区世纪大道 100 号，A 座 8 层"

    assert ev["checkin_required"] is True
    assert ev["checkin_time"] == "2026-12-29T09:45:00+08:00"

    assert ev["description"] == (
        '第一行：中文、emoji 🚀\n第二行，含逗号; 分号, 反斜杠\\ 与"双引号"\n'
        "第三行 <b>不是HTML</b> & 符号"
    )
    assert ev["attachments"] == ["议程，终版.pdf", "会议材料（第1版）.docx", "附件 二.xlsx"]

    # Attachment payload bytes are never carried into the normalized record.
    serialized = json.dumps(ev, ensure_ascii=False)
    assert "SGVsbG8gV29ybGQ" not in serialized
    assert "token=abc" not in serialized
    assert "download=1" not in serialized
    assert ev["source_file"] == "rich-event-001.ics"


def test_missing_fields_are_null_or_empty():
    ev = parse_ics(MINIMAL_ICS, "cal_work", "minimal.ics")[0]
    assert ev["summary"] == "元旦假期"
    assert ev["start"] == "2027-01-01"
    assert ev["end"] == "2027-01-02"
    assert ev["is_recurring"] is False
    assert ev["recurrence_rule"] is None
    assert ev["organizer"] is None
    assert ev["attendees"] == []
    assert ev["meeting_room"] is None
    assert ev["location"] is None
    assert ev["checkin_required"] is None
    assert ev["checkin_time"] is None
    assert ev["description"] is None
    assert ev["attachments"] == []

    bare = parse_ics(BARE_ICS, "cal_work", "bare.ics")[0]
    assert bare["summary"] is None
    assert bare["start"] is None
    assert bare["end"] is None
    assert bare["uid"] == "bare-001@example.com"


def test_recurring_master_and_override_are_both_preserved():
    ics = crlf("""
    BEGIN:VCALENDAR
    VERSION:2.0
    PRODID:-//CalSync Tests//EN
    BEGIN:VEVENT
    UID:series-1@example.com
    DTSTAMP:20261228T060000Z
    DTSTART;TZID=Asia/Shanghai:20261201T090000
    DTEND;TZID=Asia/Shanghai:20261201T100000
    RRULE:FREQ=DAILY;COUNT=10
    SUMMARY:每日站会
    END:VEVENT
    BEGIN:VEVENT
    UID:series-1@example.com
    DTSTAMP:20261228T060000Z
    RECURRENCE-ID;TZID=Asia/Shanghai:20261203T090000
    DTSTART;TZID=Asia/Shanghai:20261203T110000
    DTEND;TZID=Asia/Shanghai:20261203T120000
    SUMMARY:每日站会（改期）
    END:VEVENT
    END:VCALENDAR
    """)
    events = parse_ics(ics, "cal_work", "series.ics")
    assert len(events) == 2
    master, override = events
    assert master["uid"] == override["uid"] == "series-1@example.com"
    assert master["is_recurring"] is True
    assert master["recurrence_id"] is None
    assert override["is_recurring"] is True
    assert override["recurrence_id"] == "2026-12-03T09:00:00+08:00"
    assert override["summary"] == "每日站会（改期）"
    assert override["start"] == "2026-12-03T11:00:00+08:00"
    assert master["event_id"] != override["event_id"]
    # Deterministic IDs across repeated parses (stable indexing).
    again = parse_ics(ics, "cal_work", "series.ics")
    assert [e["event_id"] for e in again] == [e["event_id"] for e in events]


def test_duplicate_uid_without_recurrence_id_still_unique():
    ics = crlf("""
    BEGIN:VCALENDAR
    VERSION:2.0
    PRODID:-//CalSync Tests//EN
    BEGIN:VEVENT
    UID:dup@example.com
    DTSTART:20270101T010000Z
    DTEND:20270101T020000Z
    SUMMARY:First
    END:VEVENT
    BEGIN:VEVENT
    UID:dup@example.com
    DTSTART:20270102T010000Z
    DTEND:20270102T020000Z
    SUMMARY:Second
    END:VEVENT
    END:VCALENDAR
    """)
    events = parse_ics(ics, "c1")
    assert len(events) == 2
    assert len({e["event_id"] for e in events}) == 2
    assert [e["summary"] for e in events] == ["First", "Second"]


def test_rdate_without_rrule_marks_recurring():
    ics = crlf("""
    BEGIN:VCALENDAR
    VERSION:2.0
    PRODID:-//CalSync Tests//EN
    BEGIN:VEVENT
    UID:rdate-1
    DTSTART:20270101T010000Z
    DTEND:20270101T020000Z
    RDATE:20270103T010000Z
    SUMMARY:RDATE only
    END:VEVENT
    END:VCALENDAR
    """)
    ev = parse_ics(ics, "c1")[0]
    assert ev["is_recurring"] is True
    assert ev["recurrence_rule"] is None


def test_all_day_floating_time_and_duration_fallback():
    ics = crlf("""
    BEGIN:VCALENDAR
    VERSION:2.0
    PRODID:-//CalSync Tests//EN
    BEGIN:VEVENT
    UID:all-day
    DTSTART;VALUE=DATE:20270201
    DTEND;VALUE=DATE:20270202
    SUMMARY:全天活动
    END:VEVENT
    BEGIN:VEVENT
    UID:floating
    DTSTART:20270201T090000
    DURATION:PT1H30M
    SUMMARY:浮动时间 + DURATION
    END:VEVENT
    END:VCALENDAR
    """)
    all_day, floating = parse_ics(ics, "c1")
    assert all_day["start"] == "2027-02-01" and all_day["end"] == "2027-02-02"
    assert floating["start"] == "2027-02-01T09:00:00"
    assert floating["end"] == "2027-02-01T10:30:00"


def test_checkin_property_aliases_and_formats():
    ics = crlf("""
    BEGIN:VCALENDAR
    VERSION:2.0
    PRODID:-//CalSync Tests//EN
    BEGIN:VEVENT
    UID:c1
    DTSTART:20270301T010000Z
    SUMMARY:中文布尔值
    X-CHECK-IN-REQUIRED:是
    X-CHECK-IN-TIME:2027-03-01T08:45:00+08:00
    END:VEVENT
    BEGIN:VEVENT
    UID:c2
    DTSTART:20270302T010000Z
    SUMMARY:UTC 时间
    X-CHECKIN-REQUIRED:false
    X-CHECKIN-TIME:20270302T084500Z
    END:VEVENT
    BEGIN:VEVENT
    UID:c3
    DTSTART:20270303T010000Z
    SUMMARY:日期形式与无法解析值
    X-CHECKIN-REQUIRED:MAYBE
    X-CHECKIN-TIME:下周一上午
    END:VEVENT
    END:VCALENDAR
    """)
    c1, c2, c3 = parse_ics(ics, "c1")
    assert c1["checkin_required"] is True
    assert c1["checkin_time"] == "2027-03-01T08:45:00+08:00"
    assert c2["checkin_required"] is False
    assert c2["checkin_time"] == "2027-03-02T08:45:00+00:00"
    assert c3["checkin_required"] is None  # unrecognized -> treated as missing
    assert c3["checkin_time"] == "下周一上午"  # unknown non-empty value preserved


def test_meeting_room_explicit_property_takes_precedence():
    ics = crlf("""
    BEGIN:VCALENDAR
    VERSION:2.0
    PRODID:-//CalSync Tests//EN
    BEGIN:VEVENT
    UID:room-1
    DTSTART:20270401T010000Z
    SUMMARY:多会议室
    X-MEETING-ROOM:北京厅
    X-ROOM:成都厅
    ATTENDEE;CN="上海厅";CUTYPE=ROOM:mailto:room@example.com
    END:VEVENT
    BEGIN:VEVENT
    UID:room-2
    DTSTART:20270402T010000Z
    SUMMARY:仅资源参与者
    ATTENDEE;CN="广州厅";CUTYPE=ROOM:mailto:room2@example.com
    ATTENDEE;CN="王五";CUTYPE=INDIVIDUAL:mailto:wangwu@example.com
    END:VEVENT
    END:VCALENDAR
    """)
    r1, r2 = parse_ics(ics, "c1")
    assert r1["meeting_room"] == "北京厅、成都厅"
    assert r1["attendees"] == []
    assert r2["meeting_room"] == "广州厅"
    assert [a["name"] for a in r2["attendees"]] == ["王五"]


def test_attachment_name_edge_cases_and_payload_exclusion():
    ics = crlf("""
    BEGIN:VCALENDAR
    VERSION:2.0
    PRODID:-//CalSync Tests//EN
    BEGIN:VEVENT
    UID:att-1
    DTSTART:20270501T010000Z
    SUMMARY:附件测试
    ATTACH;FILENAME="报价单,最终版（含"引号"）.pdf":https://example.com/a.pdf
    ATTACH;ENCODING=BASE64;VALUE=BINARY:QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVo=
    ATTACH:data:text/plain;base64,SGVsbG8=
    ATTACH:https://example.com/path/%E4%BC%9A%E8%AE%AE%E7%BA%AA%E8%A6%81.txt?x=1#frag
    ATTACH;FILENAME="报价单,最终版（含"引号"）.pdf":https://example.com/b.pdf
    END:VEVENT
    END:VCALENDAR
    """)
    ev = parse_ics(ics, "c1")[0]
    assert ev["attachments"] == [
        '报价单,最终版（含"引号"）.pdf',
        "未命名附件-2",
        "未命名附件-3",
        "会议纪要.txt",
        '报价单,最终版（含"引号"）.pdf',
    ]
    serialized = json.dumps(ev, ensure_ascii=False)
    for payload in ("QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVo", "SGVsbG8", "data:text/plain"):
        assert payload not in serialized


def test_organizer_without_cn_and_plain_address():
    ics = crlf("""
    BEGIN:VCALENDAR
    VERSION:2.0
    PRODID:-//CalSync Tests//EN
    BEGIN:VEVENT
    UID:org-1
    DTSTART:20270601T010000Z
    SUMMARY:无 CN 组织者
    ORGANIZER:mailto:boss@example.com
    ATTENDEE;CN="仅有姓名";ROLE=CHAIR:mailto:chair@example.com
    END:VEVENT
    END:VCALENDAR
    """)
    ev = parse_ics(ics, "c1")[0]
    assert ev["organizer"] == {"name": "", "email": "boss@example.com", "display": "boss@example.com"}
    assert ev["attendees"][0]["name"] == "仅有姓名"
    assert ev["attendees"][0]["email"] == "chair@example.com"
    assert ev["attendees"][0]["role"] == "CHAIR"


def test_invalid_and_empty_inputs():
    assert parse_ics(b"", "c1") == []
    assert parse_ics(b"\xef\xbb\xbf   ", "c1") == []
    with pytest.raises(IcsParseError):
        parse_ics(b"this is definitely not an ics file", "c1")
