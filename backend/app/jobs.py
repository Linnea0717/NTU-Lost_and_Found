"""排程 job（api.md 第 9 節）：由 scheduler.py 定時執行，或由 Admin 手動觸發（8.4）。

每個 job 接受 now（假設的目前時間，None 為 DB 的 now()），回傳受影響的筆數。
三個販售排程都以 derive_sale_flow_status() 推導物品狀態，與上架、預約、取消的規則一致：

- start_sessions：進行中場次內的 pending_sale 物品（→ selling）
- end_sessions：有已結束場次、尚無有效交易的 pending_sale 與 selling 物品
  （仍有其他未結束場次者維持，否則依 preserve_deadline 轉 overdue_pending 或 waiting_disposal）
- expire_sales：超過 payment_deadline 的 pending_payment 交易轉 expired，物品重新推導

作法都是先查出候選物品（不加鎖），再逐件在各自的 transaction 內 lock_item、重新檢查並更新：
- 鎖定順序與預約、取消、確認付款相同（物品 → 交易）。若先整批 UPDATE sales 再處理物品，
  排程持有交易列的鎖去等物品，確認付款持有物品的鎖去等交易列，兩邊互相 deadlock。
- 候選清單查出後狀態可能已被其他請求改變，因此鎖住後才判斷；不符條件的物品不變更。
- 推導結果與目前狀態相同時不寫入 item_status，重複執行不產生多餘的歷程（冪等）。
"""

import threading
from collections.abc import Callable
from datetime import datetime

from psycopg import sql

from . import db
from .item_status import derive_sale_flow_status, lock_item
from .sales import PAYMENT_DEADLINE

JobFunction = Callable[[datetime | None], int]

# 判斷用的目前時間：參數 now 為 NULL 時取 DB 的 now()
NOW = sql.SQL("COALESCE(%(now)s::timestamptz, now())")

# 進行中場次（start_time ≤ now < end_time）內的 pending_sale 物品
STARTED_SESSION_ITEMS = sql.SQL(
    """
    SELECT DISTINCT si.item_id
    FROM selling_item AS si
    JOIN selling_session AS s ON s.session_id = si.session_id
    JOIN item AS i ON i.item_id = si.item_id
    WHERE i.current_status = 'pending_sale'
      AND s.start_time <= {now} AND {now} < s.end_time
    ORDER BY si.item_id
    """
).format(now=NOW)

# 有已結束場次（end_time ≤ now）的 pending_sale、selling 物品。pending_payment 的物品
# 不在此列：交易依原 payment_deadline 由 expire_sales 處理
ENDED_SESSION_ITEMS = sql.SQL(
    """
    SELECT DISTINCT si.item_id
    FROM selling_item AS si
    JOIN selling_session AS s ON s.session_id = si.session_id
    JOIN item AS i ON i.item_id = si.item_id
    WHERE i.current_status IN ('pending_sale', 'selling')
      AND s.end_time <= {now}
    ORDER BY si.item_id
    """
).format(now=NOW)

# 超過付款期限的 pending_payment 交易。邊界與 sales.lock_pending_sale 相同：
# now ≥ payment_deadline 即不能再付款或取消，由此 job 轉為 expired
OVERDUE_PAYMENT = sql.SQL("sa.status = 'pending_payment' AND {deadline} <= {now}").format(
    deadline=PAYMENT_DEADLINE, now=NOW
)


def rederive_items(candidates: sql.Composed, now: datetime | None) -> int:
    """逐件鎖住 candidates 查出的物品並重新推導狀態，回傳狀態有變的件數。"""
    with db.transaction() as cur:
        cur.execute(candidates, {"now": now})
        item_ids = [r["item_id"] for r in cur.fetchall()]

    affected = 0
    for item_id in item_ids:
        with db.transaction() as cur:
            item = lock_item(cur, item_id)
            if item is None:  # 查出候選之後被刪除
                continue
            if derive_sale_flow_status(cur, item_id, now) != item["current_status"]:
                affected += 1
    return affected


def start_sessions(now: datetime | None = None) -> int:
    return rederive_items(STARTED_SESSION_ITEMS, now)


def end_sessions(now: datetime | None = None) -> int:
    return rederive_items(ENDED_SESSION_ITEMS, now)


def expire_sales(now: datetime | None = None) -> int:
    """超過付款期限的交易逐筆轉 expired，回傳轉為 expired 的交易筆數。

    每筆交易：先 lock_item 鎖物品，再以 UPDATE 的條件重新確認交易仍是逾期的
    pending_payment（UPDATE 同時鎖住交易列）；等鎖期間被確認付款或取消時更新 0 筆，略過。
    """
    with db.transaction() as cur:
        cur.execute(
            sql.SQL(
                "SELECT sa.sale_id, sa.item_id FROM sales AS sa WHERE {overdue}"
                " ORDER BY sa.item_id, sa.sale_id"
            ).format(overdue=OVERDUE_PAYMENT),
            {"now": now},
        )
        sales = cur.fetchall()

    affected = 0
    for sale in sales:
        with db.transaction() as cur:
            lock_item(cur, sale["item_id"])
            cur.execute(
                sql.SQL(
                    "UPDATE sales AS sa SET status = 'expired'"
                    " WHERE sa.sale_id = %(sale_id)s AND {overdue}"
                ).format(overdue=OVERDUE_PAYMENT),
                {"sale_id": sale["sale_id"], "now": now},
            )
            if cur.rowcount == 0:
                continue
            derive_sale_flow_status(cur, sale["item_id"], now)
            affected += 1
    return affected


JOBS: dict[str, JobFunction] = {
    "start_sessions": start_sessions,
    "end_sessions": end_sessions,
    "expire_sales": expire_sales,
}

# 每個 job 一把鎖：排程與手動觸發同時執行同一個 job 時，後到的等前一次結束
_LOCKS: dict[str, threading.Lock] = {name: threading.Lock() for name in JOBS}


def run_job(job_name: str, now: datetime | None = None) -> int:
    """執行一次 job（同一 job 不會重疊執行），回傳受影響的筆數；job_name 須在 JOBS 中。"""
    with _LOCKS[job_name]:
        return JOBS[job_name](now)
