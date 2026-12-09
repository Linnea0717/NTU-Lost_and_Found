"""FastAPI 進入點：/api/* 由 routers 處理，其餘路徑提供 frontend/ 靜態檔。

啟動（repo 根目錄）：uvicorn backend.app.main:app --reload
"""

import logging
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db, events, scheduler
from .config import REPO_ROOT, get_settings
from .errors import ApiError, FieldErrors, validation_failed
from .routers import (
    admin_catalog,
    admin_cross_authority,
    admin_jobs,
    admin_logs,
    admin_users,
    auth,
    authority_items,
    authority_overdue,
    authority_sales,
    authority_sessions,
    catalog,
    items,
    me,
    me_claims,
    me_sales,
    sessions,
    tracks,
)

FRONTEND_DIR = REPO_ROOT / "frontend"


class FrontendFiles(StaticFiles):
    """frontend/ 的靜態檔，回應加上 Cache-Control: no-cache。

    沒有這個標頭時，瀏覽器會自行沿用快取的 JS、CSS，前端更新後要強制重新整理才看得到；
    no-cache 讓瀏覽器每次以 ETag 向伺服器確認，檔案沒變時回 304，不重新下載。
    """

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response

# pydantic 錯誤類型 → 中文訊息；{} 內填入該錯誤的限制值（例如 min_length）。
# 未列出的類型顯示「格式錯誤」，確保 message 都能直接顯示給使用者。
VALIDATION_MESSAGES = {
    "missing": "必填",
    "int_type": "須為整數",
    "int_parsing": "須為整數",
    "int_from_float": "須為整數",
    "float_parsing": "須為數字",
    "bool_parsing": "須為 true 或 false",
    "string_type": "須為字串",
    "list_type": "須為陣列",
    "datetime_parsing": "時間格式錯誤",
    "datetime_from_date_parsing": "時間格式錯誤",
    "date_parsing": "日期格式錯誤",
    "date_from_datetime_parsing": "日期格式錯誤",
    "json_invalid": "JSON 格式錯誤",
    "enum": "不是允許的值",
    "literal_error": "不是允許的值",
    "greater_than": "須大於 {gt}",
    "greater_than_equal": "須大於或等於 {ge}",
    "less_than": "須小於 {lt}",
    "less_than_equal": "須小於或等於 {le}",
    "string_too_short": "至少 {min_length} 個字元",
    "string_too_long": "最多 {max_length} 個字元",
    "too_short": "至少 {min_length} 項",
    "too_long": "最多 {max_length} 項",
}
REQUEST_LOCATIONS = {"body", "query", "path", "header", "cookie"}

HTTP_ERROR_CODES = {
    400: ("BAD_REQUEST", "請求格式錯誤"),
    401: ("UNAUTHORIZED", "請先登入"),
    403: ("FORBIDDEN", "沒有權限"),
    404: ("NOT_FOUND", "找不到資源"),
    405: ("METHOD_NOT_ALLOWED", "不支援此操作"),
}


def error_response(
    status: int,
    code: str,
    message: str,
    errors: FieldErrors | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {"success": False, "message": message, "code": code}
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, headers=headers)


def validation_message(err: dict[str, Any]) -> str:
    ctx = err.get("ctx", {})
    if err.get("type") == "value_error":
        # 自訂 validator raise ValueError("訊息") 時，直接使用該訊息
        return str(ctx.get("error", "格式錯誤"))
    template = VALIDATION_MESSAGES.get(err.get("type", ""), "格式錯誤")
    return template.format(**ctx)


def field_errors(exc: RequestValidationError) -> FieldErrors:
    """把 pydantic 的錯誤清單整理成 {欄位名稱: [訊息, ...]}。

    loc 例如 ("query", "page_size")、("body", "colors", 0)；取來源之後的第一層欄位名稱，
    與前端表單的欄位名稱對應。
    """
    errors: FieldErrors = {}
    for err in exc.errors():
        loc = list(err.get("loc", ()))
        if loc and loc[0] in REQUEST_LOCATIONS:
            loc = loc[1:]
        if err.get("type") == "json_invalid" or not loc:
            field = "body"
        else:
            field = str(loc[0])
        errors.setdefault(field, []).append(validation_message(err))
    return errors


# 以下 handler 的 exc 型別宣告為 Exception（FastAPI 的規定），
# assert isinstance 讓型別檢查器知道實際的例外類別，執行時不會失敗。


async def handle_api_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return error_response(exc.status, exc.code, exc.message, exc.errors)


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    err = validation_failed(field_errors(exc))
    return error_response(err.status, err.code, err.message, err.errors)


async def handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    """Starlette 的 HTTPException：不存在的路徑、不支援的 method，或程式中 raise 的。"""
    assert isinstance(exc, StarletteHTTPException)
    code, message = HTTP_ERROR_CODES.get(exc.status_code, ("HTTP_ERROR", "請求失敗"))
    # 沒有自訂 detail 時，detail 是英文的預設片語（例如 "Not Found"），改用中文訊息
    if isinstance(exc.detail, str) and exc.detail != HTTPStatus(exc.status_code).phrase:
        message = exc.detail
    return error_response(exc.status_code, code, message, headers=exc.headers)


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # 不回傳例外內容；traceback 仍會由 uvicorn 印在 log
    return error_response(500, "INTERNAL_ERROR", "伺服器發生錯誤，請稍後再試")


def configure_logging() -> None:
    """uvicorn 只設定自己的 logger；讓 backend.app 的 INFO（排程處理的筆數、未設定 SMTP 時
    的通知信內容）也印在 console。"""
    app_logger = logging.getLogger("backend.app")
    if not app_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s - %(message)s"))
        app_logger.addHandler(handler)
        app_logger.setLevel(logging.INFO)


# lifespan：yield 之前在伺服器啟動時執行，之後在關閉時執行
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    for name, value in (
        ("JWT_SECRET", settings.jwt_secret),
        ("CLAIM_CODE_SECRET", settings.claim_code_secret),
    ):
        if not value:
            raise RuntimeError(f"{name} 未設定：在 .env 填入任意長隨機字串（至少 32 bytes）")
    configure_logging()
    db.open_pool()
    if settings.scheduler_enabled:
        scheduler.start_scheduler()
    yield
    scheduler.shutdown_scheduler()  # 等執行中的排程結束，才關閉連線池
    db.close_pool()
    events.close_client()


def create_app(extra_routers: Sequence[APIRouter] = ()) -> FastAPI:
    """extra_routers 供測試掛上額外路由；必須在靜態檔之前註冊，否則會被 "/" 攔截。"""
    app = FastAPI(title="NTU Lost & Found", lifespan=lifespan)

    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)

    app.include_router(catalog.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(me.router, prefix="/api")
    app.include_router(me_claims.router, prefix="/api")
    app.include_router(me_sales.router, prefix="/api")
    app.include_router(tracks.router, prefix="/api")
    app.include_router(items.router, prefix="/api")
    app.include_router(sessions.router, prefix="/api")
    app.include_router(authority_items.router, prefix="/api")
    app.include_router(authority_sessions.router, prefix="/api")
    app.include_router(authority_overdue.router, prefix="/api")
    app.include_router(authority_sales.router, prefix="/api")
    app.include_router(admin_jobs.router, prefix="/api")
    app.include_router(admin_users.router, prefix="/api")
    app.include_router(admin_catalog.router, prefix="/api")
    app.include_router(admin_logs.router, prefix="/api")
    app.include_router(admin_cross_authority.router, prefix="/api")
    for router in extra_routers:
        app.include_router(router)

    # 放在最後：前面的路由都沒有對應時，才當作 frontend/ 的檔案
    app.mount("/", FrontendFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    return app


app = create_app()
