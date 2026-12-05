"""逾期處理清單：api.md 7.2 的 GET /api/authority/overdue。

?list=sellable         拍賣會頁的逾期物品（OverdueItem）；帶 session_id 時為可加入該場次的物品
?list=overdue_pending  逾期待處理頁：尚未安排販售、也未決定處置的物品（OverdueItem）
?list=disposal         待處置頁的物品（DisposalItem）
"""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from psycopg.rows import DictRow

from .. import db, formats
from ..auth import require_role
from ..authority_sessions import check_session_owner, fetch_session_owner
from ..item_search import strip_or_none
from ..overdue import active_sessions_by_item, search_disposal, search_sellable
from ..pagination import PageParams, page_params
from ..responses import ok_page

router = APIRouter(prefix="/authority/overdue", tags=["authority overdue"])

require_authority = require_role("authority")


@router.get("")
def list_overdue(
    # list 是 Python 內建函式的名稱，參數改叫 list_，以 alias 對應 query string 的 ?list=
    list_: Annotated[Literal["sellable", "overdue_pending", "disposal"], Query(alias="list")],
    session_id: str | None = None,
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_authority),
) -> dict[str, Any]:
    """session_id 只用於 list=sellable，其他清單忽略。"""
    with db.transaction() as cur:
        if list_ == "disposal":
            rows, meta = search_disposal(cur, user["user_id"], params)
            return ok_page([formats.disposal_item(r) for r in rows], meta)

        if list_ == "overdue_pending":
            rows, meta = search_sellable(cur, user["user_id"], None, params, ("overdue_pending",))
            sessions = active_sessions_by_item(cur, [r["item_id"] for r in rows])
            return ok_page(
                [formats.overdue_item(r, sessions.get(r["item_id"], [])) for r in rows], meta
            )

        session_id = strip_or_none(session_id)
        # 條件運算式（A if 條件 else B）：有 session_id 時檢查並取得場次，否則為 None
        session = (
            check_session_owner(fetch_session_owner(cur, session_id), user)
            if session_id is not None
            else None
        )
        rows, meta = search_sellable(cur, user["user_id"], session, params)
        sessions = active_sessions_by_item(cur, [r["item_id"] for r in rows])
    return ok_page([formats.overdue_item(r, sessions.get(r["item_id"], [])) for r in rows], meta)
