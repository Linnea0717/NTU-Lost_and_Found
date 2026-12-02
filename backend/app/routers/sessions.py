"""販售場次（公開瀏覽）：api.md 第 6 節的場次列表、場次詳情、販售商品詳情。"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from psycopg.rows import DictRow

from .. import db, formats
from ..auth import optional_user
from ..errors import ApiError
from ..item_search import strip_or_none
from ..pagination import PageParams, page_params
from ..responses import ok, ok_page
from ..sales import fetch_active_sale
from ..sessions import (
    Phase,
    fetch_selling_item,
    fetch_session,
    list_selling_items,
    search_sessions,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])


def session_not_found() -> ApiError:
    return ApiError(404, "NOT_FOUND", "找不到此場次")


@router.get("")
def list_sessions(
    phase: Annotated[list[Phase], Query()] = [],
    authority_id: str | None = None,
    params: PageParams = Depends(page_params),
) -> dict[str, Any]:
    with db.transaction() as cur:
        rows, meta = search_sessions(cur, phase, strip_or_none(authority_id), params)
    return ok_page([formats.session_summary(r) for r in rows], meta)


@router.get("/{session_id}")
def get_session(session_id: str) -> dict[str, Any]:
    with db.transaction() as cur:
        session = fetch_session(cur, session_id)
        if session is None:
            raise session_not_found()
        items = list_selling_items(cur, session_id)
    return ok(formats.session_detail(session, items))


@router.get("/{session_id}/items/{item_id}")
def get_selling_item(
    session_id: str, item_id: str, user: DictRow | None = Depends(optional_user)
) -> dict[str, Any]:
    with db.transaction() as cur:
        item = fetch_selling_item(cur, session_id, item_id)
        if item is None:
            raise ApiError(404, "NOT_FOUND", "此場次沒有這件商品")
        if item["reserved_elsewhere"]:
            raise ApiError(404, "ITEM_RESERVED_ELSEWHERE", "此商品已在其他場次被預約")
        session = fetch_session(cur, session_id)
        if session is None:  # 兩次查詢之間場次被刪除（selling_item 隨之 CASCADE 刪除）
            raise session_not_found()
        my_sale = (
            fetch_active_sale(cur, session_id, item_id, user["user_id"])
            if user is not None and user["role"] == "member"
            else None
        )
    return ok(formats.selling_item_detail(item, session, my_sale))
