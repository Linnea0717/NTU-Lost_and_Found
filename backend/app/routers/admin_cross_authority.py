"""Admin 跨單位查詢：api.md 8.3 的 /api/admin/items 與 /api/admin/sales（只接受 role = admin）。

只提供查詢，物品與交易的狀態變更仍由負責的 Authority 操作。查詢與回傳格式沿用 Authority 的
物品管理（7.1）與交易處理（7.4），差別只在不限定保管單位。
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from psycopg import sql
from psycopg.rows import DictRow

from .. import db, formats
from ..auth import require_role
from ..authority_items import build_detail, fetch_detail_row, require_item
from ..item_search import (
    ItemFilters,
    MultiValue,
    admin_item_filters,
    non_blank,
    search_items,
    strip_or_none,
)
from ..pagination import PageParams, page_params
from ..responses import ok, ok_page
from ..sales import SaleStatusParam, search_sales, status_filter

router = APIRouter(prefix="/admin", tags=["admin"])

require_admin = require_role("admin")


@router.get("/items")
def list_items(
    filters: ItemFilters = Depends(admin_item_filters),
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_admin),
) -> dict[str, Any]:
    """篩選參數同 GET /api/items，另加可多選的 authority_id；不帶時含所有單位、所有狀態。"""
    with db.transaction() as cur:
        rows, meta = search_items(cur, filters, params)
    return ok_page([formats.item_summary(r) for r in rows], meta)


@router.get("/items/{item_id}")
def get_item(item_id: str, user: DictRow = Depends(require_admin)) -> dict[str, Any]:
    with db.transaction() as cur:
        row = require_item(fetch_detail_row(cur, item_id))
        data = build_detail(cur, row)
    return ok(data)


@router.get("/sales")
def list_sales(
    session_id: str | None = None,
    authority_id: MultiValue = [],
    buyer_user_id: str | None = None,
    status: Annotated[list[SaleStatusParam], Query()] = [],
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_admin),
) -> dict[str, Any]:
    """所有單位的交易，依 order_time 新到舊；各條件之間為 AND，空白的值視為未指定。

    交易屬於哪個 Authority 以場次的 authority_id 判斷（同 7.4）。status 的用法與
    status_counts 同 GET /api/authority/sales：status_counts 受其他篩選影響、不受 status 影響。
    指定的場次或使用者不存在時回空列表。
    """
    session = strip_or_none(session_id)
    authority_ids = non_blank(authority_id)
    buyer = strip_or_none(buyer_user_id)

    # 每個條件都是固定的 SQL 片段（可用 sales.SALE_FROM 的別名），值以 %s 參數傳入
    conditions: list[sql.Composable] = []
    args: list[Any] = []
    if session is not None:
        conditions.append(sql.SQL("sa.session_id = %s"))
        args.append(session)
    if authority_ids:
        conditions.append(sql.SQL("s.authority_id = ANY(%s)"))
        args.append(list(authority_ids))
    if buyer is not None:
        conditions.append(sql.SQL("sa.buyer_user_id = %s"))
        args.append(buyer)
    # search_sales 一定會加上 WHERE；沒有條件時以 TRUE 代表不限範圍
    scope = sql.SQL(" AND ").join(conditions) if conditions else sql.SQL("TRUE")

    with db.transaction() as cur:
        rows, meta = search_sales(cur, scope, args, status_filter(status), params, with_buyer=True)
    return ok_page([formats.authority_sale(r) for r in rows], meta)
