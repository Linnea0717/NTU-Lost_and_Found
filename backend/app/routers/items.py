"""遺失物查詢與保管單位（公開）：api.md 第 4 節。"""

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends

from .. import db, events, formats
from ..errors import ApiError
from ..events import EventContext, event_context
from ..item_search import ItemFilters, fetch_item, item_filters, search_items
from ..pagination import PageParams, page_params
from ..responses import ok, ok_page

router = APIRouter(tags=["items"])


@router.get("/items")
def list_items(
    background: BackgroundTasks,
    filters: ItemFilters = Depends(item_filters),
    params: PageParams = Depends(page_params),
    ctx: EventContext = Depends(event_context),
) -> dict[str, Any]:
    with db.transaction() as cur:
        rows, meta = search_items(cur, filters, params)
    if filters.has_conditions:
        # 回應送出後才寫入 MongoDB；result_count 為符合條件的總數（超過 1000 筆時為 1000）
        background.add_task(events.write_event, events.search_event(ctx, filters, meta["total"]))
    return ok_page([formats.item_summary(r) for r in rows], meta)


@router.get("/items/{item_id}")
def get_item(item_id: str) -> dict[str, Any]:
    with db.transaction() as cur:
        row = fetch_item(cur, item_id)
    if row is None:
        raise ApiError(404, "NOT_FOUND", "找不到此物品")
    return ok(formats.item_detail(row))


@router.get("/authorities/{authority_id}")
def get_authority(authority_id: str) -> dict[str, Any]:
    """停用的 Authority 照常回傳：停用前登錄的物品仍以它為保管單位。"""
    with db.transaction() as cur:
        # JOIN authorities：Member、Admin 的 user_id 查不到，回 404
        cur.execute(
            """
            SELECT u.user_id, u.user_name, u.email, u.phone_number,
                   a.building_id, b.name AS building_name
            FROM authorities AS a
            JOIN users AS u ON u.user_id = a.user_id
            JOIN building AS b ON b.building_id = a.building_id
            WHERE a.user_id = %s
            """,
            (authority_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "找不到此保管單位")
    return ok(formats.authority(row))
