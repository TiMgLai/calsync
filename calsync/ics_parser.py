"""Extract normalized calendar events from iCalendar (RFC 5545) data.

Only metadata is extracted. Inline attachment payloads (BASE64/BINARY) are
never decoded or stored; only human-readable attachment file names are kept.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from urllib.parse import unquote, urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from icalendar import Calendar

ROOM_PROPERTIES = ("X-MEETING-ROOM", "X-ROOM", "X-CONFERENCE-ROOM", "X-MEETINGROOM")
CHECKIN_REQUIRED_PROPERTIES = (
    "X-CHECKIN-REQUIRED",
    "X-CHECK-IN-REQUIRED",
    "X-REQUIRES-CHECKIN",
    "X-REQUIRE-CHECKIN",
)
CHECKIN_TIME_PROPERTIES = ("X-CHECKIN-TIME", "X-CHECK-IN-TIME")

_TRUE_VALUES = {"true", "1", "yes", "y", "t", "是", "需要", "required"}
_FALSE_VALUES = {"false", "0", "no", "n", "f", "否", "不需要", "none"}
_CONTROL_RE = re.compile(r"[\r\n\t\x00-\x08\x0b\x0c\x0e-\x1f]")


class IcsParseError(ValueError):
    """Raised when a file is not parseable iCalendar data."""


# --------------------------------------------------------------------- helpers
def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, list):
        return ", ".join(_as_text(v) for v in value)
    return str(value)


def _first_value(event: Any, key: str) -> Any:
    value = event.get(key)
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _prop_text(event: Any, key: str) -> str | None:
    value = _first_value(event, key)
    if value is None:
        return None
    text = _as_text(value).strip()
    return text or None


def _param_text(params: Any, key: str) -> str:
    try:
        value = params.get(key)
    except AttributeError:
        return ""
    if value is None:
        return ""
    if isinstance(value, list):
        value = value[0] if value else ""
    return _as_text(value).strip()


def _format_temporal(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.isoformat(timespec="seconds")
    text = _as_text(value).strip()
    return text or None


def _temporal(event: Any, key: str) -> Any:
    prop = _first_value(event, key)
    if prop is None:
        return None
    dt = getattr(prop, "dt", None)
    if dt is not None:
        return dt
    try:
        return event.decoded(key)
    except Exception:  # noqa: BLE001
        return None


def _parse_checkin_time(prop: Any) -> str | None:
    if prop is None:
        return None
    raw = _as_text(prop).strip()
    if not raw:
        return None
    params = getattr(prop, "params", {}) or {}
    tzid = _param_text(params, "TZID")

    # ISO 8601 first (e.g. 2026-12-29T09:45:00+08:00 or with a space).
    if "-" in raw or ":" in raw:
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if tzid and parsed.tzinfo is None:
                try:
                    parsed = parsed.replace(tzinfo=ZoneInfo(tzid))
                except ZoneInfoNotFoundError:
                    pass
            return parsed.isoformat(timespec="seconds")
        except ValueError:
            pass

    # Compact RFC 5545 forms: 20261229T094500[Z], 20261229T0945, 20261229.
    utc = raw.endswith("Z")
    compact = raw[:-1] if utc else raw
    for fmt, has_time in (
        ("%Y%m%dT%H%M%S", True),
        ("%Y%m%dT%H%M", True),
        ("%Y%m%d", False),
    ):
        try:
            parsed_dt = datetime.strptime(compact, fmt)
        except ValueError:
            continue
        if not has_time:
            return parsed_dt.date().isoformat()
        if utc:
            return parsed_dt.replace(tzinfo=timezone.utc).isoformat(timespec="seconds")
        if tzid:
            try:
                parsed_dt = parsed_dt.replace(tzinfo=ZoneInfo(tzid))
            except ZoneInfoNotFoundError:
                pass
        return parsed_dt.isoformat(timespec="seconds")

    # Unknown but non-empty value: preserve it verbatim rather than dropping it.
    return raw


def _parse_boolish(prop: Any) -> bool | None:
    if prop is None:
        return None
    text = _as_text(prop).strip().lower()
    if not text:
        return None
    if text in _TRUE_VALUES:
        return True
    if text in _FALSE_VALUES:
        return False
    return None


def _cal_address(prop: Any) -> dict[str, str]:
    params = getattr(prop, "params", {}) or {}
    raw = _as_text(prop).strip()
    email = raw
    if raw.lower().startswith("mailto:"):
        email = raw[7:].strip()
    name = _param_text(params, "CN") or _param_text(params, "EMAIL")
    if name == email:
        name = ""
    display = f"{name} <{email}>" if name and email else (name or email)
    return {"name": name, "email": email, "display": display}


def _attachment_name(prop: Any, index: int) -> str:
    params = getattr(prop, "params", {}) or {}
    for key in ("FILENAME", "X-FILENAME", "NAME"):
        name = _param_text(params, key)
        if name:
            return _CONTROL_RE.sub(" ", name).strip()

    # Inline payloads must never be interpreted as a name or decoded.
    value_type = _param_text(params, "VALUE").upper()
    encoding = _param_text(params, "ENCODING").upper()
    if value_type == "BINARY" or encoding in {"BASE64", "B"}:
        return f"未命名附件-{index}"

    uri = _as_text(prop).strip()
    if not uri or uri.lower().startswith("data:") or len(uri) > 2048:
        return f"未命名附件-{index}"
    try:
        parsed = urlparse(uri)
        path = unquote(parsed.path) if parsed.scheme else unquote(uri)
    except ValueError:
        path = unquote(uri)
    name = path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1].strip()
    name = _CONTROL_RE.sub(" ", name).strip()
    return name or f"未命名附件-{index}"


def _sanitize_param_quotes(line: str) -> str:
    """Make raw double quotes inside quoted parameter values parseable.

    RFC 5545 forbids an unescaped ``"`` inside a quoted-string parameter value
    and RFC 6868 encodes it as ``^'``. Some clients still emit raw quotes (for
    example ``FILENAME="报价单（含"引号"）.pdf"``), which makes strict parsers
    drop the whole property. Such inner quotes are rewritten to ``^'`` so the
    property survives parsing; the closing quote is the one followed by ``;``,
    ``:`` or the end of the line.
    """
    if '"' not in line or ";" not in line:
        return line
    out: list[str] = []
    in_quotes = False
    n = len(line)
    for i, ch in enumerate(line):
        if ch == '"':
            if not in_quotes:
                in_quotes = True
                out.append(ch)
            else:
                nxt = line[i + 1] if i + 1 < n else ""
                if nxt in ("", ";", ":"):
                    in_quotes = False
                    out.append(ch)
                else:
                    out.append("^'")
        elif ch == ":" and not in_quotes:
            out.append(line[i:])
            break
        else:
            out.append(ch)
    return "".join(out)


def _normalize_content(data: bytes) -> bytes:
    """Unfold content lines and repair raw quotes in parameter values."""
    text = data.decode("utf-8", errors="surrogateescape")
    text = re.sub(r"\r?\n[ \t]", "", text)
    lines = [_sanitize_param_quotes(line) for line in re.split(r"\r?\n", text)]
    return "\r\n".join(lines).encode("utf-8", errors="surrogateescape")


def _event_id(calendar_id: str, uid: str, recurrence_id: str | None, ordinal: int) -> str:
    raw = f"{calendar_id}\x1f{uid}\x1f{recurrence_id or ''}"
    if ordinal:
        raw += f"\x1f{ordinal}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


# ------------------------------------------------------------------ main API
def parse_ics(data: bytes | str, calendar_id: str, source_file: str = "") -> list[dict[str, Any]]:
    """Parse one ``.ics`` resource into a list of normalized event dicts.

    Multiple VEVENT components (e.g. a recurring master plus RECURRENCE-ID
    overrides) are returned as separate records sharing the same ``uid``.
    """
    if isinstance(data, str):
        data = data.encode("utf-8")
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    if not data.strip():
        return []
    try:
        calendar = Calendar.from_ical(_normalize_content(data))
    except Exception as exc:  # noqa: BLE001 - icalendar raises many types
        raise IcsParseError(f"iCalendar 解析失败: {exc}") from exc

    events: list[dict[str, Any]] = []
    seen_keys: dict[str, int] = {}

    for component in calendar.walk("VEVENT"):
        uid = _as_text(_first_value(component, "UID")).strip()
        start_dt = _temporal(component, "DTSTART")
        end_dt = _temporal(component, "DTEND")
        if end_dt is None:
            duration = _temporal(component, "DURATION")
            if isinstance(duration, timedelta) and start_dt is not None:
                try:
                    end_dt = start_dt + duration
                except (TypeError, OverflowError):
                    end_dt = None
        start_s = _format_temporal(start_dt)
        end_s = _format_temporal(end_dt)
        rec_id_s = _format_temporal(_temporal(component, "RECURRENCE-ID"))

        rrule_prop = _first_value(component, "RRULE")
        rrule_s: str | None = None
        if rrule_prop is not None:
            try:
                rrule_s = _as_text(rrule_prop.to_ical()).strip() or None
            except Exception:  # noqa: BLE001
                rrule_s = _as_text(rrule_prop).strip() or None
        is_recurring = bool(
            rrule_prop is not None
            or component.get("RDATE") is not None
            or component.get("RECURRENCE-ID") is not None
        )

        # Organizer + attendees + rooms.
        organizer = None
        organizer_prop = _first_value(component, "ORGANIZER")
        if organizer_prop is not None:
            addr = _cal_address(organizer_prop)
            if addr["display"]:
                organizer = addr

        attendees: list[dict[str, str]] = []
        room_attendees: list[str] = []
        raw_attendees = component.get("ATTENDEE")
        if raw_attendees is None:
            raw_attendees = []
        elif not isinstance(raw_attendees, list):
            raw_attendees = [raw_attendees]
        for prop in raw_attendees:
            params = getattr(prop, "params", {}) or {}
            addr = _cal_address(prop)
            cutype = _param_text(params, "CUTYPE").upper()
            if cutype == "ROOM":
                room_name = addr["name"] or addr["email"]
                if room_name:
                    room_attendees.append(room_name)
                continue
            if not addr["display"]:
                continue
            attendees.append({
                "name": addr["name"],
                "email": addr["email"],
                "role": _param_text(params, "ROLE"),
                "status": _param_text(params, "PARTSTAT"),
                "type": cutype,
            })

        explicit_rooms: list[str] = []
        for key in ROOM_PROPERTIES:
            raw = component.get(key)
            values = raw if isinstance(raw, list) else ([raw] if raw is not None else [])
            for value in values:
                text = _as_text(value).strip()
                if text:
                    explicit_rooms.append(text)
        rooms = explicit_rooms or room_attendees
        # Deduplicate while preserving order.
        rooms = list(dict.fromkeys(rooms))
        meeting_room = "、".join(rooms) if rooms else None

        # Attachments: names only, never payload bytes.
        attachment_names: list[str] = []
        raw_attachments = component.get("ATTACH")
        if raw_attachments is None:
            raw_attachments = []
        elif not isinstance(raw_attachments, list):
            raw_attachments = [raw_attachments]
        for idx, prop in enumerate(raw_attachments, start=1):
            attachment_names.append(_attachment_name(prop, idx))

        checkin_required = None
        for key in CHECKIN_REQUIRED_PROPERTIES:
            prop = _first_value(component, key)
            if prop is not None:
                checkin_required = _parse_boolish(prop)
                break
        checkin_time = None
        for key in CHECKIN_TIME_PROPERTIES:
            prop = _first_value(component, key)
            if prop is not None:
                checkin_time = _parse_checkin_time(prop)
                break

        description = _as_text(_first_value(component, "DESCRIPTION"))
        if not description.strip():
            description = None

        base_key = f"{uid}\x1f{rec_id_s or ''}"
        ordinal = seen_keys.get(base_key, 0)
        seen_keys[base_key] = ordinal + 1

        events.append({
            "event_id": _event_id(calendar_id, uid, rec_id_s, ordinal),
            "calendar_id": calendar_id,
            "uid": uid,
            "recurrence_id": rec_id_s,
            "summary": _prop_text(component, "SUMMARY"),
            "start": start_s,
            "end": end_s,
            "is_recurring": is_recurring,
            "recurrence_rule": rrule_s,
            "organizer": organizer,
            "attendees": attendees,
            "meeting_room": meeting_room,
            "location": _prop_text(component, "LOCATION"),
            "checkin_required": checkin_required,
            "checkin_time": checkin_time,
            "description": description,
            "attachments": attachment_names,
            "source_file": source_file,
        })
    return events
