"""PostgreSQL 連線池與 transaction helper。

用法（類似 Laravel 的 DB::transaction）：

    with db.transaction() as cur:
        cur.execute("SELECT ... WHERE item_id = %s", (item_id,))
        row = cur.fetchone()     # dict，例如 row["name"]

區塊正常結束時 commit，拋出例外時 rollback，連線歸還連線池。
"""

from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Connection, Cursor
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

from .config import get_settings

POOL_SIZE = 5  # Supabase Session pooler 的同時連線數有上限

# 整個程式共用一個連線池，伺服器啟動時由 main.py 的 lifespan 開啟
_pool: ConnectionPool | None = None


def _configure(conn: Connection) -> None:
    # 讓 timestamptz 以臺北時間（+08:00）回傳，日期運算也以臺北為準
    conn.execute("SET TIME ZONE 'Asia/Taipei'")
    conn.commit()


def open_pool() -> None:
    global _pool  # 宣告要修改模組層級的 _pool，而不是建立區域變數
    _pool = ConnectionPool(
        get_settings().database_url,
        min_size=1,
        max_size=POOL_SIZE,
        configure=_configure,
        open=False,
    )
    _pool.open(wait=True)


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


# @contextmanager 讓函式可以用 with 呼叫：yield 之前是進入 with 時執行，之後是離開時執行
@contextmanager
def transaction() -> Iterator[Cursor[DictRow]]:
    if _pool is None:
        raise RuntimeError("connection pool is not open")
    with _pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            yield cur
