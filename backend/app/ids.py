"""資料表主鍵的流水號：前綴加數字，例如 USER7778、TRACK0263。"""

from psycopg import Cursor, sql
from psycopg.rows import DictRow


def lock_max_serial(cur: Cursor[DictRow], table: str, column: str, prefix: str) -> int:
    """取得 table.column 的編號鎖，回傳目前最大的流水號（沒有資料時為 0）。

    鎖是 transaction 層級的 advisory lock（commit 或 rollback 時自動釋放），
    讓同時新增同一張表的 transaction 排隊，不會算出相同的 ID。
    呼叫端必須在同一個 transaction 內完成 INSERT。只比較數字部分，不假設現有 ID 的位數固定。
    """
    cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"{table}.{column}",))
    cur.execute(
        sql.SQL(
            "SELECT MAX(substr({col}, %s)::bigint) AS max_serial FROM {table} WHERE {col} ~ %s"
        ).format(col=sql.Identifier(column), table=sql.Identifier(table)),
        (len(prefix) + 1, f"^{prefix}[0-9]+$"),
    )
    row = cur.fetchone()
    return row["max_serial"] if row and row["max_serial"] is not None else 0


def next_id(cur: Cursor[DictRow], table: str, column: str, prefix: str, width: int) -> str:
    """回傳 table.column 目前最大流水號 + 1，數字至少補零到 width 位（見 lock_max_serial）。"""
    max_serial = lock_max_serial(cur, table, column, prefix)
    return f"{prefix}{max_serial + 1:0{width}d}"
