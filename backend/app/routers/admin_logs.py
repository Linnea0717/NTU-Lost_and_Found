"""Admin 系統紀錄：api.md 8.5 的 GET /api/admin/logs（只接受 role = admin）。"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from psycopg.rows import DictRow

from .. import db, formats
from ..auth import require_role
from ..logs import LogType, search_logs
from ..pagination import PageParams, page_params
from ..responses import ok_page

router = APIRouter(prefix="/admin", tags=["admin"])

require_admin = require_role("admin")


@router.get("/logs")
def list_logs(
    # type 是 Python 內建函式的名稱，參數改叫 type_，以 alias 對應 query string 的 ?type=
    type_: Annotated[LogType | None, Query(alias="type")] = None,
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_admin),
) -> dict[str, Any]:
    """不帶 type 時列出全部類型。"""
    with db.transaction() as cur:
        rows, meta = search_logs(cur, type_, params)
    return ok_page([formats.log_entry(r) for r in rows], meta)
