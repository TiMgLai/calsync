"""Native Windows service host for CalSync (pywin32).

Install from an elevated prompt::

    powershell -ExecutionPolicy Bypass -File scripts\\install-service.ps1

or manually::

    sc.exe create CalSyncService binPath= "\\"<venv>\\Scripts\\python.exe\\" \\"<project>\\calsync\\winservice.py\\"" start= auto
    sc.exe failure CalSyncService reset= 86400 actions= restart/5000/restart/10000/restart/30000
    sc.exe start CalSyncService

The service is hosted by ``python.exe`` running this file directly, so
``sys.executable`` stays a real interpreter and child processes (vdirsyncer,
secret lookup) work unchanged. pywin32's ``PythonService.exe`` loader is also
supported: it imports this file by path as a top-level module, which is why the
module avoids relative imports and repairs ``sys.path`` itself.

Runtime settings are read from ``service.json`` in the project root (written by
``scripts/install-service.ps1``), with environment variables taking precedence.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

if __package__ in (None, ""):
    # Loaded as a top-level module (pywin32 PythonService.exe) or run as a
    # script (SCM launches python.exe <this file>): make the package importable.
    # When run as a script, sys.path[0] is the calsync\ package directory
    # itself, where any module named like a stdlib module (e.g. secrets.py)
    # would shadow the real one for third-party imports (fastapi/starlette).
    # Drop it and put the project root first instead.
    _script_dir = str(Path(__file__).resolve().parent)
    _project_root = str(Path(__file__).resolve().parent.parent)
    sys.path[:] = [p for p in sys.path if os.path.normcase(os.path.abspath(p or ".")) != os.path.normcase(_script_dir)]
    if _project_root not in sys.path:
        sys.path.insert(0, _project_root)

from calsync import APP_NAME, __version__

SERVICE_NAME = "CalSyncService"
SERVICE_DISPLAY_NAME = "CalSync CalDAV Sync and Backup Service"
SERVICE_DESCRIPTION = (
    "Synchronizes CalDAV calendars with vdirsyncer, indexes events locally, "
    "creates scheduled JSON backups, and serves the CalSync web console at "
    "http://127.0.0.1:8765/ by default."
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_service_settings(root: Path | None = None) -> dict:
    root = Path(root or PROJECT_ROOT)
    settings: dict = {
        "host": "127.0.0.1",
        "port": 8765,
        "data_dir": "data",
        "startup_delay": 3,
    }
    cfg_path = root / "service.json"
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict):
                for key in ("host", "port", "data_dir", "startup_delay"):
                    if key in raw:
                        settings[key] = raw[key]
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"无法读取 {cfg_path}: {exc}") from exc
    if os.environ.get("CALSYNC_HOST"):
        settings["host"] = os.environ["CALSYNC_HOST"]
    if os.environ.get("CALSYNC_PORT"):
        settings["port"] = int(os.environ["CALSYNC_PORT"])
    if os.environ.get("CALSYNC_DATA_DIR"):
        settings["data_dir"] = os.environ["CALSYNC_DATA_DIR"]
    if os.environ.get("CALSYNC_STARTUP_DELAY"):
        settings["startup_delay"] = int(os.environ["CALSYNC_STARTUP_DELAY"])
    data_dir = Path(settings["data_dir"]).expanduser()
    if not data_dir.is_absolute():
        data_dir = (root / data_dir).resolve()
    settings["data_dir"] = str(data_dir)
    settings["port"] = int(settings["port"])
    settings["startup_delay"] = max(0, int(settings["startup_delay"]))
    return settings


def _configure_service_logging(data_dir: Path) -> None:
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        log_dir / "server.log", maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)


if sys.platform == "win32":
    try:
        import pywintypes
        import servicemanager
        import win32event
        import win32service
        import win32serviceutil
    except ImportError as exc:  # pragma: no cover - depends on pywin32
        raise SystemExit("缺少 pywin32，请先执行: pip install pywin32") from exc

    class CalSyncService(win32serviceutil.ServiceFramework):
        _svc_name_ = SERVICE_NAME
        _svc_display_name_ = SERVICE_DISPLAY_NAME
        _svc_description_ = SERVICE_DESCRIPTION

        def __init__(self, args):
            win32serviceutil.ServiceFramework.__init__(self, args)
            self.stop_event = win32event.CreateEvent(None, 0, 0, None)
            self.server = None
            self.server_thread: threading.Thread | None = None

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            if self.server is not None:
                self.server.should_exit = True
            win32event.SetEvent(self.stop_event)

        def SvcDoRun(self):
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_INFORMATION_TYPE,
                servicemanager.PYS_SERVICE_STARTED,
                (self._svc_name_, f"v{__version__}"),
            )
            try:
                self._run()
            except Exception:  # noqa: BLE001
                servicemanager.LogErrorMsg(traceback.format_exc())
                raise

        def _run(self):
            import uvicorn

            from calsync.api import create_app
            from calsync.service import AppService

            settings = load_service_settings()
            data_dir = Path(settings["data_dir"])
            data_dir.mkdir(parents=True, exist_ok=True)
            _configure_service_logging(data_dir)
            logging.getLogger("calsync.service").info(
                "%s %s starting: host=%s port=%s data=%s",
                APP_NAME, __version__, settings["host"], settings["port"], data_dir,
            )

            service = AppService(data_dir, startup_delay_seconds=settings["startup_delay"])
            app = create_app(service=service, start_scheduler=True)
            config = uvicorn.Config(
                app, host=settings["host"], port=settings["port"],
                log_level="info", access_log=False, log_config=None,
            )
            self.server = uvicorn.Server(config)
            # Run uvicorn off the main thread: signal handlers are skipped there
            # and stop is driven by SvcStop setting server.should_exit.
            self.server_thread = threading.Thread(
                target=self.server.run, name="calsync-uvicorn", daemon=True
            )
            self.server_thread.start()

            while win32event.WaitForSingleObject(self.stop_event, 500) != win32event.WAIT_OBJECT_0:
                if not self.server_thread.is_alive():
                    raise RuntimeError(
                        "Web 服务线程提前退出，端口可能已被占用或配置无效；"
                        f"请检查 {data_dir / 'logs' / 'server.log'}"
                    )
            self.server.should_exit = True
            self.server_thread.join(timeout=20)
            logging.getLogger("calsync.service").info("%s service stopped", APP_NAME)

    def _host_as_service() -> int:
        """Hand this process to the Service Control Manager as CalSyncService."""
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(CalSyncService)
        servicemanager.StartServiceCtrlDispatcher()
        return 0

    def main() -> int:
        if len(sys.argv) <= 1:
            # Started without arguments: by the SCM (python.exe winservice.py)
            # or accidentally from a console.
            try:
                return _host_as_service()
            except (OSError, pywintypes.error) as exc:
                print("CalSync 服务宿主由 Windows 服务控制管理器启动。")
                print("安装/卸载/调试请使用: python -m calsync.winservice install|start|stop|debug")
                print(f"详细信息: {exc}")
                return 1
        win32serviceutil.HandleCommandLine(CalSyncService)
        return 0

else:  # pragma: no cover - Windows-only service host

    class CalSyncService:  # type: ignore[no-redef]
        pass

    def main() -> int:
        print("Windows 服务宿主仅在 Windows 上可用；其他平台请直接运行 python -m calsync。")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
