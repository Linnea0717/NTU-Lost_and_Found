"""物品狀態變更：所有改 item.current_status 的地方都經過 change_status()。

    with db.transaction() as cur:
        item = lock_item(cur, item_id)             # SELECT ... FOR UPDATE
        require_status(item, "claiming")           # 不符回 409 INVALID_ITEM_STATUS
        change_status(cur, item_id, "reclaimed")   # 寫入歷程並更新目前狀態

change_status() 的兩個 SQL 在呼叫端的同一個 transaction 內執行：任一步失敗、
或 transaction 之後的步驟失敗時，item_status 與 current_status 都不寫入。

販售流程中的物品（上架、下架、刪除場次、取消預約、排程）不直接指定新狀態，
而是鎖住物品、改完上架或交易資料後呼叫 derive_sale_flow_status()，依 api.md 第 6 節
「物品的販售狀態」重新推導，各處規則因此一致。
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from psycopg import Cursor, sql
from psycopg.rows import DictRow

from .errors import ApiError

# item.current_status 與 item_status.status 的 CHECK 允許的值
ItemStatus = Literal[
    "claiming", "reclaimed", "overdue_pending", "pending_sale", "selling",
    "pending_payment", "sold", "waiting_disposal", "disposed",
]  # fmt: skip


def change_status(
    cur: Cursor[DictRow], item_id: str, status: ItemStatus, at: datetime | None = None
) -> None:
    """INSERT item_status 並 UPDATE item.current_status。

    at 為狀態變更的時間，預設為 clock_timestamp()（執行當下的時間）。不用 now()：
    now() 在整個 transaction 內固定，同一 transaction 變更兩次會撞
    item_status 的 PK (item_id, last_update_time)。

    寫入的時間不早於此物品最後一筆歷程（至少晚 1 微秒）：排程以假設的時間（at）執行時，
    歷程仍依時間排序，最後一筆即為 current_status，也不會與既有的歷程撞 PK。
    """
    cur.execute(
        """
        INSERT INTO item_status (item_id, last_update_time, status)
        SELECT %(item_id)s::varchar,
               GREATEST(
                   COALESCE(%(at)s::timestamptz, clock_timestamp()),
                   MAX(last_update_time) + INTERVAL '1 microsecond'
               ),
               %(status)s
        FROM item_status
        WHERE item_id = %(item_id)s
        """,
        {"item_id": item_id, "at": at, "status": status},
    )
    cur.execute(
        "UPDATE item SET current_status = %s WHERE item_id = %s",
        (status, item_id),
    )


def lock_item(cur: Cursor[DictRow], item_id: str) -> DictRow | None:
    """鎖住物品（FOR UPDATE）並回傳 item_id、authority_id、current_status；不存在時回傳 None。

    檢查狀態之前先鎖住：同一物品的其他變更（例如排程把它轉為逾期）在此等待，
    commit 後才讀到新狀態，避免兩邊都依舊狀態通過檢查。
    """
    cur.execute(
        "SELECT item_id, authority_id, current_status FROM item WHERE item_id = %s FOR UPDATE",
        (item_id,),
    )
    return cur.fetchone()


def require_status(item: DictRow, *allowed: ItemStatus) -> None:
    """物品目前的狀態不在 allowed 中時回 409 INVALID_ITEM_STATUS。

    *allowed 可接受任意個狀態，例如 require_status(item, "overdue_pending", "selling")。
    """
    if item["current_status"] not in allowed:
        raise ApiError(409, "INVALID_ITEM_STATUS", "物品目前的狀態不允許此操作")


# ---------- 期限 ----------

# 招領期限：從登記日（臺北）隔天起算 max_claim_days 天，期滿隔日 00:00（臺北）到期，
# 例如 11/24 登記、30 天 → 12/25 00:00。與追蹤的 expires_at（tracks.EXPIRES_AT）同一套規則；
# 排程 overdue_items 每日 00:00 執行，此時間即物品實際轉出 claiming 的時間。
# 查詢須以 i 為 item、t 為 type
CLAIM_DEADLINE = sql.SQL(
    """((
        date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei')
        + make_interval(days => t.max_claim_days + 1)
    ) AT TIME ZONE 'Asia/Taipei')"""
)

# 保存期限：招領期限 + 類別的 max_preserve_days（認領期限結束後還可保留、安排販售的天數）。
# 查詢須以 i 為 item、t 為 type、sr 為 LEFT JOIN 的 sell_rule；類別沒有 sell_rule 時為 NULL
PRESERVE_DEADLINE = sql.SQL("({claim_deadline} + make_interval(days => sr.max_preserve_days))").format(
    claim_deadline=CLAIM_DEADLINE
)

# 逾期後轉 overdue_pending、可由 Authority 安排販售的處理方式（decisions.md 2026-12-05
# 「逾期待處理」）。pending（TYPE23 其他）另可由 Authority 逐件決定不販售、轉 waiting_disposal；
# 其他處理方式在招領期限到期時直接轉 waiting_disposal
SELLABLE_ACTIONS = ("sell", "pending")


def decide_overdue_status(overdue_action: str) -> ItemStatus:
    """純函式：claiming 物品超過 claim_deadline 後的狀態（排程 overdue_items）。

    sell、pending → overdue_pending（即使保存期限也已過，仍先轉 overdue_pending，
    再由排程依 decide_sale_flow_status 轉 waiting_disposal）；其他處理方式 → waiting_disposal。
    """
    if overdue_action in SELLABLE_ACTIONS:
        return "overdue_pending"
    return "waiting_disposal"


# ---------- 販售流程的狀態推導 ----------

# 不屬於販售流程的狀態：招領中、已領回、已處置的物品不由上架場次決定狀態
OUTSIDE_SALE_FLOW: tuple[ItemStatus, ...] = ("claiming", "reclaimed", "disposed")


@dataclass(frozen=True)
class SaleFlowFacts:
    """推導販售狀態需要的資料，由 fetch_sale_flow_facts() 從 DB 查出。"""

    has_pending_payment: bool
    has_completed: bool
    # 此物品所有上架場次的 (start_time, end_time)，含已結束的場次
    session_windows: tuple[tuple[datetime, datetime], ...]
    # 類別沒有 sell_rule 時為 None，視為沒有保存期限
    preserve_deadline: datetime | None


def decide_sale_flow_status(facts: SaleFlowFacts, now: datetime) -> ItemStatus:
    """純函式：依有效交易、上架場次與保存期限決定物品狀態（不查 DB，方便單元測試）。

    1. 有 pending_payment 交易 → pending_payment；有 completed 交易 → sold
    2. 有進行中的場次（start_time ≤ now < end_time）→ selling
    3. 有尚未開始的場次（now < start_time）→ pending_sale
    4. 都沒有：未超過 preserve_deadline → overdue_pending，否則 → waiting_disposal
    """
    if facts.has_pending_payment:
        return "pending_payment"
    if facts.has_completed:
        return "sold"
    # any(...)：任一場次符合條件即為 True
    if any(start <= now < end for start, end in facts.session_windows):
        return "selling"
    # _ 表示不使用的值（此處為 end_time）
    if any(now < start for start, _ in facts.session_windows):
        return "pending_sale"
    if facts.preserve_deadline is None or now < facts.preserve_deadline:
        return "overdue_pending"
    return "waiting_disposal"


def fetch_sale_flow_facts(
    cur: Cursor[DictRow], item_id: str, now: datetime | None = None
) -> tuple[ItemStatus, SaleFlowFacts, datetime]:
    """查出物品目前的狀態、推導所需的資料，以及判斷用的現在時間。

    now 為 None 時使用 DB 的 now()（transaction 開始的時間），與 SESSION_LOCKED 等檢查一致；
    排程手動觸發時可傳入假設的時間。
    """
    cur.execute(
        sql.SQL(
            """
        SELECT i.current_status,
               EXISTS (
                   SELECT 1 FROM sales AS sa
                   WHERE sa.item_id = i.item_id AND sa.status = 'pending_payment'
               ) AS has_pending_payment,
               EXISTS (
                   SELECT 1 FROM sales AS sa
                   WHERE sa.item_id = i.item_id AND sa.status = 'completed'
               ) AS has_completed,
               {preserve_deadline} AS preserve_deadline,
               COALESCE(%s::timestamptz, now()) AS now
        FROM item AS i
        JOIN type AS t ON t.type_id = i.type_id
        LEFT JOIN sell_rule AS sr ON sr.type_id = i.type_id
        WHERE i.item_id = %s
        """
        ).format(preserve_deadline=PRESERVE_DEADLINE),
        (now, item_id),
    )
    row = cur.fetchone()
    assert row is not None  # 呼叫端已鎖住此物品，物品一定存在

    cur.execute(
        """
        SELECT s.start_time, s.end_time
        FROM selling_item AS si
        JOIN selling_session AS s ON s.session_id = si.session_id
        WHERE si.item_id = %s
        """,
        (item_id,),
    )
    # 每個場次轉成 (start_time, end_time)，再收成 tuple
    windows = tuple((r["start_time"], r["end_time"]) for r in cur.fetchall())

    facts = SaleFlowFacts(
        has_pending_payment=row["has_pending_payment"],
        has_completed=row["has_completed"],
        session_windows=windows,
        preserve_deadline=row["preserve_deadline"],
    )
    return row["current_status"], facts, row["now"]


def derive_sale_flow_status(
    cur: Cursor[DictRow], item_id: str, now: datetime | None = None
) -> ItemStatus:
    """重新推導販售流程中物品的狀態，有變才經 change_status() 寫入；回傳推導後的狀態。

    呼叫端須已鎖住物品（lock_item），並在同一個 transaction 內先完成上架、下架或交易的變更。
    物品不在販售流程中（OUTSIDE_SALE_FLOW）時不變更，回傳目前的狀態。
    """
    current, facts, at = fetch_sale_flow_facts(cur, item_id, now)
    if current in OUTSIDE_SALE_FLOW:
        return current
    derived = decide_sale_flow_status(facts, at)
    if derived != current:
        # 傳入 now 時（排程假設的時間），歷程也記在該時間；否則記執行當下的時間
        change_status(cur, item_id, derived, at=now)
    return derived
