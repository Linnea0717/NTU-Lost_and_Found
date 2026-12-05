"""Authority 場次與上架（api.md 7.3）的查詢與檢查；endpoint 在 routers/authority_sessions.py。

寫入的 transaction 先鎖場次、再鎖物品（固定順序，避免兩個 transaction 互相等待對方的鎖）：

    with db.transaction() as cur:
        session = check_session_owner(lock_session(cur, session_id), user)  # 404 / 403
        require_not_started(session)                                       # 409 SESSION_LOCKED
        item = check_owner(lock_item(cur, item_id), user)
        ...                                                                # 改 selling_item
        derive_sale_flow_status(cur, item_id)                              # 重新推導物品狀態

場次是否已開始以 DB 的 now() 判斷（started 欄位），與 phase 的計算一致。
"""

from datetime import datetime

from psycopg import Cursor, sql
from psycopg.rows import DictRow

from . import formats
from .errors import ApiError, FieldErrors, validation_failed
from .item_status import PRESERVE_DEADLINE, ItemStatus
from .sessions import fetch_session, list_selling_items

# 可以上架的物品狀態：逾期待處理，或已在其他場次待售、販售中
LISTABLE_STATUSES: tuple[ItemStatus, ...] = ("overdue_pending", "pending_sale", "selling")


def session_not_found() -> ApiError:
    return ApiError(404, "NOT_FOUND", "找不到此場次")


def listing_not_found() -> ApiError:
    return ApiError(404, "NOT_FOUND", "此場次沒有這件商品")


def lock_session(cur: Cursor[DictRow], session_id: str) -> DictRow | None:
    """鎖住場次（FOR UPDATE）並回傳 session_id、authority_id、start_time、started。

    鎖住後，同一場次的其他修改、刪除與上架在此等待，不會依舊的時間通過「尚未開始」的檢查。
    """
    cur.execute(
        """
        SELECT session_id, authority_id, start_time, now() >= start_time AS started
        FROM selling_session
        WHERE session_id = %s
        FOR UPDATE
        """,
        (session_id,),
    )
    return cur.fetchone()


def fetch_session_owner(cur: Cursor[DictRow], session_id: str) -> DictRow | None:
    """不加鎖的 session_id、authority_id、start_time，供只讀的查詢檢查權限。"""
    cur.execute(
        "SELECT session_id, authority_id, start_time FROM selling_session WHERE session_id = %s",
        (session_id,),
    )
    return cur.fetchone()


def check_session_owner(session: DictRow | None, user: DictRow) -> DictRow:
    """場次不存在回 404；不是登入者的場次回 403（同建築物的 Authority 也一樣）。"""
    if session is None:
        raise session_not_found()
    if session["authority_id"] != user["user_id"]:
        raise ApiError(403, "FORBIDDEN", "沒有權限")
    return session


def require_not_started(session: DictRow) -> None:
    """場次開始後不能修改、刪除、上下架：409 SESSION_LOCKED。"""
    if session["started"]:
        raise ApiError(409, "SESSION_LOCKED", "場次已開始，無法修改")


def fetch_sell_terms(cur: Cursor[DictRow], item_id: str) -> DictRow:
    """物品類別的 overdue_action 與 preserve_deadline（類別沒有 sell_rule 時為 NULL）。"""
    cur.execute(
        sql.SQL(
            """
            SELECT t.overdue_action, {preserve_deadline} AS preserve_deadline
            FROM item AS i
            JOIN type AS t ON t.type_id = i.type_id
            LEFT JOIN sell_rule AS sr ON sr.type_id = i.type_id
            WHERE i.item_id = %s
            """
        ).format(preserve_deadline=PRESERVE_DEADLINE),
        (item_id,),
    )
    row = cur.fetchone()
    assert row is not None  # 呼叫端已鎖住此物品，物品一定存在
    return row


def earliest_preserve_deadline(cur: Cursor[DictRow], session_id: str) -> datetime | None:
    """場次內已上架物品中最早的 preserve_deadline；沒有物品或都沒有保存期限時為 None。"""
    cur.execute(
        sql.SQL(
            """
            SELECT MIN({preserve_deadline}) AS deadline
            FROM selling_item AS si
            JOIN item AS i ON i.item_id = si.item_id
            JOIN type AS t ON t.type_id = i.type_id
            LEFT JOIN sell_rule AS sr ON sr.type_id = i.type_id
            WHERE si.session_id = %s
            """
        ).format(preserve_deadline=PRESERVE_DEADLINE),
        (session_id,),
    )
    row = cur.fetchone()
    assert row is not None  # MIN() 沒有符合的列時仍回傳一列 NULL
    deadline: datetime | None = row["deadline"]
    return deadline


def require_before_preserve_deadline(start_time: datetime, deadline: datetime | None) -> None:
    """場次須在保存期限之前開始，否則 422 PRESERVE_DEADLINE_PASSED；沒有保存期限時不限制。

    上架時傳入該物品的保存期限，修改場次時間時傳入場次內最早的保存期限。
    """
    if deadline is not None and start_time >= deadline:
        raise ApiError(422, "PRESERVE_DEADLINE_PASSED", "場次開始時物品已超過保存期限")


def check_session_times(cur: Cursor[DictRow], start_time: datetime, end_time: datetime) -> None:
    """start_time 須晚於現在、end_time 須晚於 start_time，否則 422，errors 列出有問題的欄位。

    「現在」取 DB 的 now()，與 SESSION_LOCKED（lock_session 的 started）以同一個時鐘判斷。
    """
    cur.execute("SELECT now() AS now")
    row = cur.fetchone()
    assert row is not None
    errors: FieldErrors = {}
    if start_time <= row["now"]:
        errors["start_time"] = ["開始時間須晚於現在"]
    if end_time <= start_time:
        errors["end_time"] = ["結束時間須晚於開始時間"]
    if errors:
        raise validation_failed(errors)


def is_listed(cur: Cursor[DictRow], session_id: str, item_id: str) -> bool:
    cur.execute(
        "SELECT EXISTS (SELECT 1 FROM selling_item WHERE session_id = %s AND item_id = %s) AS e",
        (session_id, item_id),
    )
    row = cur.fetchone()
    assert row is not None
    return bool(row["e"])


def fetch_listing_photo_url(cur: Cursor[DictRow], session_id: str, item_id: str) -> str | None:
    """上架商品目前的 photo_url；此場次沒有這件商品時 404。

    呼叫端已鎖住場次，同一場次的其他寫入在場次鎖等待，此處不另外鎖 selling_item。
    """
    cur.execute(
        "SELECT photo_url FROM selling_item WHERE session_id = %s AND item_id = %s",
        (session_id, item_id),
    )
    row = cur.fetchone()
    if row is None:
        raise listing_not_found()
    url: str | None = row["photo_url"]
    return url


def lock_session_items(cur: Cursor[DictRow], session_id: str) -> list[str]:
    """鎖住場次內所有上架的物品（依 item_id 順序），回傳 item_id 清單。"""
    cur.execute(
        """
        SELECT i.item_id
        FROM item AS i
        WHERE i.item_id IN (SELECT item_id FROM selling_item WHERE session_id = %s)
        ORDER BY i.item_id
        FOR UPDATE
        """,
        (session_id,),
    )
    return [r["item_id"] for r in cur.fetchall()]


def session_detail(cur: Cursor[DictRow], session_id: str) -> formats.Json:
    """Authority 視角的 SessionDetail：items 列出所有上架的物品，包含在其他場次已被預約者。

    item_count 與公開端相同（SessionSummary 的定義），不計入在其他場次已被預約的物品。
    """
    session = fetch_session(cur, session_id)
    if session is None:
        raise session_not_found()
    items = list_selling_items(cur, session_id, include_reserved_elsewhere=True)
    return formats.session_detail(session, items)
