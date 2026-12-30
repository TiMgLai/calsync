"""Generate vdirsyncer configuration from CalSync's configuration model.

vdirsyncer 0.21 parses every option value as JSON (e.g. ``collections = null``),
so all values are emitted with ``json.dumps``. Non-ASCII characters are escaped
to keep the generated file pure ASCII and immune to Windows locale encodings.
Passwords are never written here: vdirsyncer fetches them via
``password.fetch`` from ``calsync.secret_cli``.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

from . import python_executable as _default_python
from .config import Account, AppConfig, Calendar, ConfigStore


def pair_name(calendar_id: str) -> str:
    return f"cal_{calendar_id}"


def local_storage_name(calendar_id: str) -> str:
    return f"local_{calendar_id}"


def remote_storage_name(calendar_id: str) -> str:
    return f"remote_{calendar_id}"


def remote_url_for(account: Account, calendar: Calendar) -> str:
    """Calendar-specific collection URL, falling back to the account URL."""
    return (calendar.remote_url or account.url).strip()


def _j(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def render_vdirsyncer_config(
    store: ConfigStore,
    cfg: AppConfig | None = None,
    python_executable: str | None = None,
) -> str:
    cfg = cfg or store.get()
    python_exe = python_executable or _default_python()
    lines: list[str] = [
        "[general]",
        f"status_path = {_j(str(store.vdirsyncer_status_dir()))}",
        "",
    ]
    for calendar in cfg.calendars:
        if not calendar.enabled:
            continue
        account = cfg.account(calendar.account_id)
        if account is None or not account.enabled:
            continue
        pair = pair_name(calendar.id)
        local = local_storage_name(calendar.id)
        remote = remote_storage_name(calendar.id)
        lines += [
            f"[pair {pair}]",
            f"a = {_j(local)}",
            f"b = {_j(remote)}",
            "collections = null",
            f"conflict_resolution = {_j('b wins')}",
            "",
            f"[storage {local}]",
            f"type = {_j('filesystem')}",
            f"path = {_j(str(store.calendar_dir(calendar.id)))}",
            f"fileext = {_j('.ics')}",
            f"encoding = {_j('utf-8')}",
            "",
            f"[storage {remote}]",
            f"type = {_j('caldav')}",
            f"url = {_j(remote_url_for(account, calendar))}",
            f"username = {_j(account.username)}",
        ]
        if account.password_enc:
            # Omit password.fetch for no-auth servers: vdirsyncer treats an
            # empty fetched value as an error.
            lines.append(
                "password.fetch = "
                + json.dumps(
                    [
                        "command", python_exe, "-X", "utf8", "-m", "calsync.secret_cli",
                        "--data-dir", str(store.data_dir), account.id,
                    ],
                    ensure_ascii=True,
                )
            )
        if account.ca_cert:
            lines.append(f"verify = {_j(str(store.resolve_path(account.ca_cert)))}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_vdirsyncer_config(
    store: ConfigStore,
    cfg: AppConfig | None = None,
    python_executable: str | None = None,
) -> Path:
    """Create required directories and atomically write the generated config."""
    cfg = cfg or store.get()
    cfg_path = store.vdirsyncer_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    store.vdirsyncer_status_dir().mkdir(parents=True, exist_ok=True)
    store.local_sync_dir.mkdir(parents=True, exist_ok=True)
    for calendar in cfg.calendars:
        if calendar.enabled and (acc := cfg.account(calendar.account_id)) and acc.enabled:
            store.calendar_dir(calendar.id).mkdir(parents=True, exist_ok=True)

    text = render_vdirsyncer_config(store, cfg, python_executable)
    fd, tmp = tempfile.mkstemp(prefix=".vdirsyncer-", suffix=".tmp", dir=cfg_path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, cfg_path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return cfg_path
