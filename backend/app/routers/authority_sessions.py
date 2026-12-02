"""Authority 場次與上架：api.md 7.3 的 /api/authority/sessions。

只接受 role = authority；每個場次只有建立它的 Authority 可以查看與操作。場次開始後
（start_time ≤ now()）不能再修改時間、刪除、上下架或修改刊登，回 409 SESSION_LOCKED。
上架、下架與刪除場次後，以 derive_sale_flow_status() 重新推導物品狀態（api.md 第 6 節）。
照片上傳（PUT .../photo）另見 ticket 07。
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from psycopg import Cursor
from psycopg.rows import DictRow
from pydantic import BaseModel

from .. import db, formats
from ..auth import require_role
from ..authority_items import check_owner
from ..authority_sessions import (
    LISTABLE_STATUSES,
    check_session_owner,
    fetch_sell_terms,
    fetch_session_owner,
    check_session_times,
    earliest_preserve_deadline,
    is_listed,
    listing_not_found,
    lock_session,
    lock_session_items,
    require_before_preserve_deadline,
    require_not_started,
    session_detail,
)
from ..errors import ApiError
from ..fields import Price, SellingName
from ..ids import next_id
from ..item_status import derive_sale_flow_status, lock_item, require_status
from ..pagination import PageParams, page_params
from ..responses import ok, ok_page
from ..sessions import Phase, fetch_selling_item, search_sessions
from ..timezone import TaipeiDatetime

router = APIRouter(prefix="/authority/sessions", tags=["authority sessions"])

require_authority = require_role("authority")


class SessionBody(BaseModel):
    start_time: TaipeiDatetime
    end_time: TaipeiDatetime


class ListingBody(BaseModel):
    """上架；photo_url 一律為 NULL，照片另以 photo endpoint 上傳。"""

    item_id: str
    selling_name: SellingName
    price: Price


class ListingUpdateBody(BaseModel):
    selling_name: SellingName
    price: Price


def selling_item_summary(cur: Cursor[DictRow], session_id: str, item_id: str) -> formats.Json:
    """剛寫入的上架商品（一定存在）的 SellingItemSummary。"""
    row = fetch_selling_item(cur, session_id, item_id)
    assert row is not None
    return formats.selling_item_summary(row)


# ---------- 場次 ----------


@router.get("")
def list_sessions(
    phase: Annotated[list[Phase], Query()] = [],
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_authority),
) -> dict[str, Any]:
    with db.transaction() as cur:
        rows, meta = search_sessions(cur, phase, user["user_id"], params)
    return ok_page([formats.session_summary(r) for r in rows], meta)


@router.post("", status_code=201)
def create_session(body: SessionBody, user: DictRow = Depends(require_authority)) -> dict[str, Any]:
    with db.transaction() as cur:
        check_session_times(cur, body.start_time, body.end_time)
        session_id = next_id(cur, "selling_session", "session_id", "SESSION", 5)
        cur.execute(
            """
            INSERT INTO selling_session (session_id, authority_id, start_time, end_time)
            VALUES (%s, %s, %s, %s)
            """,
            (session_id, user["user_id"], body.start_time, body.end_time),
        )
        data = session_detail(cur, session_id)
    return ok(data)


@router.get("/{session_id}")
def get_session(session_id: str, user: DictRow = Depends(require_authority)) -> dict[str, Any]:
    """場次管理頁：列出此場次所有上架的物品，包含在其他場次已被預約者。"""
    with db.transaction() as cur:
        check_session_owner(fetch_session_owner(cur, session_id), user)
        data = session_detail(cur, session_id)
    return ok(data)


@router.put("/{session_id}")
def update_session(
    session_id: str, body: SessionBody, user: DictRow = Depends(require_authority)
) -> dict[str, Any]:
    """修改場次時間。開始時間仍在未來，上架物品維持 pending_sale 或 selling，不必重新推導狀態。

    新的 start_time 須早於已上架物品的 preserve_deadline（與上架時的檢查一致），
    否則 422 PRESERVE_DEADLINE_PASSED。
    """
    with db.transaction() as cur:
        session = check_session_owner(lock_session(cur, session_id), user)
        require_not_started(session)
        check_session_times(cur, body.start_time, body.end_time)
        require_before_preserve_deadline(
            body.start_time, earliest_preserve_deadline(cur, session_id)
        )
        cur.execute(
            "UPDATE selling_session SET start_time = %s, end_time = %s WHERE session_id = %s",
            (body.start_time, body.end_time, session_id),
        )
        data = session_detail(cur, session_id)
    return ok(data)


@router.delete("/{session_id}")
def delete_session(session_id: str, user: DictRow = Depends(require_authority)) -> dict[str, Any]:
    """刪除場次，selling_item 隨之刪除（ON DELETE CASCADE），再逐件重新推導物品狀態。

    場次尚未開始，不會有交易；sales 對 selling_item 為 RESTRICT，萬一有交易時 DELETE 失敗並 rollback。
    """
    with db.transaction() as cur:
        session = check_session_owner(lock_session(cur, session_id), user)
        require_not_started(session)
        item_ids = lock_session_items(cur, session_id)
        cur.execute("DELETE FROM selling_session WHERE session_id = %s", (session_id,))
        for item_id in item_ids:
            derive_sale_flow_status(cur, item_id)
    return ok(None)


# ---------- 上架商品 ----------


@router.post("/{session_id}/items", status_code=201)
def list_item(
    session_id: str, body: ListingBody, user: DictRow = Depends(require_authority)
) -> dict[str, Any]:
    """上架物品。檢查順序同 api.md 7.3：保管單位、物品狀態、類別、場次未開始、未重複上架、保存期限。"""
    with db.transaction() as cur:
        session = check_session_owner(lock_session(cur, session_id), user)
        item = check_owner(lock_item(cur, body.item_id), user)
        require_status(item, *LISTABLE_STATUSES)
        terms = fetch_sell_terms(cur, body.item_id)
        if terms["overdue_action"] != "sell":
            raise ApiError(422, "ITEM_NOT_SELLABLE", "此類別的物品不可販售")
        require_not_started(session)
        if is_listed(cur, session_id, body.item_id):
            raise ApiError(409, "ALREADY_LISTED", "此物品已上架在此場次")
        require_before_preserve_deadline(session["start_time"], terms["preserve_deadline"])

        cur.execute(
            """
            INSERT INTO selling_item (item_id, session_id, selling_name, photo_url, price)
            VALUES (%s, %s, %s, NULL, %s)
            """,
            (body.item_id, session_id, body.selling_name, body.price),
        )
        derive_sale_flow_status(cur, body.item_id)
        data = selling_item_summary(cur, session_id, body.item_id)
    return ok(data)


@router.put("/{session_id}/items/{item_id}")
def update_listing(
    session_id: str,
    item_id: str,
    body: ListingUpdateBody,
    user: DictRow = Depends(require_authority),
) -> dict[str, Any]:
    """修改刊登名稱與價格；不影響物品狀態。"""
    with db.transaction() as cur:
        session = check_session_owner(lock_session(cur, session_id), user)
        require_not_started(session)
        cur.execute(
            """
            UPDATE selling_item SET selling_name = %s, price = %s
            WHERE session_id = %s AND item_id = %s
            """,
            (body.selling_name, body.price, session_id, item_id),
        )
        if cur.rowcount == 0:
            raise listing_not_found()
        data = selling_item_summary(cur, session_id, item_id)
    return ok(data)


@router.delete("/{session_id}/items/{item_id}")
def delist_item(
    session_id: str, item_id: str, user: DictRow = Depends(require_authority)
) -> dict[str, Any]:
    """下架物品，再重新推導物品狀態（可能維持 pending_sale／selling，或回到 overdue_pending 等）。"""
    with db.transaction() as cur:
        session = check_session_owner(lock_session(cur, session_id), user)
        require_not_started(session)
        if lock_item(cur, item_id) is None:
            raise listing_not_found()
        cur.execute(
            "DELETE FROM selling_item WHERE session_id = %s AND item_id = %s",
            (session_id, item_id),
        )
        if cur.rowcount == 0:
            raise listing_not_found()
        derive_sale_flow_status(cur, item_id)
    return ok(None)
