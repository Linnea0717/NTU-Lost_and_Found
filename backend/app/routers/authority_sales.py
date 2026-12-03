"""Authority 交易處理：api.md 7.4 的 /api/authority/sales（只接受 role = authority）。

Authority 只能查看與處理自己場次的交易；交易屬於哪個 Authority 以場次的 authority_id 判斷
（同建築物的其他 Authority 也無權限）。
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from psycopg import Cursor, sql
from psycopg.rows import DictRow

from .. import db, formats
from ..auth import require_role
from ..authority_sessions import check_session_owner, fetch_session_owner
from ..item_search import strip_or_none
from ..pagination import PageParams, page_params
from ..responses import ok, ok_page
from ..sales import (
    SaleStatusParam,
    confirm_payment,
    fetch_sale,
    register_pickup,
    search_sales,
    status_filter,
)

router = APIRouter(prefix="/authority/sales", tags=["authority sales"])

require_authority = require_role("authority")


def authority_sale(cur: Cursor[DictRow], sale_id: str) -> formats.Json:
    """剛處理完的交易（一定存在）的 AuthoritySale。"""
    row = fetch_sale(cur, sale_id, with_buyer=True)
    assert row is not None
    return formats.authority_sale(row)


@router.get("")
def list_authority_sales(
    session_id: str | None = None,
    status: Annotated[list[SaleStatusParam], Query()] = [],
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_authority),
) -> dict[str, Any]:
    """自己場次的交易，依 order_time 新到舊；status 可多選，任一值為 all 時不限狀態。

    帶 session_id 時只列該場次（不存在 404、不是自己的場次 403），status_counts 也只算該場次；
    空白的 session_id 視為未指定。status_counts 不受 status 篩選影響。
    """
    session_id = strip_or_none(session_id)
    scope: sql.Composable = sql.SQL("s.authority_id = %s")
    scope_args: list[Any] = [user["user_id"]]
    with db.transaction() as cur:
        if session_id is not None:
            check_session_owner(fetch_session_owner(cur, session_id), user)
            scope += sql.SQL(" AND sa.session_id = %s")
            scope_args.append(session_id)
        rows, meta = search_sales(
            cur, scope, scope_args, status_filter(status), params, with_buyer=True
        )
    return ok_page([formats.authority_sale(r) for r in rows], meta)


@router.post("/{sale_id}/confirm-payment")
def confirm_sale_payment(
    sale_id: str, user: DictRow = Depends(require_authority)
) -> dict[str, Any]:
    """確認付款：交易轉為 completed、物品轉為 sold（同一個 transaction）。"""
    with db.transaction() as cur:
        confirm_payment(cur, sale_id, user["user_id"])
        data = authority_sale(cur, sale_id)
    return ok(data)


@router.post("/{sale_id}/pickup")
def register_sale_pickup(
    sale_id: str, user: DictRow = Depends(require_authority)
) -> dict[str, Any]:
    """登記取貨時間（現在）；物品狀態維持 sold。"""
    with db.transaction() as cur:
        register_pickup(cur, sale_id, user["user_id"])
        data = authority_sale(cur, sale_id)
    return ok(data)
