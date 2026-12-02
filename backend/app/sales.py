"""交易（sales）：搶購預約、取消，以及 Sale 格式的查詢（交給 formats.sale()）。

Sale 的 authority 是場次的保管單位（付款與取貨的地方），payment_deadline 為 order_time + 7 天。

併行控制（api.md 第 6 節 concurrent control）：同一件物品最多一筆有效交易
（pending_payment 或 completed）。預約與取消都先鎖住物品（item 列的 FOR UPDATE），
同一物品的預約、取消與狀態變更因此依序執行；鎖的單位是物品而非 (item_id, session_id)，
物品同時上架在多個場次時一樣只有一人成功。若 sales 建有 partial unique index
sales_one_active_per_item（docs/index-proposal.md），撞 index 時同樣回 409（active_sale_guard）。
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Literal, get_args

from psycopg import Cursor, errors, sql
from psycopg.rows import DictRow

from .authority_sessions import listing_not_found, session_not_found
from .errors import ApiError
from .ids import next_id
from .item_status import change_status, derive_sale_flow_status, lock_item
from .pagination import ROW_CAP, PageParams, fetch_page

SaleStatus = Literal["pending_payment", "completed", "cancelled", "expired"]
# get_args 取出 Literal 列出的值：("pending_payment", "completed", "cancelled", "expired")
SALE_STATUSES: tuple[SaleStatus, ...] = get_args(SaleStatus)
# 列表的 ?status= 參數：交易狀態，或 all（不限狀態，前端篩選列的「全部狀態」）
SaleStatusParam = Literal[SaleStatus, "all"]

# 防止同一物品有兩筆有效交易的 partial unique index（docs/index-proposal.md）
ACTIVE_SALE_INDEX = "sales_one_active_per_item"

SALE_COLUMNS = sql.SQL(
    """
    sa.sale_id, sa.item_id, sa.session_id, s.start_time, s.end_time,
    si.selling_name, si.photo_url, si.price,
    i.type_id, t.name AS type_name,
    s.authority_id, au.user_name AS authority_name,
    a.building_id AS authority_building_id, ab.name AS authority_building_name,
    sa.order_time, sa.order_time + INTERVAL '7 days' AS payment_deadline,
    sa.pickup_time, sa.status
    """
)

SALE_FROM = sql.SQL(
    """
    FROM sales AS sa
    JOIN selling_item AS si ON si.item_id = sa.item_id AND si.session_id = sa.session_id
    JOIN selling_session AS s ON s.session_id = sa.session_id
    JOIN item AS i ON i.item_id = sa.item_id
    JOIN type AS t ON t.type_id = i.type_id
    JOIN authorities AS a ON a.user_id = s.authority_id
    JOIN users AS au ON au.user_id = s.authority_id
    JOIN building AS ab ON ab.building_id = a.building_id
    """
)

# 新到舊；sale_id 讓同一時間的交易順序固定
SALE_ORDER_BY = sql.SQL("sa.order_time DESC, sa.sale_id DESC")


def fetch_sale(cur: Cursor[DictRow], sale_id: str) -> DictRow | None:
    """單筆交易的 Sale 欄位。"""
    cur.execute(
        sql.SQL("SELECT {columns} {from_} WHERE sa.sale_id = %s").format(
            columns=SALE_COLUMNS, from_=SALE_FROM
        ),
        (sale_id,),
    )
    return cur.fetchone()


def fetch_active_sale(
    cur: Cursor[DictRow], session_id: str, item_id: str, buyer_user_id: str
) -> DictRow | None:
    """買家對此場次此商品的有效交易（pending_payment 或 completed），沒有時回傳 None。

    同一件物品最多一筆有效交易（預約時以 row lock 保證），因此至多一筆。
    """
    cur.execute(
        sql.SQL(
            """
            SELECT {columns} {from_}
            WHERE sa.session_id = %s AND sa.item_id = %s AND sa.buyer_user_id = %s
              AND sa.status IN ('pending_payment', 'completed')
            """
        ).format(columns=SALE_COLUMNS, from_=SALE_FROM),
        (session_id, item_id, buyer_user_id),
    )
    return cur.fetchone()


def search_sales(
    cur: Cursor[DictRow],
    scope: sql.Composable,
    scope_args: list[Any],
    statuses: tuple[SaleStatus, ...],
    params: PageParams,
) -> tuple[list[DictRow], dict[str, Any]]:
    """一頁的交易列表，meta 另附 status_counts。

    scope 為列表的範圍條件（可用 SALE_FROM 的別名），例如 sql.SQL("sa.buyer_user_id = %s")；
    statuses 為空時不限狀態。status_counts 只受 scope 影響、不受 statuses 篩選影響。
    """
    where = sql.SQL("WHERE ") + scope
    args = list(scope_args)
    if statuses:
        where += sql.SQL(" AND sa.status = ANY(%s)")
        args.append(list(statuses))
    rows, meta = fetch_page(cur, SALE_COLUMNS, SALE_FROM + where, args, SALE_ORDER_BY, params)
    meta["status_counts"] = status_counts(cur, scope, scope_args)
    return rows, meta


def status_counts(
    cur: Cursor[DictRow], scope: sql.Composable, scope_args: list[Any]
) -> dict[str, int]:
    """範圍內各 sales.status 的筆數，沒有交易的狀態為 0；與列表的 total 一樣以 ROW_CAP 為上限。"""
    cur.execute(
        sql.SQL("SELECT sa.status, COUNT(*) AS n {from_} WHERE {scope} GROUP BY sa.status").format(
            from_=SALE_FROM, scope=scope
        ),
        scope_args,
    )
    counted = {r["status"]: r["n"] for r in cur.fetchall()}
    return {status: min(counted.get(status, 0), ROW_CAP) for status in SALE_STATUSES}


# ---------- 預約與取消 ----------


def item_already_reserved() -> ApiError:
    return ApiError(409, "ITEM_ALREADY_RESERVED", "此物品已被其他人預約")


@contextmanager
def active_sale_guard() -> Iterator[None]:
    """包住 INSERT sales：撞到 ACTIVE_SALE_INDEX 時轉成 409 ITEM_ALREADY_RESERVED。

    row lock 已讓同一物品的預約依序執行，正常情況不會撞到；index 是 DB 層的最後防線，
    DB 沒有建立此 index 時這裡不會有作用。其他 UNIQUE（例如主鍵）照常拋出。
    """
    try:
        yield
    except errors.UniqueViolation as exc:
        if exc.diag.constraint_name == ACTIVE_SALE_INDEX:
            raise item_already_reserved() from exc
        raise


def fetch_reserve_target(cur: Cursor[DictRow], session_id: str, item_id: str) -> DictRow | None:
    """預約前的檢查資料：場次是否已開始、已結束（以 DB 的 now() 判斷，邊界與
    sessions.SESSION_FROM 的 phase 相同），以及物品是否上架在此場次。場次不存在時回傳 None。"""
    cur.execute(
        """
        SELECT now() >= s.start_time AS started,
               now() >= s.end_time AS ended,
               EXISTS (
                   SELECT 1 FROM selling_item AS si
                   WHERE si.session_id = s.session_id AND si.item_id = %s
               ) AS listed
        FROM selling_session AS s
        WHERE s.session_id = %s
        """,
        (item_id, session_id),
    )
    return cur.fetchone()


def reserve(cur: Cursor[DictRow], session_id: str, item_id: str, buyer_user_id: str) -> str:
    """預約此場次的商品，回傳新交易的 sale_id；呼叫端在同一個 transaction 內 commit。

    1. 鎖住物品：同一物品的其他預約在此等待，前一筆 commit 後才讀到新狀態
    2. 場次須進行中（422 SESSION_NOT_STARTED／SESSION_ENDED），物品須上架在此場次（404）
    3. 重新推導物品狀態，須為 selling（409 ITEM_ALREADY_RESERVED）。先推導是因為排程
       start_sessions 每分鐘執行，場次剛開始時物品可能仍是 pending_sale
    4. INSERT sales，物品轉為 pending_payment
    """
    item = lock_item(cur, item_id)
    session = fetch_reserve_target(cur, session_id, item_id)
    if session is None:
        raise session_not_found()
    if item is None or not session["listed"]:
        raise listing_not_found()
    if not session["started"]:
        raise ApiError(422, "SESSION_NOT_STARTED", "場次尚未開始")
    if session["ended"]:
        raise ApiError(422, "SESSION_ENDED", "場次已結束")

    if derive_sale_flow_status(cur, item_id) != "selling":
        raise item_already_reserved()

    sale_id = next_id(cur, "sales", "sale_id", "SALE", 5)
    # order_time 取執行當下（取得鎖之後）的時間，而非 transaction 開始時的 now()
    with active_sale_guard():
        cur.execute(
            """
            INSERT INTO sales (sale_id, item_id, session_id, buyer_user_id, order_time, status)
            VALUES (%s, %s, %s, %s, clock_timestamp(), 'pending_payment')
            """,
            (sale_id, item_id, session_id, buyer_user_id),
        )
    change_status(cur, item_id, "pending_payment")
    return sale_id


def cancel(cur: Cursor[DictRow], sale_id: str, buyer_user_id: str) -> None:
    """取消買家自己的 pending_payment 交易，並重新推導物品狀態。

    不存在回 404；不是自己的交易回 403；不是 pending_payment 回 409 INVALID_SALE_STATUS。
    先鎖物品再讀交易狀態（與預約、確認付款同一把鎖），避免與確認付款或逾期同時改到同一筆交易。
    """
    cur.execute("SELECT item_id, buyer_user_id FROM sales WHERE sale_id = %s", (sale_id,))
    sale = cur.fetchone()
    if sale is None:
        raise ApiError(404, "NOT_FOUND", "找不到此交易")
    if sale["buyer_user_id"] != buyer_user_id:
        raise ApiError(403, "FORBIDDEN", "沒有權限")

    lock_item(cur, sale["item_id"])
    cur.execute(
        """
        UPDATE sales SET status = 'cancelled'
        WHERE sale_id = %s AND status = 'pending_payment'
        """,
        (sale_id,),
    )
    if cur.rowcount == 0:
        raise ApiError(409, "INVALID_SALE_STATUS", "只能取消待付款的預約")
    derive_sale_flow_status(cur, sale["item_id"])
