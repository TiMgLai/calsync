"""Console entry point: ``python -m calsync`` starts the web service."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import APP_NAME, __version__
from .api import PROJECT_ROOT, create_app
from .service import AppService


def _default_data_dir() -> str:
    return os.environ.get("CALSYNC_DATA_DIR") or str(PROJECT_ROOT / "data")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="calsync",
        description=f"{APP_NAME} — CalDAV synchronization and JSON backup service with a web console",
    )
    parser.add_argument("--host", default=os.environ.get("CALSYNC_HOST", "127.0.0.1"),
                        help="listen address (default: 127.0.0.1; the console has no built-in login)")
    parser.add_argument("--port", type=int, default=int(os.environ.get("CALSYNC_PORT", "8765")),
                        help="listen port (default: 8765)")
    parser.add_argument("--data-dir", default=_default_data_dir(),
                        help="directory for config.json, state.db, logs, generated vdirsyncer config")
    parser.add_argument("--startup-delay", type=int,
                        default=int(os.environ.get("CALSYNC_STARTUP_DELAY", "3")),
                        help="seconds after startup before the first automatic sync (default: 3)")
    parser.add_argument("--log-level", default="info", choices=["critical", "error", "warning", "info", "debug"])
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    data_dir = Path(args.data_dir).expanduser().resolve()
    service = AppService(data_dir, startup_delay_seconds=max(0, args.startup_delay))
    app = create_app(service=service, start_scheduler=True)
    import uvicorn

    print(f"{APP_NAME} {__version__} starting on http://{args.host}:{args.port}  (data: {data_dir})")
    uvicorn.run(
        app, host=args.host, port=args.port, log_level=args.log_level,
        access_log=False, timeout_graceful_shutdown=5,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
