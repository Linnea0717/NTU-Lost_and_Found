"""交易（sales）：搶購預約、取消、確認付款、登記取貨，以及 Sale／AuthoritySale 格式的查詢
（交給 formats.sale()、formats.authority_sale()）。

Sale 的 authority 是場次的保管單位（付款與取貨的地方），payment_deadline 為 order_time + 7 天。
AuthoritySale 另含買家的聯絡資料，只在 Authority API 查詢（with_buyer=True）。

併行控制（api.md 第 6 節 concurrent control）：同一件物品最多一筆有效交易
（pending_payment 或 completed）。預約、取消與確認付款都先鎖住物品（item 列的 FOR UPDATE），
再寫入或更新交易列，同一物品的這些操作與狀態變更因此依序執行。改交易狀態的程式（含排程
expire_sales）都須依「物品 → 交易」的順序取得鎖，順序相反會互相 deadlock。
鎖的單位是物品而非 (item_id, session_id)，物品同時上架在多個場次時一樣只有一人成功。若 sales 建有 partial unique index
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

# 付款期限：預約成立後 7 天。查詢須以 sa 為 sales
PAYMENT_DEADLINE = sql.SQL("sa.order_time + INTERVAL '7 days'")

SALE_COLUMNS = sql.SQL(
    """
    sa.sale_id, sa.item_id, sa.session_id, s.start_time, s.end_time,
    si.selling_name, si.photo_url, si.price,
    i.type_id, t.name AS type_name,
    s.authority_id, au.user_name AS authority_name,
    a.building_id AS authority_building_id, ab.name AS authority_building_name,
    sa.order_time, {payment_deadline} AS payment_deadline,
    sa.pickup_time, sa.status
    """
).format(payment_deadline=PAYMENT_DEADLINE)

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

# AuthoritySale 另外需要的買家欄位與 JOIN
BUYER_COLUMNS = sql.SQL(
    """
    , sa.buyer_user_id, bu.user_name AS buyer_name,
    bu.phone_number AS buyer_phone_number, bu.email AS buyer_email
    """
)
BUYER_JOIN = sql.SQL(
    """
    JOIN users AS bu ON bu.user_id = sa.buyer_user_id
    """
)


def sale_select(with_buyer: bool) -> tuple[sql.Composable, sql.Composable]:
    """(SELECT 欄位, FROM 子句)：with_buyer 時加上買家欄位（AuthoritySale）。"""
    if with_buyer:
        return SALE_COLUMNS + BUYER_COLUMNS, SALE_FROM + BUYER_JOIN
    return SALE_COLUMNS, SALE_FROM


# 新到舊；sale_id 讓同一時間的交易順序固定
SALE_ORDER_BY = sql.SQL("sa.order_time DESC, sa.sale_id DESC")


def fetch_sale(cur: Cursor[DictRow], sale_id: str, with_buyer: bool = False) -> DictRow | None:
    """單筆交易的 Sale 欄位；with_buyer 時另含買家欄位（AuthoritySale）。"""
    columns, from_ = sale_select(with_buyer)
    cur.execute(
        sql.SQL("SELECT {columns} {from_} WHERE sa.sale_id = %s").format(
            columns=columns, from_=from_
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


def status_filter(status: list[SaleStatusParam]) -> tuple[SaleStatus, ...]:
    """列表的 ?status= 參數 → search_sales 的 statuses：任一值為 all 時不限狀態（空 tuple）。"""
    # 略過 all 只是讓型別檢查器確認剩下的都是 SaleStatus
    return () if "all" in status else tuple(s for s in status if s != "all")


def search_sales(
    cur: Cursor[DictRow],
    scope: sql.Composable,
    scope_args: list[Any],
    statuses: tuple[SaleStatus, ...],
    params: PageParams,
    with_buyer: bool = False,
) -> tuple[list[DictRow], dict[str, Any]]:
    """一頁的交易列表，meta 另附 status_counts；with_buyer 時另含買家欄位（AuthoritySale）。

    scope 為列表的範圍條件（可用 SALE_FROM 的別名），例如 sql.SQL("sa.buyer_user_id = %s")；
    statuses 為空時不限狀態。status_counts 只受 scope 影響、不受 statuses 篩選影響。
    """
    where = sql.SQL("WHERE ") + scope
    args = list(scope_args)
    if statuses:
        where += sql.SQL(" AND sa.status = ANY(%s)")
        args.append(list(statuses))
    columns, from_ = sale_select(with_buyer)
    rows, meta = fetch_page(cur, columns, from_ + where, args, SALE_ORDER_BY, params)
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


def sale_not_found() -> ApiError:
    return ApiError(404, "NOT_FOUND", "找不到此交易")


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


def lock_pending_sale(cur: Cursor[DictRow], sale_id: str, invalid_status_message: str) -> None:
    """鎖住交易列（FOR UPDATE），確認它仍是 pending_payment 且未超過付款期限。

    呼叫端須已鎖住物品（「物品 → 交易」的鎖定順序）。不是 pending_payment 回
    409 INVALID_SALE_STATUS（訊息為 invalid_status_message）；已超過 payment_deadline 但排程
    expire_sales 尚未轉為 expired 時回 409 PAYMENT_DEADLINE_PASSED，交易留給排程處理。
    """
    cur.execute(
        sql.SQL(
            """
            SELECT sa.status, now() >= {payment_deadline} AS deadline_passed
            FROM sales AS sa
            WHERE sa.sale_id = %s
            FOR UPDATE
            """
        ).format(payment_deadline=PAYMENT_DEADLINE),
        (sale_id,),
    )
    sale = cur.fetchone()
    assert sale is not None  # 呼叫端已確認交易存在，交易不會被刪除
    if sale["status"] != "pending_payment":
        raise ApiError(409, "INVALID_SALE_STATUS", invalid_status_message)
    if sale["deadline_passed"]:
        raise ApiError(409, "PAYMENT_DEADLINE_PASSED", "已超過付款期限")


def cancel(cur: Cursor[DictRow], sale_id: str, buyer_user_id: str) -> None:
    """取消買家自己的 pending_payment 交易，並重新推導物品狀態。

    不存在回 404；不是自己的交易回 403；不是 pending_payment 回 409 INVALID_SALE_STATUS；
    超過付款期限回 409 PAYMENT_DEADLINE_PASSED。先鎖物品、再鎖交易列（與預約、確認付款
    同一把鎖），避免與確認付款或逾期同時改到同一筆交易。
    """
    cur.execute("SELECT item_id, buyer_user_id FROM sales WHERE sale_id = %s", (sale_id,))
    sale = cur.fetchone()
    if sale is None:
        raise sale_not_found()
    if sale["buyer_user_id"] != buyer_user_id:
        raise ApiError(403, "FORBIDDEN", "沒有權限")

    lock_item(cur, sale["item_id"])
    lock_pending_sale(cur, sale_id, "只能取消待付款的預約")
    cur.execute("UPDATE sales SET status = 'cancelled' WHERE sale_id = %s", (sale_id,))
    derive_sale_flow_status(cur, sale["item_id"])


# ---------- Authority：確認付款與登記取貨 ----------


def fetch_owned_sale(cur: Cursor[DictRow], sale_id: str, authority_id: str) -> DictRow:
    """交易的 item_id 與場次的 authority_id。不存在回 404；不是登入者場次的交易回 403
    （同建築物的 Authority 也一樣）。item_id 與 session_id 建立後不會變更，因此不必加鎖。"""
    cur.execute(
        """
        SELECT sa.item_id, s.authority_id
        FROM sales AS sa
        JOIN selling_session AS s ON s.session_id = sa.session_id
        WHERE sa.sale_id = %s
        """,
        (sale_id,),
    )
    sale = cur.fetchone()
    if sale is None:
        raise sale_not_found()
    if sale["authority_id"] != authority_id:
        raise ApiError(403, "FORBIDDEN", "沒有權限")
    return sale


def confirm_payment(cur: Cursor[DictRow], sale_id: str, authority_id: str) -> None:
    """確認付款：交易 pending_payment → completed，物品 pending_payment → sold。

    與取消、預約相同，先鎖住物品、再鎖交易列。確認付款與 Member 取消同時發生時，
    後取得鎖的一方讀到已變更的狀態而回 409 INVALID_SALE_STATUS。超過付款期限回
    409 PAYMENT_DEADLINE_PASSED。
    """
    sale = fetch_owned_sale(cur, sale_id, authority_id)
    lock_item(cur, sale["item_id"])
    lock_pending_sale(cur, sale_id, "只能確認待付款的交易")
    cur.execute("UPDATE sales SET status = 'completed' WHERE sale_id = %s", (sale_id,))
    change_status(cur, sale["item_id"], "sold")


def register_pickup(cur: Cursor[DictRow], sale_id: str, authority_id: str) -> None:
    """登記取貨：pickup_time 記為現在。只限 completed 且尚未登記取貨的交易，否則 409。

    物品狀態不變（確認付款時已為 sold），因此不鎖物品；UPDATE 的條件一次完成檢查與寫入，
    同一筆交易同時登記兩次時，後執行的 UPDATE 讀到已寫入的 pickup_time 而更新 0 筆。
    """
    fetch_owned_sale(cur, sale_id, authority_id)
    cur.execute(
        """
        UPDATE sales SET pickup_time = clock_timestamp()
        WHERE sale_id = %s AND status = 'completed' AND pickup_time IS NULL
        """,
        (sale_id,),
    )
    if cur.rowcount == 0:
        raise ApiError(409, "INVALID_SALE_STATUS", "只能為已付款且尚未取貨的交易登記取貨")
