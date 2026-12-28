"""Index raw ``.ics`` files from a calendar's local directory into SQLite."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .config import ConfigStore
from .db import Database
from .ics_parser import IcsParseError, parse_ics
from .logstore import LogStore


def index_calendar(
    store: ConfigStore, db: Database, logs: LogStore, calendar_id: str
) -> dict[str, int]:
    """Re-scan one calendar directory. Files that fail to parse are reported
    and skipped without discarding events from other files."""
    directory = store.calendar_dir(calendar_id)
    events: list[dict[str, Any]] = []
    parse_errors = 0
    files = 0
    if directory.is_dir():
        for path in sorted(directory.iterdir(), key=lambda p: p.name.lower()):
            if not path.is_file() or path.name.startswith("."):
                continue
            if path.suffix.lower() != ".ics":
                continue
            files += 1
            try:
                events.extend(parse_ics(path.read_bytes(), calendar_id, path.name))
            except (IcsParseError, OSError) as exc:
                parse_errors += 1
                logs.warning(
                    "index",
                    f"日历文件解析失败：{calendar_id}/{path.name}",
                    str(exc),
                )
    count = db.replace_calendar_events(calendar_id, events)
    if parse_errors:
        logs.warning(
            "index",
            f"日历 {calendar_id} 索引完成，但有 {parse_errors} 个文件解析失败",
            f"成功索引 {count} 条日程，来源文件 {files} 个",
        )
    return {"events": count, "parse_errors": parse_errors, "files": files}
