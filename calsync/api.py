"""FastAPI application: JSON API + static web console."""

from __future__ import annotations

import traceback
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from . import APP_NAME, __version__
from .config import AccountInput, AppSettings, CalendarInput
from .errors import AccountTestError, OperationBusy, OperationError
from .secret_store import SecretError
from .service import AppService

WEB_DIR = Path(__file__).resolve().parent / "web"
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def default_data_dir() -> Path:
    import os

    env = os.environ.get("CALSYNC_DATA_DIR")
    return Path(env).expanduser() if env else PROJECT_ROOT / "data"


def _format_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", ()) if x not in ("body", "query", "path"))
        msg = str(err.get("msg", "参数无效")).replace("Value error, ", "")
        parts.append(f"{loc}: {msg}" if loc else msg)
    return "；".join(parts) or "参数校验失败"


def create_app(
    service: AppService | None = None,
    data_dir: str | Path | None = None,
    start_scheduler: bool = True,
) -> FastAPI:
    svc = service or AppService(data_dir or default_data_dir())

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if start_scheduler:
            svc.start()
        try:
            yield
        finally:
            if start_scheduler:
                svc.shutdown()

    app = FastAPI(
        title=f"{APP_NAME} API",
        version=__version__,
        description="CalDAV synchronization and JSON backup service",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.service = svc

    # ------------------------------------------------------------- handlers
    @app.exception_handler(OperationBusy)
    async def _busy(_request: Request, exc: OperationBusy):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(OperationError)
    async def _op_error(_request: Request, exc: OperationError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(AccountTestError)
    async def _account_error(_request: Request, exc: AccountTestError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(SecretError)
    async def _secret_error(_request: Request, exc: SecretError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(ValidationError)
    async def _validation_error(_request: Request, exc: ValidationError):
        return JSONResponse(status_code=400, content={"detail": _format_validation_error(exc)})

    @app.exception_handler(RequestValidationError)
    async def _request_validation_error(_request: Request, exc: RequestValidationError):
        parts = []
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", ()) if x != "body")
            parts.append(f"{loc}: {err.get('msg', '参数无效')}" if loc else str(err.get("msg")))
        return JSONResponse(status_code=400, content={"detail": "；".join(parts) or "请求参数无效"})

    @app.exception_handler(KeyError)
    async def _not_found(_request: Request, exc: KeyError):
        detail = str(exc).strip("'\"") or "资源不存在"
        return JSONResponse(status_code=404, content={"detail": detail})

    @app.exception_handler(FileNotFoundError)
    async def _file_missing(_request: Request, exc: FileNotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc) or "文件不存在"})

    @app.exception_handler(ValueError)
    async def _value_error(_request: Request, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def _unhandled(_request: Request, exc: Exception):
        svc.logs.error("api", "接口发生未处理异常", traceback.format_exc())
        return JSONResponse(status_code=500, content={"detail": f"服务器内部错误：{exc}"})

    @app.middleware("http")
    async def _no_cache_api(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # -------------------------------------------------------------- pages
    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(
            WEB_DIR / "index.html",
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

    # -------------------------------------------------------------- system
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "name": APP_NAME, "version": __version__}

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        return svc.status()

    @app.get("/api/config")
    def get_config() -> dict[str, Any]:
        return svc.get_config_public()

    @app.put("/api/settings")
    def put_settings(payload: AppSettings) -> dict[str, Any]:
        return svc.update_settings(payload)

    # ------------------------------------------------------------- accounts
    @app.post("/api/accounts", status_code=201)
    def post_account(payload: AccountInput) -> dict[str, Any]:
        return svc.add_account(payload)

    @app.put("/api/accounts/{account_id}")
    def put_account(account_id: str, payload: AccountInput) -> dict[str, Any]:
        return svc.update_account(account_id, payload)

    @app.delete("/api/accounts/{account_id}")
    def delete_account(account_id: str) -> dict[str, Any]:
        svc.delete_account(account_id)
        return {"ok": True}

    @app.post("/api/accounts/{account_id}/test")
    def test_account(account_id: str) -> dict[str, Any]:
        return svc.test_account(account_id)

    @app.get("/api/accounts/{account_id}/calendars")
    def account_calendars(account_id: str) -> dict[str, Any]:
        items = svc.discover_calendars(account_id)
        return {"items": items, "total": len(items)}

    # ------------------------------------------------------------ calendars
    @app.post("/api/calendars", status_code=201)
    def post_calendar(payload: CalendarInput) -> dict[str, Any]:
        return svc.add_calendar(payload)

    @app.put("/api/calendars/{calendar_id}")
    def put_calendar(calendar_id: str, payload: CalendarInput) -> dict[str, Any]:
        return svc.update_calendar(calendar_id, payload)

    @app.delete("/api/calendars/{calendar_id}")
    def delete_calendar(calendar_id: str) -> dict[str, Any]:
        svc.delete_calendar(calendar_id)
        return {"ok": True}

    # ----------------------------------------------------------- operations
    @app.post("/api/sync")
    def post_sync(wait: bool = Query(default=False)):
        if wait:
            return svc.sync_now("manual")
        svc.start_sync("manual")
        return JSONResponse(
            status_code=202,
            content={"accepted": True, "message": "同步任务已启动，请通过状态接口查看进度"},
        )

    @app.post("/api/backup")
    def post_backup(wait: bool = Query(default=False)):
        if wait:
            return svc.backup_now("manual")
        svc.start_backup("manual")
        return JSONResponse(
            status_code=202,
            content={"accepted": True, "message": "备份任务已启动，请通过状态接口查看进度"},
        )

    # -------------------------------------------------------------- backups
    @app.get("/api/backups")
    def get_backups() -> dict[str, Any]:
        items = svc.list_backups()
        return {"items": items, "total": len(items)}

    @app.get("/api/backups/{backup_id}/download")
    def download_backup(backup_id: int):
        path, row = svc.get_backup_file(backup_id)
        return FileResponse(
            path,
            media_type="application/json; charset=utf-8",
            filename=row["filename"],
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/backups/{backup_id}")
    def delete_backup(backup_id: int) -> dict[str, Any]:
        svc.delete_backup(backup_id)
        return {"ok": True}

    # ----------------------------------------------------------------- logs
    @app.get("/api/logs")
    def get_logs(
        level: str | None = Query(default=None),
        source: str | None = Query(default=None),
        q: str | None = Query(default=None, max_length=200),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        items, total = svc.logs.query(
            level=level or None, source=source or None, search=q or None,
            limit=limit, offset=offset,
        )
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    @app.delete("/api/logs")
    def delete_logs() -> dict[str, Any]:
        svc.logs.clear()
        return {"ok": True}

    # --------------------------------------------------------------- events
    @app.get("/api/events")
    def get_events(
        calendar_id: str | None = Query(default=None),
        q: str | None = Query(default=None, max_length=200),
        recurring: bool | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
        date: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
        order: str = Query(default="desc", pattern=r"^(asc|desc)$"),
    ) -> dict[str, Any]:
        return svc.query_events(
            calendar_id=calendar_id or None, search=q or None,
            recurring=recurring, limit=limit, offset=offset,
            date=date or None, order=order,
        )

    @app.get("/api/events/days")
    def get_event_days(
        calendar_id: str | None = Query(default=None),
        q: str | None = Query(default=None, max_length=200),
        recurring: bool | None = Query(default=None),
        start: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
        end: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    ) -> dict[str, Any]:
        return svc.event_days(
            calendar_id=calendar_id or None, search=q or None,
            recurring=recurring, date_from=start or None, date_to=end or None,
        )

    return app
