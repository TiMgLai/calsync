"""Operational log store: SQLite for the web UI + rotating UTF-8 text file."""

from __future__ import annotations

import logging
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from .db import Database

_LEVELS = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}
_MAX_DETAIL = 20000


class LogStore:
    def __init__(self, db: Database, log_dir: str | Path, keep_rows: int = 5000):
        self.db = db
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.keep_rows = keep_rows
        self._counter = 0
        self._lock = threading.Lock()
        self.logger = logging.getLogger(f"calsync.ops.{id(self)}")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False
        handler = RotatingFileHandler(
            self.log_dir / "calsync.log", maxBytes=2 * 1024 * 1024,
            backupCount=3, encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        self.logger.addHandler(handler)

    def log(self, level: str, source: str, message: str, detail: Any = None) -> None:
        level = level.upper() if level.upper() in _LEVELS else "INFO"
        message = str(message)
        if detail is not None and not isinstance(detail, str):
            detail = str(detail)
        if detail is not None and len(detail) > _MAX_DETAIL:
            detail = detail[:_MAX_DETAIL] + "\n…（已截断）"
        try:
            self.db.add_log(level, source, message, detail)
        except Exception:  # noqa: BLE001 - logging must never break operations
            pass
        suffix = f" | {detail}" if detail else ""
        self.logger.log(_LEVELS[level], "[%s] %s%s", source, message, suffix)
        with self._lock:
            self._counter += 1
            if self._counter % 100 == 0:
                try:
                    self.db.prune_logs(self.keep_rows)
                except Exception:  # noqa: BLE001
                    pass

    def debug(self, source: str, message: str, detail: Any = None) -> None:
        self.log("DEBUG", source, message, detail)

    def info(self, source: str, message: str, detail: Any = None) -> None:
        self.log("INFO", source, message, detail)

    def warning(self, source: str, message: str, detail: Any = None) -> None:
        self.log("WARNING", source, message, detail)

    def error(self, source: str, message: str, detail: Any = None) -> None:
        self.log("ERROR", source, message, detail)

    def query(self, **kwargs: Any) -> tuple[list[dict[str, Any]], int]:
        return self.db.query_logs(**kwargs)

    def clear(self) -> None:
        self.db.clear_logs()
        self.info("system", "日志已清空")
