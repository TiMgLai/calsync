"""Configuration model and persistent store for CalSync."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


class ConfigError(RuntimeError):
    """Raised when configuration is invalid or cannot be loaded."""


def now_iso() -> str:
    """Local time with UTC offset, second precision (human-readable + sortable)."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _new_id() -> str:
    return uuid.uuid4().hex[:10]


def _validate_http_url(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return value
    if any(ch.isspace() or ord(ch) < 32 for ch in value):
        raise ValueError("URL 不能包含空白或控制字符")
    parsed = urlparse(value)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("必须是 http:// 或 https:// 开头的完整 URL")
    return value


def _check_id(value: str) -> str:
    if not _ID_RE.match(value or ""):
        raise ValueError("ID 只能包含字母、数字、下划线和连字符，长度 1-40")
    return value


class Account(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=_new_id)
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=1, max_length=2000)
    username: str = Field(default="", max_length=200)
    password_enc: str = Field(default="", repr=False)
    ca_cert: str = Field(default="", max_length=1000)
    enabled: bool = True
    created_at: str = Field(default_factory=now_iso)

    @field_validator("id")
    @classmethod
    def _v_id(cls, v: str) -> str:
        return _check_id(v)

    @field_validator("name")
    @classmethod
    def _v_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("账户名称不能为空")
        return v

    @field_validator("url")
    @classmethod
    def _v_url(cls, v: str) -> str:
        v = _validate_http_url(v)
        if not v:
            raise ValueError("CalDAV 服务器地址不能为空")
        return v

    @field_validator("username", "ca_cert")
    @classmethod
    def _v_text(cls, v: str) -> str:
        v = (v or "").strip()
        if any(ord(ch) < 32 for ch in v):
            raise ValueError("不能包含控制字符")
        return v


class Calendar(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=_new_id)
    account_id: str
    name: str = Field(min_length=1, max_length=80)
    remote_url: str = Field(default="", max_length=2000)
    color: str = "#2f7d6d"
    enabled: bool = True
    created_at: str = Field(default_factory=now_iso)

    @field_validator("id")
    @classmethod
    def _v_id(cls, v: str) -> str:
        return _check_id(v)

    @field_validator("name")
    @classmethod
    def _v_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("日历名称不能为空")
        return v

    @field_validator("remote_url")
    @classmethod
    def _v_remote(cls, v: str) -> str:
        return _validate_http_url(v)

    @field_validator("color")
    @classmethod
    def _v_color(cls, v: str) -> str:
        if not _COLOR_RE.match(v or ""):
            raise ValueError("颜色必须是 #RRGGBB 格式")
        return v.lower()


class SyncSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    auto_sync: bool = True
    interval_minutes: int = Field(default=15, ge=1, le=10080)


class StorageSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    local_sync_dir: str = "sync"
    backup_dir: str = "backups"

    @field_validator("local_sync_dir", "backup_dir")
    @classmethod
    def _v_path(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("目录不能为空")
        if any(ord(ch) < 32 for ch in v):
            raise ValueError("目录不能包含控制字符或换行")
        if len(v) > 500:
            raise ValueError("目录路径过长")
        return v


class BackupSchedule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    frequency: Literal["interval", "daily", "weekly"] = "daily"
    interval_minutes: int = Field(default=720, ge=1, le=525600)
    time: str = "02:00"
    weekday: int = Field(default=0, ge=0, le=6)  # 0 = Monday

    @field_validator("time")
    @classmethod
    def _v_time(cls, v: str) -> str:
        if not _TIME_RE.match(v or ""):
            raise ValueError("时间必须是 HH:MM（24 小时制）")
        return v


class RetentionPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keep_last: int = Field(default=30, ge=1, le=10000)
    max_age_days: int = Field(default=90, ge=0, le=3650)  # 0 = no age limit


class AppSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sync: SyncSettings = Field(default_factory=SyncSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    backup_schedule: BackupSchedule = Field(default_factory=BackupSchedule)
    retention: RetentionPolicy = Field(default_factory=RetentionPolicy)


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    accounts: list[Account] = Field(default_factory=list)
    calendars: list[Calendar] = Field(default_factory=list)
    sync: SyncSettings = Field(default_factory=SyncSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    backup_schedule: BackupSchedule = Field(default_factory=BackupSchedule)
    retention: RetentionPolicy = Field(default_factory=RetentionPolicy)

    @model_validator(mode="after")
    def _v_relations(self) -> "AppConfig":
        account_ids = [a.id for a in self.accounts]
        if len(account_ids) != len(set(account_ids)):
            raise ValueError("账户 ID 重复")
        calendar_ids = [c.id for c in self.calendars]
        if len(calendar_ids) != len(set(calendar_ids)):
            raise ValueError("日历 ID 重复")
        known = set(account_ids)
        for cal in self.calendars:
            if cal.account_id not in known:
                raise ValueError(f"日历“{cal.name}”引用了不存在的账户 {cal.account_id}")
        return self

    def account(self, account_id: str) -> Account | None:
        return next((a for a in self.accounts if a.id == account_id), None)

    def calendar(self, calendar_id: str) -> Calendar | None:
        return next((c for c in self.calendars if c.id == calendar_id), None)

    def settings(self) -> AppSettings:
        return AppSettings(
            sync=self.sync,
            storage=self.storage,
            backup_schedule=self.backup_schedule,
            retention=self.retention,
        )


class AccountInput(BaseModel):
    """Payload accepted by the API for account creation/update."""

    model_config = ConfigDict(extra="forbid")

    name: str
    url: str
    username: str = ""
    password: str | None = None  # None/omitted on update = keep existing
    ca_cert: str = ""
    enabled: bool = True


class CalendarInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: str
    name: str
    remote_url: str = ""
    color: str = "#2f7d6d"
    enabled: bool = True


class ConfigStore:
    """Thread-safe JSON configuration store with atomic writes."""

    def __init__(self, data_dir: str | os.PathLike[str]):
        self.data_dir = Path(data_dir).expanduser().resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / "config.json"
        self._lock = threading.RLock()
        self._config = self._load_or_create()

    # ------------------------------------------------------------------ load
    def _load_or_create(self) -> AppConfig:
        if not self.path.exists():
            cfg = AppConfig()
            self._write(cfg)
            return cfg
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8-sig"))
            return AppConfig.model_validate(raw)
        except Exception as exc:  # noqa: BLE001
            raise ConfigError(f"配置文件 {self.path} 无法解析: {exc}") from exc

    def _write(self, cfg: AppConfig) -> None:
        payload = json.dumps(cfg.model_dump(), ensure_ascii=False, indent=2) + "\n"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".config-", suffix=".tmp", dir=self.data_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    # ------------------------------------------------------------------- api
    def get(self) -> AppConfig:
        with self._lock:
            return self._config.model_copy(deep=True)

    def update(self, mutator) -> AppConfig:
        """Apply ``mutator(cfg)`` atomically; discard changes if it raises."""
        with self._lock:
            cfg = self._config.model_copy(deep=True)
            result = mutator(cfg)
            candidate = result if isinstance(result, AppConfig) else cfg
            validated = AppConfig.model_validate(candidate.model_dump())
            self._write(validated)
            self._config = validated
            return validated.model_copy(deep=True)

    def get_account(self, account_id: str) -> Account | None:
        return self.get().account(account_id)

    # ---------------------------------------------------------------- paths
    def resolve_path(self, value: str) -> Path:
        expanded = os.path.expandvars(os.path.expanduser(value))
        path = Path(expanded)
        if not path.is_absolute():
            path = self.data_dir / path
        return path.resolve()

    @property
    def local_sync_dir(self) -> Path:
        return self.resolve_path(self.get().storage.local_sync_dir)

    @property
    def backup_dir(self) -> Path:
        return self.resolve_path(self.get().storage.backup_dir)

    def calendar_dir(self, calendar_id: str) -> Path:
        return self.local_sync_dir / calendar_id

    def vdirsyncer_dir(self) -> Path:
        return self.data_dir / "vdirsyncer"

    def vdirsyncer_config_path(self) -> Path:
        return self.vdirsyncer_dir() / "config"

    def vdirsyncer_status_dir(self) -> Path:
        return self.vdirsyncer_dir() / "status"


def validate_storage_paths(cfg: AppConfig, data_dir: Path) -> tuple[Path, Path]:
    """Resolve and validate local/backup directories; they must not overlap."""
    def _resolve(value: str) -> Path:
        expanded = os.path.expandvars(os.path.expanduser(value))
        p = Path(expanded)
        if not p.is_absolute():
            p = data_dir / p
        return p.resolve()

    local = _resolve(cfg.storage.local_sync_dir)
    backup = _resolve(cfg.storage.backup_dir)
    try:
        common = Path(os.path.commonpath([str(local), str(backup)]))
    except ValueError:  # different drives on Windows
        return local, backup
    if common == local or common == backup:
        raise ValueError("本地同步目录与备份目录不能相同，也不能互相包含")
    return local, backup
