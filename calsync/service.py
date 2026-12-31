"""Application facade used by the HTTP API, scheduler and Windows service."""

from __future__ import annotations

import platform
import threading
import time
import traceback
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from . import APP_NAME, __version__
from .backup_service import BACKUP_RE, BackupEngine
from .caldav_probe import discover_remote_calendars, test_connection
from .config import (
    Account,
    AccountInput,
    AppConfig,
    AppSettings,
    Calendar,
    CalendarInput,
    ConfigStore,
    now_iso,
    validate_storage_paths,
)
from .db import Database
from .errors import AccountTestError, OperationBusy, OperationError
from .logstore import LogStore
from .scheduler import SchedulerService, local_now
from .secret_store import protect_secret, protection_kind
from .sync_service import SyncEngine
from .vdirsyncer_config import remote_url_for


def _pkg_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "unknown"


class AppService:
    def __init__(self, data_dir: str | Path, startup_delay_seconds: int = 3):
        self.data_dir = Path(data_dir).expanduser().resolve()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.store = ConfigStore(self.data_dir)
        self.db = Database(self.data_dir / "state.db")
        self.logs = LogStore(self.db, self.data_dir / "logs")
        self.lock = threading.Lock()
        self.sync_engine = SyncEngine(self.store, self.db, self.logs, self.lock)
        self.backup_engine = BackupEngine(self.store, self.db, self.logs, self.lock)

        self._state_lock = threading.RLock()
        self._sync_running = False
        self._sync_phase: str | None = None
        self._sync_trigger: str | None = None
        self._backup_running = False
        self._backup_phase: str | None = None
        self._backup_trigger: str | None = None
        self._last_sync_result: dict | None = None
        self._last_backup_result: dict | None = None
        self._started_at = now_iso()
        self._started_monotonic = time.monotonic()
        self._started = False

        self.scheduler = SchedulerService(self, startup_delay_seconds=startup_delay_seconds)
        self._vdirsyncer_version = _pkg_version("vdirsyncer")

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self.scheduler.start()
        self.logs.info(
            "system",
            f"{APP_NAME} 服务已启动",
            f"版本 {__version__}，vdirsyncer {self._vdirsyncer_version}，"
            f"数据目录 {self.data_dir}，凭据保护 {protection_kind()}",
        )

    def shutdown(self) -> None:
        if not self._started:
            return
        self.scheduler.stop()
        self._started = False
        self.logs.info("system", f"{APP_NAME} 服务正在停止")

    # ------------------------------------------------------------- config IO
    def has_enabled_calendars(self) -> bool:
        cfg = self.store.get()
        for cal in cfg.calendars:
            if not cal.enabled:
                continue
            acc = cfg.account(cal.account_id)
            if acc is not None and acc.enabled:
                return True
        return False

    def ensure_idle(self) -> None:
        with self._state_lock:
            if self._sync_running or self._backup_running:
                raise OperationBusy("同步或备份任务正在运行，请等待完成后再修改配置")

    def _public_account(self, acc: Account) -> dict[str, Any]:
        data = acc.model_dump(exclude={"password_enc"})
        data["has_password"] = bool(acc.password_enc)
        data["ca_cert_resolved"] = (
            str(self.store.resolve_path(acc.ca_cert)) if acc.ca_cert else ""
        )
        return data

    def _public_calendar(self, cal: Calendar, cfg: AppConfig) -> dict[str, Any]:
        acc = cfg.account(cal.account_id)
        return {
            "id": cal.id,
            "account_id": cal.account_id,
            "account_name": acc.name if acc else "（账户已删除）",
            "name": cal.name,
            "remote_url": cal.remote_url,
            "effective_url": remote_url_for(acc, cal) if acc else "",
            "color": cal.color,
            "enabled": cal.enabled,
            "created_at": cal.created_at,
            "local_dir": str(self.store.calendar_dir(cal.id)),
        }

    def get_config_public(self) -> dict[str, Any]:
        cfg = self.store.get()
        local, backup = validate_storage_paths(cfg, self.store.data_dir)
        return {
            "accounts": [self._public_account(a) for a in cfg.accounts],
            "calendars": [self._public_calendar(c, cfg) for c in cfg.calendars],
            "sync": cfg.sync.model_dump(),
            "storage": {
                "local_sync_dir": cfg.storage.local_sync_dir,
                "backup_dir": cfg.storage.backup_dir,
                "local_sync_dir_resolved": str(local),
                "backup_dir_resolved": str(backup),
            },
            "backup_schedule": cfg.backup_schedule.model_dump(),
            "retention": cfg.retention.model_dump(),
        }

    # --------------------------------------------------------------- accounts
    def _validate_ca_cert(self, ca_cert: str) -> str:
        ca_cert = (ca_cert or "").strip()
        if not ca_cert:
            return ""
        resolved = self.store.resolve_path(ca_cert)
        if not resolved.is_file():
            raise ValueError(f"CA 证书文件不存在：{resolved}")
        return ca_cert

    def add_account(self, data: AccountInput) -> dict[str, Any]:
        self.ensure_idle()
        acc = Account(
            name=data.name,
            url=data.url,
            username=data.username,
            password_enc=protect_secret(data.password) if data.password else "",
            ca_cert=self._validate_ca_cert(data.ca_cert),
            enabled=data.enabled,
        )

        def mutate(cfg: AppConfig) -> None:
            cfg.accounts.append(acc)

        self.store.update(mutate)
        self.logs.info("config", f"已添加账户：{acc.name}", f"服务器 {acc.url}，用户名 {acc.username or '（空）'}")
        return self._public_account(acc)

    def update_account(self, account_id: str, data: AccountInput) -> dict[str, Any]:
        self.ensure_idle()
        cfg = self.store.get()
        if cfg.account(account_id) is None:
            raise KeyError("账户不存在")
        updates: dict[str, Any] = {
            "name": data.name,
            "url": data.url,
            "username": data.username,
            "ca_cert": self._validate_ca_cert(data.ca_cert),
            "enabled": data.enabled,
        }
        if data.password is not None:
            # Empty string explicitly clears the password (no-auth server).
            updates["password_enc"] = protect_secret(data.password) if data.password else ""

        def mutate(c: AppConfig) -> None:
            for i, acc in enumerate(c.accounts):
                if acc.id == account_id:
                    c.accounts[i] = Account.model_validate({**acc.model_dump(), **updates})
                    return
            raise KeyError("账户不存在")

        new_cfg = self.store.update(mutate)
        acc = new_cfg.account(account_id)
        self.scheduler.reschedule()
        self.logs.info("config", f"已更新账户：{acc.name}")
        return self._public_account(acc)

    def delete_account(self, account_id: str) -> None:
        self.ensure_idle()
        cfg = self.store.get()
        acc = cfg.account(account_id)
        if acc is None:
            raise KeyError("账户不存在")
        refs = [c for c in cfg.calendars if c.account_id == account_id]
        if refs:
            raise ValueError(f"该账户下仍有 {len(refs)} 个日历，请先删除这些日历")
        self.store.update(lambda c: setattr(c, "accounts", [a for a in c.accounts if a.id != account_id]))
        self.scheduler.reschedule()
        self.logs.info("config", f"已删除账户：{acc.name}")

    def test_account(self, account_id: str) -> dict[str, Any]:
        acc = self.store.get_account(account_id)
        if acc is None:
            raise KeyError("账户不存在")
        ca = str(self.store.resolve_path(acc.ca_cert)) if acc.ca_cert else None
        result = test_connection(acc, ca)
        if result["ok"]:
            self.logs.info("caldav", f"账户连接测试成功：{acc.name}", f"{result['message']}，耗时 {result['latency_ms']} ms")
        else:
            self.logs.warning("caldav", f"账户连接测试失败：{acc.name}", result["message"])
        return result

    def discover_calendars(self, account_id: str) -> list[dict[str, Any]]:
        acc = self.store.get_account(account_id)
        if acc is None:
            raise KeyError("账户不存在")
        ca = str(self.store.resolve_path(acc.ca_cert)) if acc.ca_cert else None
        try:
            calendars = discover_remote_calendars(acc, ca)
        except AccountTestError as exc:
            self.logs.warning("caldav", f"读取远端日历失败：{acc.name}", str(exc))
            raise
        self.logs.info("caldav", f"已读取账户 {acc.name} 的远端日历", f"发现 {len(calendars)} 个日历")
        return calendars

    # -------------------------------------------------------------- calendars
    def _require_account(self, cfg: AppConfig, account_id: str) -> Account:
        acc = cfg.account(account_id)
        if acc is None:
            raise ValueError("所选账户不存在")
        return acc

    def add_calendar(self, data: CalendarInput) -> dict[str, Any]:
        self.ensure_idle()
        cfg = self.store.get()
        self._require_account(cfg, data.account_id)
        cal = Calendar.model_validate(data.model_dump())

        def mutate(c: AppConfig) -> None:
            c.calendars.append(cal)

        new_cfg = self.store.update(mutate)
        self.scheduler.reschedule()
        self.logs.info("config", f"已添加日历：{cal.name}", f"远端 {remote_url_for(new_cfg.account(cal.account_id), cal)}")
        return self._public_calendar(cal, new_cfg)

    def update_calendar(self, calendar_id: str, data: CalendarInput) -> dict[str, Any]:
        self.ensure_idle()
        cfg = self.store.get()
        if cfg.calendar(calendar_id) is None:
            raise KeyError("日历不存在")
        self._require_account(cfg, data.account_id)
        new_cal = Calendar.model_validate({**data.model_dump(), "id": calendar_id})

        def mutate(c: AppConfig) -> None:
            for i, cal in enumerate(c.calendars):
                if cal.id == calendar_id:
                    # Preserve original creation time.
                    c.calendars[i] = Calendar.model_validate({
                        **new_cal.model_dump(),
                        "created_at": cal.created_at,
                    })
                    return
            raise KeyError("日历不存在")

        new_cfg = self.store.update(mutate)
        self.scheduler.reschedule()
        self.logs.info("config", f"已更新日历：{new_cal.name}")
        return self._public_calendar(new_cal, new_cfg)

    def delete_calendar(self, calendar_id: str) -> None:
        self.ensure_idle()
        cfg = self.store.get()
        cal = cfg.calendar(calendar_id)
        if cal is None:
            raise KeyError("日历不存在")
        self.store.update(lambda c: setattr(c, "calendars", [x for x in c.calendars if x.id != calendar_id]))
        self.db.delete_calendar_state(calendar_id)
        self.scheduler.reschedule()
        self.logs.info(
            "config",
            f"已删除日历：{cal.name}",
            f"已移除配置与索引；本地 .ics 文件保留在 {self.store.calendar_dir(calendar_id)}",
        )

    # --------------------------------------------------------------- settings
    def update_settings(self, settings: AppSettings) -> dict[str, Any]:
        self.ensure_idle()
        candidate = self.store.get()
        candidate.sync = settings.sync
        candidate.storage = settings.storage
        candidate.backup_schedule = settings.backup_schedule
        candidate.retention = settings.retention
        local, backup = validate_storage_paths(candidate, self.store.data_dir)
        for label, directory in (("本地同步目录", local), ("备份目录", backup)):
            try:
                directory.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise ValueError(f"{label}无法创建：{directory}（{exc}）") from exc

        def mutate(cfg: AppConfig) -> None:
            cfg.sync = settings.sync
            cfg.storage = settings.storage
            cfg.backup_schedule = settings.backup_schedule
            cfg.retention = settings.retention

        self.store.update(mutate)
        self.scheduler.reschedule()
        self.logs.info(
            "config",
            "运行设置已更新",
            f"同步周期 {settings.sync.interval_minutes} 分钟，"
            f"自动同步 {'开启' if settings.sync.auto_sync else '关闭'}，"
            f"本地目录 {local}，备份目录 {backup}，"
            f"备份计划 {settings.backup_schedule.model_dump_json()}，"
            f"保留策略 {settings.retention.model_dump_json()}",
        )
        return self.get_config_public()

    # ------------------------------------------------------------ sync/backup
    def _begin_sync(self, trigger: str) -> None:
        if not self.has_enabled_calendars():
            raise OperationError("没有已启用的日历，请先在“日历”页面添加并启用日历")
        with self._state_lock:
            if self._sync_running or self._backup_running:
                raise OperationBusy("已有同步或备份任务正在运行，请稍后再试")
            self._sync_running = True
            self._sync_phase = "准备同步"
            self._sync_trigger = trigger

    def _finish_sync(self) -> None:
        with self._state_lock:
            self._sync_running = False
            self._sync_phase = None
            self._sync_trigger = None
        self.scheduler.reschedule()

    def _begin_backup(self, trigger: str) -> None:
        if not self.has_enabled_calendars():
            raise OperationError("没有已启用的日历，无法生成备份")
        with self._state_lock:
            if self._sync_running or self._backup_running:
                raise OperationBusy("已有同步或备份任务正在运行，请稍后再试")
            self._backup_running = True
            self._backup_phase = "准备备份"
            self._backup_trigger = trigger

    def _finish_backup(self) -> None:
        with self._state_lock:
            self._backup_running = False
            self._backup_phase = None
            self._backup_trigger = None
        self.scheduler.reschedule()

    def _on_sync_progress(self, text: str | None) -> None:
        if text is None:
            return
        with self._state_lock:
            if self._sync_running:
                self._sync_phase = text

    def _on_backup_progress(self, text: str | None) -> None:
        if text is None:
            return
        with self._state_lock:
            if self._backup_running:
                self._backup_phase = text

    def start_sync(self, trigger: str = "manual") -> bool:
        self._begin_sync(trigger)
        threading.Thread(
            target=self._sync_worker, args=(trigger,), name="calsync-sync", daemon=True
        ).start()
        return True

    def _sync_worker(self, trigger: str) -> None:
        try:
            result = self.sync_engine.run(trigger, on_progress=self._on_sync_progress)
            with self._state_lock:
                self._last_sync_result = result
        except OperationBusy as exc:
            self.logs.warning("sync", f"同步未执行：{exc}")
        except OperationError as exc:
            self.logs.warning("sync", f"同步未执行：{exc}")
        except Exception:  # noqa: BLE001
            self.logs.error("sync", "同步任务异常终止", traceback.format_exc())
        finally:
            self._finish_sync()

    def sync_now(self, trigger: str = "manual") -> dict[str, Any]:
        self._begin_sync(trigger)
        try:
            result = self.sync_engine.run(trigger, on_progress=self._on_sync_progress)
            with self._state_lock:
                self._last_sync_result = result
            return result
        finally:
            self._finish_sync()

    def start_backup(self, trigger: str = "manual") -> bool:
        self._begin_backup(trigger)
        threading.Thread(
            target=self._backup_worker, args=(trigger,), name="calsync-backup", daemon=True
        ).start()
        return True

    def _backup_worker(self, trigger: str) -> None:
        try:
            result = self.backup_engine.run(trigger, on_progress=self._on_backup_progress)
            with self._state_lock:
                self._last_backup_result = result
        except OperationBusy as exc:
            self.logs.warning("backup", f"备份未执行：{exc}")
        except OperationError as exc:
            self.logs.warning("backup", f"备份未执行：{exc}")
        except Exception:  # noqa: BLE001
            self.logs.error("backup", "备份任务异常终止", traceback.format_exc())
        finally:
            self._finish_backup()

    def backup_now(self, trigger: str = "manual") -> dict[str, Any]:
        self._begin_backup(trigger)
        try:
            result = self.backup_engine.run(trigger, on_progress=self._on_backup_progress)
            with self._state_lock:
                self._last_backup_result = result
            return result
        finally:
            self._finish_backup()

    # ---------------------------------------------------------------- backups
    def list_backups(self) -> list[dict[str, Any]]:
        rows = self.db.reconcile_backups(self.store.backup_dir)
        labels = {"manual": "手动", "auto": "自动", "startup": "启动补跑"}
        for row in rows:
            row["trigger_label"] = labels.get(row["trigger"], row["trigger"])
        return rows

    def get_backup_file(self, backup_id: int) -> tuple[Path, dict[str, Any]]:
        row = self.db.get_backup(backup_id)
        if row is None:
            raise KeyError("备份不存在")
        if not BACKUP_RE.match(row["filename"]):
            raise KeyError("备份文件名不合法")
        path = self.store.backup_dir / row["filename"]
        if not path.is_file():
            self.db.delete_backup(backup_id)
            raise FileNotFoundError("备份文件已不存在")
        return path, row

    def delete_backup(self, backup_id: int) -> None:
        self.ensure_idle()
        row = self.db.get_backup(backup_id)
        if row is None:
            raise KeyError("备份不存在")
        path = self.store.backup_dir / row["filename"]
        if BACKUP_RE.match(row["filename"]) and path.exists():
            path.unlink()
        self.db.delete_backup(backup_id)
        self.logs.info("backup", f"已删除备份：{row['filename']}")
        remaining = self.db.reconcile_backups(self.store.backup_dir)
        if remaining:
            newest = remaining[0]
            self.db.set_meta_many({
                "last_backup_at": newest["created_at"],
                "last_backup_status": "success",
                "last_backup_error": None,
                "last_backup_file": newest["filename"],
                "last_backup_id": newest["id"],
            })
        else:
            self.db.set_meta_many({
                "last_backup_at": None,
                "last_backup_status": "never",
                "last_backup_error": None,
                "last_backup_file": None,
                "last_backup_id": None,
            })
        self.scheduler.reschedule()

    # ----------------------------------------------------------------- events
    @staticmethod
    def _check_date(value: str, label: str) -> str:
        from datetime import date as _date

        try:
            _date.fromisoformat(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label}格式应为 YYYY-MM-DD") from None
        return value

    def _calendar_ids_for(self, cfg: AppConfig, calendar_id: str | None) -> list[str] | None:
        if not calendar_id:
            return None
        if cfg.calendar(calendar_id) is None:
            raise KeyError("日历不存在")
        return [calendar_id]

    def query_events(
        self,
        calendar_id: str | None = None,
        search: str | None = None,
        recurring: bool | None = None,
        limit: int = 100,
        offset: int = 0,
        date: str | None = None,
        order: str = "desc",
    ) -> dict[str, Any]:
        if order not in ("asc", "desc"):
            raise ValueError("排序方向仅支持 asc（升序）或 desc（降序）")
        if date:
            self._check_date(date, "日期")
        cfg = self.store.get()
        cal_ids = self._calendar_ids_for(cfg, calendar_id)
        events, total = self.db.list_events(
            cal_ids, search, recurring, limit, offset, date=date, order=order
        )
        cmap = {c.id: c for c in cfg.calendars}
        for ev in events:
            cal = cmap.get(ev["calendar_id"])
            ev["calendar_name"] = cal.name if cal else "已删除的日历"
            ev["calendar_color"] = cal.color if cal else "#94a3b8"
        return {"items": events, "total": total, "limit": limit, "offset": offset, "order": order}

    def event_days(
        self,
        calendar_id: str | None = None,
        search: str | None = None,
        recurring: bool | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> dict[str, Any]:
        """Per-day event counts for the calendar heatmap."""
        if date_from:
            self._check_date(date_from, "起始日期")
        if date_to:
            self._check_date(date_to, "结束日期")
        if date_from and date_to and date_from > date_to:
            raise ValueError("起始日期不能晚于结束日期")
        cfg = self.store.get()
        cal_ids = self._calendar_ids_for(cfg, calendar_id)
        days = self.db.day_counts(cal_ids, search, recurring, date_from, date_to)
        return {
            "items": days,
            "total": sum(d["count"] for d in days),
            "start": date_from,
            "end": date_to,
        }

    # ----------------------------------------------------------------- status
    def status(self) -> dict[str, Any]:
        cfg = self.store.get()
        meta = self.db.get_all_meta()
        states = self.db.list_calendar_states()
        enabled_ids = [
            cal.id for cal in cfg.calendars
            if cal.enabled and (acc := cfg.account(cal.account_id)) is not None and acc.enabled
        ]
        enabled_stats = self.db.stats(enabled_ids)
        backups = self.db.reconcile_backups(self.store.backup_dir)
        next_sync, next_backup = self.scheduler.next_times()
        with self._state_lock:
            sync_running = self._sync_running
            sync_phase = self._sync_phase
            sync_trigger = self._sync_trigger
            backup_running = self._backup_running
            backup_phase = self._backup_phase
            backup_trigger = self._backup_trigger

        calendars: list[dict[str, Any]] = []
        for cal in cfg.calendars:
            acc = cfg.account(cal.account_id)
            st = states.get(cal.id) or {
                "last_attempt_at": None, "last_sync_at": None, "last_success_at": None,
                "last_status": "never", "last_error": None, "duration_ms": None,
                "event_count": 0, "parse_errors": 0,
            }
            calendars.append({
                "id": cal.id,
                "name": cal.name,
                "color": cal.color,
                "enabled": cal.enabled,
                "account_id": cal.account_id,
                "account_name": acc.name if acc else "（账户已删除）",
                "account_enabled": bool(acc and acc.enabled),
                "effective_url": remote_url_for(acc, cal) if acc else "",
                "local_dir": str(self.store.calendar_dir(cal.id)),
                "last_attempt_at": st.get("last_attempt_at"),
                "last_sync_at": st.get("last_sync_at"),
                "last_success_at": st.get("last_success_at"),
                "last_status": st.get("last_status") or "never",
                "last_error": st.get("last_error"),
                "duration_ms": st.get("duration_ms"),
                "event_count": st.get("event_count") or 0,
                "parse_errors": st.get("parse_errors") or 0,
            })

        local_dir = self.store.local_sync_dir
        backup_dir = self.store.backup_dir
        return {
            "service": {
                "name": APP_NAME,
                "version": __version__,
                "started_at": self._started_at,
                "uptime_seconds": int(time.monotonic() - self._started_monotonic),
                "scheduler_running": self.scheduler.running,
                "vdirsyncer_version": self._vdirsyncer_version,
                "python_version": platform.python_version(),
                "platform": platform.platform(),
                "data_dir": str(self.data_dir),
                "credential_protection": protection_kind(),
            },
            "sync": {
                "running": sync_running,
                "phase": sync_phase,
                "trigger": sync_trigger,
                "last_sync_at": meta.get("last_sync_at"),
                "last_status": meta.get("last_sync_status") or "never",
                "last_error": meta.get("last_sync_error"),
                "last_trigger": meta.get("last_sync_trigger"),
                "duration_ms": meta.get("last_sync_duration_ms"),
                "next_sync_at": next_sync.isoformat(timespec="seconds") if next_sync else None,
                "auto_sync": cfg.sync.auto_sync,
                "interval_minutes": cfg.sync.interval_minutes,
            },
            "backup": {
                "running": backup_running,
                "phase": backup_phase,
                "trigger": backup_trigger,
                "last_backup_at": meta.get("last_backup_at"),
                "last_status": meta.get("last_backup_status") or "never",
                "last_error": meta.get("last_backup_error"),
                "last_trigger": meta.get("last_backup_trigger"),
                "last_file": meta.get("last_backup_file"),
                "last_backup_id": meta.get("last_backup_id"),
                "duration_ms": meta.get("last_backup_duration_ms"),
                "next_backup_at": next_backup.isoformat(timespec="seconds") if next_backup else None,
                "schedule": cfg.backup_schedule.model_dump(),
                "retention": cfg.retention.model_dump(),
            },
            "storage": {
                "local_sync_dir": str(local_dir),
                "backup_dir": str(backup_dir),
            },
            "stats": {
                "accounts": len(cfg.accounts),
                "enabled_accounts": sum(1 for a in cfg.accounts if a.enabled),
                "calendars": len(cfg.calendars),
                "enabled_calendars": len(enabled_ids),
                "events": enabled_stats["events"],
                "recurring_events": enabled_stats["recurring"],
                "attachments": enabled_stats["attachments"],
                "backups": len(backups),
            },
            "calendars": calendars,
            "generated_at": local_now().isoformat(timespec="seconds"),
        }
