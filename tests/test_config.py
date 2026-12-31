"""Configuration model, storage validation, secrets, vdirsyncer config and shim."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from calsync.config import (
    Account,
    AccountInput,
    AppConfig,
    AppSettings,
    BackupSchedule,
    Calendar,
    CalendarInput,
    ConfigError,
    ConfigStore,
    RetentionPolicy,
    SyncSettings,
    validate_storage_paths,
)
from calsync.secret_store import (
    B64_PREFIX,
    DPAPI_PREFIX,
    SecretError,
    _HAS_DPAPI,
    protect_secret,
    protection_kind,
    reveal_secret,
)
from calsync.vdirsyncer_config import (
    pair_name,
    remote_url_for,
    render_vdirsyncer_config,
    write_vdirsyncer_config,
)
from calsync.vdirsyncer_shim import windows_safe_atomic_write

from conftest import PROJECT_ROOT, add_account_and_calendar


# ------------------------------------------------------------------ models
def test_config_rejects_duplicate_ids_and_dangling_calendar():
    acc = Account(id="acc1", name="A", url="https://example.com/")
    with pytest.raises(ValidationError, match="账户 ID 重复"):
        AppConfig(accounts=[acc, Account(id="acc1", name="B", url="https://example.com/")])

    cal = Calendar(id="c1", account_id="missing", name="日历")
    with pytest.raises(ValidationError, match="不存在的账户"):
        AppConfig(accounts=[acc], calendars=[cal])


def test_field_validation_messages():
    with pytest.raises(ValidationError):
        Account(name="A", url="ftp://example.com/")
    with pytest.raises(ValidationError):
        Account(name="A", url="https://example.com/ with space")
    with pytest.raises(ValidationError):
        Account(name="   ", url="https://example.com/")
    with pytest.raises(ValidationError):
        Calendar(account_id="a", name="x", color="red")
    with pytest.raises(ValidationError):
        BackupSchedule(time="24:00")
    with pytest.raises(ValidationError):
        SyncSettings(interval_minutes=0)
    with pytest.raises(ValidationError):
        RetentionPolicy(keep_last=0)
    # Unknown keys are rejected so typos in hand-written configs surface early.
    with pytest.raises(ValidationError):
        Account(name="A", url="https://example.com/", unknown=1)  # type: ignore[call-arg]


def test_account_input_password_none_vs_empty():
    assert AccountInput(name="A", url="https://e.com/").password is None
    assert AccountInput(name="A", url="https://e.com/", password="").password == ""


# ----------------------------------------------------------------- storage
def test_storage_paths_must_not_overlap(data_dir: Path):
    cfg = AppConfig()
    local, backup = validate_storage_paths(cfg, data_dir)
    assert local == (data_dir / "sync").resolve()
    assert backup == (data_dir / "backups").resolve()

    cfg.storage.local_sync_dir = "data"
    cfg.storage.backup_dir = "data"
    with pytest.raises(ValueError, match="不能相同"):
        validate_storage_paths(cfg, data_dir)

    cfg.storage.local_sync_dir = "data"
    cfg.storage.backup_dir = "data/backups"
    with pytest.raises(ValueError, match="互相包含"):
        validate_storage_paths(cfg, data_dir)

    cfg.storage.local_sync_dir = "data/backups/sub"
    cfg.storage.backup_dir = "data"
    with pytest.raises(ValueError, match="互相包含"):
        validate_storage_paths(cfg, data_dir)

    cfg.storage.local_sync_dir = "sync-a"
    cfg.storage.backup_dir = "sync-b"
    local, backup = validate_storage_paths(cfg, data_dir)
    assert local.name == "sync-a" and backup.name == "sync-b"


def test_storage_paths_accept_absolute_directories(tmp_path: Path, data_dir: Path):
    other = tmp_path / "elsewhere"
    cfg = AppConfig()
    cfg.storage.local_sync_dir = str(tmp_path / "local")
    cfg.storage.backup_dir = str(other)
    local, backup = validate_storage_paths(cfg, data_dir)
    assert local == (tmp_path / "local").resolve()
    assert backup == other.resolve()


# ------------------------------------------------------------- ConfigStore
def test_config_store_creates_atomic_and_reloads(data_dir: Path):
    store = ConfigStore(data_dir)
    assert store.path.is_file()
    assert store.get().schema_version == 1
    assert not list(data_dir.glob(".config-*.tmp"))

    def mutate(cfg: AppConfig) -> None:
        cfg.accounts.append(Account(id="acc1", name="测试账户", url="https://example.com/"))
        cfg.sync.interval_minutes = 30

    store.update(mutate)
    reloaded = ConfigStore(data_dir)
    cfg = reloaded.get()
    assert [a.id for a in cfg.accounts] == ["acc1"]
    assert cfg.accounts[0].name == "测试账户"
    assert cfg.sync.interval_minutes == 30
    # The persisted file is UTF-8 JSON with readable Chinese.
    raw = json.loads((data_dir / "config.json").read_text(encoding="utf-8"))
    assert raw["accounts"][0]["name"] == "测试账户"


def test_config_store_rolls_back_when_mutator_fails(data_dir: Path):
    store = ConfigStore(data_dir)
    store.update(lambda cfg: cfg.accounts.append(Account(id="acc1", name="A", url="https://e.com/")))

    def broken(cfg: AppConfig) -> None:
        cfg.accounts.clear()
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        store.update(broken)
    assert [a.id for a in store.get().accounts] == ["acc1"]

    # Invalid result (calendar pointing to a missing account) is rejected too.
    def invalid(cfg: AppConfig) -> None:
        cfg.calendars.append(Calendar(id="c1", account_id="ghost", name="坏日历"))

    with pytest.raises(ValidationError):
        store.update(invalid)
    assert store.get().calendars == []
    assert [a.id for a in ConfigStore(data_dir).get().accounts] == ["acc1"]


def test_config_store_rejects_corrupt_file(tmp_path: Path):
    (tmp_path / "config.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="无法解析"):
        ConfigStore(tmp_path)


def test_resolve_path_uses_data_dir_for_relative_paths(store: ConfigStore, data_dir: Path):
    assert store.resolve_path("sync") == (data_dir / "sync").resolve()
    abs_dir = data_dir.parent / "abs"
    assert store.resolve_path(str(abs_dir)) == abs_dir.resolve()
    assert store.calendar_dir("c1") == (data_dir / "sync" / "c1").resolve()


# ------------------------------------------------------------------ secrets
def test_secret_roundtrip_unicode_and_special_characters():
    samples = [
        "secret",
        "密码 P@ssw0rd!",
        "with space\tand\"quotes\"'\\slash/",
        "emoji-🔐-中文-，。；",
        "x" * 300,
        "",
    ]
    for plain in samples:
        token = protect_secret(plain)
        if plain:
            assert token != plain
            assert plain not in token
        assert reveal_secret(token) == plain
    if _HAS_DPAPI:
        assert protect_secret("abc").startswith(DPAPI_PREFIX)
        assert protection_kind() == "windows-dpapi-machine"
    else:
        assert protect_secret("abc").startswith(B64_PREFIX)
        assert protection_kind() == "base64-fallback"


def test_reveal_secret_legacy_plaintext_and_errors():
    assert reveal_secret("") == ""
    assert reveal_secret("legacy-plain-password") == "legacy-plain-password"

    import base64

    token = B64_PREFIX + base64.b64encode("中文密码".encode("utf-8")).decode("ascii")
    assert reveal_secret(token) == "中文密码"
    with pytest.raises(SecretError):
        reveal_secret(B64_PREFIX + "!!!not-base64!!!")
    if _HAS_DPAPI:
        with pytest.raises(SecretError):
            reveal_secret(DPAPI_PREFIX + "AAAA")
    else:
        with pytest.raises(SecretError):
            reveal_secret(DPAPI_PREFIX + "AAAA")


def test_secret_cli_prints_exact_password(data_dir: Path):
    from calsync.db import Database
    from calsync.service import AppService

    svc = AppService(data_dir, startup_delay_seconds=3600)
    acc = svc.add_account(AccountInput(
        name="CLI", url="https://example.com/", username="u", password="密 码\t\"x\"\n2",
    ))
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "calsync.secret_cli", "--data-dir", str(data_dir), acc["id"]],
        cwd=str(PROJECT_ROOT), env=env, capture_output=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
    assert proc.stdout == "密 码\t\"x\"\n2".encode("utf-8")
    assert Database(data_dir / "state.db") is not None  # sanity: shared state file works

    missing = subprocess.run(
        [sys.executable, "-m", "calsync.secret_cli", "--data-dir", str(data_dir), "nope"],
        cwd=str(PROJECT_ROOT), env=env, capture_output=True, timeout=60,
    )
    assert missing.returncode == 1
    assert "账户不存在" in missing.stderr.decode("utf-8", errors="replace")


# ----------------------------------------------------- vdirsyncer config gen
def test_render_vdirsyncer_config(store: ConfigStore, data_dir: Path):
    store.update(lambda cfg: (
        cfg.accounts.extend([
            Account(id="acc1", name="主账户", url="https://cal.example.com/",
                    username="alice", password_enc=protect_secret("pw-密码"),
                    ca_cert="ca.pem"),
            Account(id="acc2", name="无密码", url="https://cal2.example.com/", username="bob"),
            Account(id="acc3", name="停用账户", url="https://cal3.example.com/", enabled=False),
        ]),
        cfg.calendars.extend([
            Calendar(id="c1", account_id="acc1", name="工作", remote_url="https://cal.example.com/alice/work/"),
            Calendar(id="c2", account_id="acc1", name="使用账户地址", remote_url=""),
            Calendar(id="c3", account_id="acc2", name="公开日历", remote_url="https://cal2.example.com/bob/public/"),
            Calendar(id="c4", account_id="acc1", name="已停用", enabled=False),
            Calendar(id="c5", account_id="acc3", name="账户停用", enabled=True),
        ]),
    ))
    (data_dir / "ca.pem").write_text("dummy", encoding="utf-8")

    text = render_vdirsyncer_config(store, python_executable="C:/Py/python.exe")
    # Pure ASCII on disk, values JSON-quoted.
    assert text.isascii()
    assert f'status_path = "{json.dumps(str(store.vdirsyncer_status_dir()))[1:-1]}"'
    for cid in ("c1", "c2", "c3"):
        assert f"[pair {pair_name(cid)}]" in text
        assert f"[storage local_{cid}]" in text
        assert f"[storage remote_{cid}]" in text
    assert "cal_c4" not in text and "cal_c5" not in text
    assert text.count("collections = null") == 3
    assert text.count('conflict_resolution = "b wins"') == 3
    assert text.count("password.fetch = ") == 2  # c1 and c2; c3 has no password
    assert '"calsync.secret_cli"' in text and '"--data-dir"' in text
    assert '"C:/Py/python.exe"' in text
    assert "pw-密码" not in text and "pw-\\u5bc6\\u7801" not in text
    assert text.count("verify = ") == 2
    assert 'url = "https://cal.example.com/alice/work/"' in text
    assert 'url = "https://cal.example.com/"' in text  # falls back to the account URL
    assert 'url = "https://cal2.example.com/bob/public/"' in text
    # The local storage path uses the calendar directory.
    assert json.dumps(str(store.calendar_dir("c1"))) in text


def test_write_vdirsyncer_config_creates_directories(store: ConfigStore):
    store.update(lambda cfg: (
        cfg.accounts.append(Account(id="acc1", name="A", url="https://e.com/", password_enc="x")),
        cfg.calendars.append(Calendar(id="c1", account_id="acc1", name="C", remote_url="https://e.com/c/")),
    ))
    path = write_vdirsyncer_config(store)
    assert path == store.vdirsyncer_config_path()
    assert path.is_file()
    assert store.calendar_dir("c1").is_dir()
    assert store.vdirsyncer_status_dir().is_dir()
    assert not list(path.parent.glob(".vdirsyncer-*.tmp"))
    assert "password.fetch" in path.read_text(encoding="utf-8")


def test_remote_url_for_falls_back_to_account_url():
    acc = Account(id="a", name="A", url="https://e.com/")
    assert remote_url_for(acc, Calendar(account_id="a", name="C", remote_url="")) == "https://e.com/"
    assert remote_url_for(acc, Calendar(account_id="a", name="C", remote_url=" https://e.com/c/ ")) == "https://e.com/c/"


# ------------------------------------------------------------ atomic write
def test_windows_safe_atomic_write_creates_and_overwrites(tmp_path: Path):
    target = tmp_path / "event.ics"
    with windows_safe_atomic_write(target, mode="wb", overwrite=False) as fh:
        fh.write("第一版".encode("utf-8"))
    assert target.read_bytes() == "第一版".encode("utf-8")

    # Overwriting an existing file is the case that breaks upstream on Windows.
    with windows_safe_atomic_write(target, mode="wb", overwrite=True) as fh:
        fh.write("第二版".encode("utf-8"))
    assert target.read_bytes() == "第二版".encode("utf-8")
    assert not [p for p in tmp_path.iterdir() if p.name != "event.ics"]

    # Exclusive creation refuses to clobber an existing file.
    with pytest.raises(FileExistsError):
        with windows_safe_atomic_write(target, mode="wb", overwrite=False) as fh:
            fh.write(b"third")
    assert target.read_bytes() == "第二版".encode("utf-8")
    assert not [p for p in tmp_path.iterdir() if p.name != "event.ics"]

    # A failing writer must not leave a partial file or temp file behind.
    with pytest.raises(RuntimeError):
        with windows_safe_atomic_write(target, mode="wb", overwrite=True) as fh:
            fh.write(b"partial")
            raise RuntimeError("boom")
    assert target.read_bytes() == "第二版".encode("utf-8")
    assert not [p for p in tmp_path.iterdir() if p.name != "event.ics"]

    with pytest.raises(RuntimeError):
        with windows_safe_atomic_write(target, mode="rb"):
            pass


# ------------------------------------------------------------- app service
def test_service_account_password_handling(service, data_dir: Path):
    acc = service.add_account(AccountInput(
        name="A", url="https://e.com/", username="u", password="s3cret-密码",
    ))
    assert acc["has_password"] is True
    assert "password_enc" not in acc
    stored = ConfigStore(data_dir).get_account(acc["id"])
    assert stored.password_enc.startswith(DPAPI_PREFIX if _HAS_DPAPI else B64_PREFIX)
    assert "s3cret-密码" not in stored.password_enc
    assert reveal_secret(stored.password_enc) == "s3cret-密码"

    # Omitting the password keeps the existing one.
    updated = service.update_account(acc["id"], AccountInput(
        name="A2", url="https://e.com/", username="u", password=None,
    ))
    assert updated["name"] == "A2" and updated["has_password"] is True
    assert reveal_secret(ConfigStore(data_dir).get_account(acc["id"]).password_enc) == "s3cret-密码"

    # Empty string clears it (no-auth server).
    updated = service.update_account(acc["id"], AccountInput(
        name="A2", url="https://e.com/", username="u", password="",
    ))
    assert updated["has_password"] is False
    assert ConfigStore(data_dir).get_account(acc["id"]).password_enc == ""

    # The public config never leaks the password or its encrypted form.
    public = service.get_config_public()
    assert "password_enc" not in json.dumps(public, ensure_ascii=False)

    with pytest.raises(ValueError, match="CA 证书文件不存在"):
        service.add_account(AccountInput(
            name="B", url="https://e.com/", ca_cert="missing-ca.pem",
        ))


def test_service_account_calendar_relations(service):
    account, calendar = add_account_and_calendar(service)
    with pytest.raises(ValueError, match="请先删除这些日历"):
        service.delete_account(account["id"])
    with pytest.raises(ValueError, match="所选账户不存在"):
        service.add_calendar(CalendarInput(account_id="ghost", name="X"))

    service.update_calendar(calendar["id"], CalendarInput(
        account_id=account["id"], name="改名", remote_url="https://e.com/cal/", color="#AABBCC",
    ))
    pub = service.get_config_public()
    assert pub["calendars"][0]["name"] == "改名"
    assert pub["calendars"][0]["color"] == "#aabbcc"
    assert pub["calendars"][0]["effective_url"] == "https://e.com/cal/"

    service.delete_calendar(calendar["id"])
    service.delete_account(account["id"])
    assert service.get_config_public()["accounts"] == []
    with pytest.raises(KeyError):
        service.delete_account(account["id"])


def test_service_update_settings_validates_directories(service, data_dir: Path):
    settings = AppSettings(
        sync=SyncSettings(auto_sync=False, interval_minutes=45),
        storage={"local_sync_dir": "local-a", "backup_dir": "backup-b"},  # type: ignore[arg-type]
        backup_schedule=BackupSchedule(enabled=True, frequency="weekly", time="03:30", weekday=4),
        retention=RetentionPolicy(keep_last=5, max_age_days=0),
    )
    public = service.update_settings(settings)
    assert public["sync"]["auto_sync"] is False
    assert public["sync"]["interval_minutes"] == 45
    assert public["storage"]["local_sync_dir_resolved"] == str((data_dir / "local-a").resolve())
    assert public["backup_schedule"]["weekday"] == 4
    assert (data_dir / "local-a").is_dir() and (data_dir / "backup-b").is_dir()

    bad = AppSettings(storage={"local_sync_dir": "same", "backup_dir": "same"})  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="不能相同"):
        service.update_settings(bad)
    # Previous settings survive a rejected update.
    assert service.get_config_public()["storage"]["local_sync_dir"] == "local-a"
