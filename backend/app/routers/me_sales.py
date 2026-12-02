"""我的預約與交易：api.md 第 6 節的 /api/me/sales（只接受 Member）。"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from psycopg import sql
from psycopg.rows import DictRow

from .. import db, formats
from ..auth import require_role
from ..pagination import PageParams, page_params
from ..responses import ok, ok_page
from ..sales import SaleStatus, SaleStatusParam, cancel, fetch_sale, search_sales

router = APIRouter(prefix="/me/sales", tags=["me"])

require_member = require_role("member")


@router.get("")
def list_my_sales(
    status: Annotated[list[SaleStatusParam], Query()] = [],
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_member),
) -> dict[str, Any]:
    """依 order_time 新到舊；status 可多選，任一值為 all 時不限狀態。"""
    # 任一值為 all 時不限狀態（空 tuple）；否則逐一取出值，略過 all 只是讓型別檢查器確認剩下的都是 SaleStatus
    statuses: tuple[SaleStatus, ...] = (
        () if "all" in status else tuple(s for s in status if s != "all")
    )
    with db.transaction() as cur:
        rows, meta = search_sales(
            cur, sql.SQL("sa.buyer_user_id = %s"), [user["user_id"]], statuses, params
        )
    return ok_page([formats.sale(r) for r in rows], meta)


@router.post("/{sale_id}/cancel")
def cancel_my_sale(sale_id: str, user: DictRow = Depends(require_member)) -> dict[str, Any]:
    """取消自己待付款的預約；物品依 api.md 第 6 節「物品的販售狀態」重新推導。"""
    with db.transaction() as cur:
        cancel(cur, sale_id, user["user_id"])
        sale = fetch_sale(cur, sale_id)
    assert sale is not None
    return ok(formats.sale(sale))
