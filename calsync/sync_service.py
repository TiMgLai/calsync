"""Sync orchestration on top of the vdirsyncer CLI."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import python_executable
from .config import ConfigStore, now_iso
from .db import Database
from .errors import OperationBusy, OperationError
from .indexer import index_calendar
from .logstore import LogStore
from .vdirsyncer_config import (
    pair_name,
    remote_url_for,
    write_vdirsyncer_config,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_TRIGGER_LABELS = {"manual": "手动", "auto": "自动", "startup": "启动补跑"}


@dataclass
class VdirResult:
    ok: bool
    returncode: int | None
    output: str
    error: str | None = None


def clean_output(text: str) -> str:
    """Strip ANSI codes and known-benign vdirsyncer warnings."""
    text = _ANSI_RE.sub("", text or "")
    kept: list[str] = []
    for line in text.splitlines():
        low = line.strip().lower()
        if "vdirsyncer currently does not support windows" in low:
            continue
        if low.startswith("warning: correcting permissions of"):
            continue
        if line.strip():
            kept.append(line.rstrip())
    return "\n".join(kept)


def summarize_error(output: str) -> str:
    lines = clean_output(output).splitlines()
    errors = [
        ln.strip() for ln in lines
        if "error:" in ln.lower() or ln.lower().startswith("critical:")
    ]
    chosen = errors[-3:] if errors else lines[-3:]
    message = " | ".join(chosen).strip()
    return (message or "vdirsyncer 执行失败（无错误输出）")[:800]


class SyncEngine:
    """Runs one full sync pass over every enabled calendar.

    ``lock`` is shared with the backup engine so sync and backup never race on
    local files or the index.
    """

    def __init__(
        self,
        store: ConfigStore,
        db: Database,
        logs: LogStore,
        lock: threading.Lock,
        timeout_seconds: int = 300,
        project_root: Path | None = None,
    ):
        self.store = store
        self.db = db
        self.logs = logs
        self.lock = lock
        self.timeout_seconds = timeout_seconds
        self.project_root = Path(project_root or PROJECT_ROOT)

    # ------------------------------------------------------------- subprocess
    def _invoke(self, cfg_path: Path, args: list[str]) -> VdirResult:
        cmd = [
            python_executable(), "-m", "calsync.vdirsyncer_shim", "-c", str(cfg_path), *args,
        ]
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            str(self.project_root) + (os.pathsep + existing if existing else "")
        )
        kwargs: dict = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = subprocess.run(
                cmd, cwd=str(self.project_root), env=env, capture_output=True,
                text=True, encoding="utf-8", errors="replace",
                timeout=self.timeout_seconds, **kwargs,
            )
        except subprocess.TimeoutExpired as exc:
            out = ""
            for chunk in (exc.stdout, exc.stderr):
                if isinstance(chunk, bytes):
                    out += chunk.decode("utf-8", errors="replace")
                elif chunk:
                    out += chunk
            return VdirResult(
                False, None, out,
                f"vdirsyncer 执行超时（{self.timeout_seconds} 秒）",
            )
        except OSError as exc:
            return VdirResult(False, None, "", f"无法启动 vdirsyncer: {exc}")
        output = proc.stdout or ""
        if proc.stderr:
            output += ("\n" if output else "") + proc.stderr
        if proc.returncode != 0:
            return VdirResult(False, proc.returncode, output, summarize_error(output))
        return VdirResult(True, 0, output, None)

    def _cache_hash(self, cal, account) -> str:
        """Fingerprint of everything vdirsyncer hashes into its discovery cache."""
        payload = {
            "pair": pair_name(cal.id),
            "local_path": str(self.store.calendar_dir(cal.id)),
            "remote_url": remote_url_for(account, cal),
            "username": account.username,
            "password_enc": account.password_enc,
            "ca_cert": str(self.store.resolve_path(account.ca_cert)) if account.ca_cert else "",
            "status_dir": str(self.store.vdirsyncer_status_dir()),
        }
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def _needs_discover(output: str) -> bool:
        low = (output or "").lower()
        return "vdirsyncer discover" in low or "detected change in config file" in low

    # -------------------------------------------------------------------- run
    def run(
        self,
        trigger: str = "manual",
        on_progress: Callable[[str | None], None] | None = None,
    ) -> dict:
        if not self.lock.acquire(blocking=False):
            raise OperationBusy("已有同步或备份任务正在运行，请稍后再试")
        try:
            return self._run_locked(trigger, on_progress)
        finally:
            if on_progress:
                on_progress(None)
            self.lock.release()

    def _run_locked(self, trigger: str, on_progress) -> dict:
        cfg = self.store.get()
        pairs = [
            (cal, cfg.account(cal.account_id))
            for cal in cfg.calendars
            if cal.enabled
        ]
        pairs = [(cal, acc) for cal, acc in pairs if acc is not None and acc.enabled]
        if not pairs:
            raise OperationError("没有已启用的日历，请先在“日历”页面添加并启用日历")

        label = _TRIGGER_LABELS.get(trigger, trigger)
        started_at = now_iso()
        t0 = time.perf_counter()
        self.logs.info("sync", f"开始{label}同步，共 {len(pairs)} 个日历")

        try:
            cfg_path = write_vdirsyncer_config(self.store, cfg)
        except Exception as exc:  # noqa: BLE001
            finished_at = now_iso()
            message = f"生成 vdirsyncer 配置失败：{exc}"
            self.db.set_meta_many({
                "last_sync_at": finished_at,
                "last_sync_status": "error",
                "last_sync_error": message,
                "last_sync_trigger": trigger,
                "last_sync_duration_ms": int((time.perf_counter() - t0) * 1000),
            })
            self.logs.error("sync", f"{label}同步失败", message)
            return {
                "status": "error", "trigger": trigger, "started_at": started_at,
                "finished_at": finished_at,
                "duration_ms": int((time.perf_counter() - t0) * 1000),
                "calendars": [], "message": message,
            }

        results: list[dict] = []
        for cal, account in pairs:
            if on_progress:
                on_progress(f"正在同步：{cal.name}")
            attempt_at = now_iso()
            c0 = time.perf_counter()
            self.db.update_calendar_state(cal.id, last_attempt_at=attempt_at)
            self.store.calendar_dir(cal.id).mkdir(parents=True, exist_ok=True)
            pair = pair_name(cal.id)
            meta_key = f"vd_cache_hash:{cal.id}"
            cache_hash = self._cache_hash(cal, account)
            output = ""
            error: str | None = None

            # vdirsyncer needs `discover` only when its cached collection list
            # is missing or stale. Skip it on steady-state runs to save one
            # subprocess per calendar; recover automatically if the cache was
            # invalidated behind our back.
            if self.db.get_meta(meta_key) != cache_hash:
                disc = self._invoke(cfg_path, ["discover", pair])
                output = disc.output
                if not disc.ok:
                    error = f"发现日历失败：{disc.error}"
                else:
                    self.db.set_meta(meta_key, cache_hash)

            if error is None:
                sync_res = self._invoke(cfg_path, ["sync", pair])
                output = (output + "\n" + sync_res.output).strip()
                if not sync_res.ok and self._needs_discover(sync_res.output):
                    disc = self._invoke(cfg_path, ["discover", pair])
                    output = (output + "\n" + disc.output).strip()
                    if disc.ok:
                        self.db.set_meta(meta_key, cache_hash)
                        sync_res = self._invoke(cfg_path, ["sync", pair])
                        output = (output + "\n" + sync_res.output).strip()
                if not sync_res.ok:
                    error = f"同步失败：{sync_res.error}"

            # Index local files even after a failed sync so already-synced
            # events remain visible in the UI and backups.
            try:
                idx = index_calendar(self.store, self.db, self.logs, cal.id)
            except Exception as exc:  # noqa: BLE001
                idx = {"events": 0, "parse_errors": 0, "files": 0}
                index_error = f"本地日程索引失败：{exc}"
                error = f"{error}；{index_error}" if error else index_error

            duration_ms = int((time.perf_counter() - c0) * 1000)
            finished_at = now_iso()
            ok = error is None
            fields = {
                "last_attempt_at": attempt_at,
                "last_sync_at": finished_at,
                "last_status": "success" if ok else "error",
                "last_error": error,
                "duration_ms": duration_ms,
                "event_count": idx["events"],
                "parse_errors": idx["parse_errors"],
            }
            if ok:
                fields["last_success_at"] = finished_at
                detail = (
                    f"日程 {idx['events']} 条，来源文件 {idx['files']} 个，"
                    f"耗时 {duration_ms} ms"
                )
                if idx["parse_errors"]:
                    detail += f"，{idx['parse_errors']} 个文件解析失败"
                self.logs.info("sync", f"同步成功：{cal.name}", detail)
                if idx["events"] == 0 and not (cal.remote_url or "").strip():
                    # The most common misconfiguration: no collection URL was
                    # given, so vdirsyncer syncs against the account root,
                    # which usually is not a calendar and yields no items.
                    self.logs.warning(
                        "sync",
                        f"未读取到日程：{cal.name}",
                        f"该日历未填写远端集合 URL，当前直接使用账户地址 {account.url}。"
                        "若账户地址本身不是日历集合，请在“账户与日历”中点击“读取远端日历”并选择具体日历。",
                    )
            else:
                self.logs.error(
                    "sync", f"同步失败：{cal.name}", f"{error}\n--- vdirsyncer 输出 ---\n{clean_output(output)}"
                )
            self.db.update_calendar_state(cal.id, **fields)
            results.append({
                "calendar_id": cal.id,
                "calendar_name": cal.name,
                "status": "success" if ok else "error",
                "error": error,
                "duration_ms": duration_ms,
                "event_count": idx["events"],
                "parse_errors": idx["parse_errors"],
            })

        successes = sum(1 for r in results if r["status"] == "success")
        if successes == len(results):
            overall = "success"
        elif successes > 0:
            overall = "partial"
        else:
            overall = "error"
        finished_at = now_iso()
        duration_ms = int((time.perf_counter() - t0) * 1000)
        errors = [f"{r['calendar_name']}：{r['error']}" for r in results if r["error"]]
        error_text = "；".join(errors)[:2000] if errors else None
        self.db.set_meta_many({
            "last_sync_at": finished_at,
            "last_sync_status": overall,
            "last_sync_error": error_text,
            "last_sync_trigger": trigger,
            "last_sync_duration_ms": duration_ms,
        })
        if overall == "success":
            message = f"同步完成：{successes}/{len(results)} 个日历成功"
            self.logs.info("sync", f"{label}同步完成", f"{message}，耗时 {duration_ms} ms")
        else:
            message = f"同步结束：{successes}/{len(results)} 个日历成功"
            self.logs.warning(
                "sync", f"{label}同步完成但存在失败", f"{message}，耗时 {duration_ms} ms：{error_text}"
            )
        return {
            "status": overall, "trigger": trigger, "started_at": started_at,
            "finished_at": finished_at, "duration_ms": duration_ms,
            "calendars": results, "message": message, "error": error_text,
        }
