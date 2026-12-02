"""物品狀態變更：所有改 item.current_status 的地方都經過 change_status()。

    with db.transaction() as cur:
        item = lock_item(cur, item_id)             # SELECT ... FOR UPDATE
        require_status(item, "claiming")           # 不符回 409 INVALID_ITEM_STATUS
        change_status(cur, item_id, "reclaimed")   # 寫入歷程並更新目前狀態

change_status() 的兩個 SQL 在呼叫端的同一個 transaction 內執行：任一步失敗、
或 transaction 之後的步驟失敗時，item_status 與 current_status 都不寫入。
"""

from datetime import datetime
from typing import Literal

from psycopg import Cursor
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
    """
    cur.execute(
        """
        INSERT INTO item_status (item_id, last_update_time, status)
        VALUES (%s, COALESCE(%s, clock_timestamp()), %s)
        """,
        (item_id, at, status),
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
