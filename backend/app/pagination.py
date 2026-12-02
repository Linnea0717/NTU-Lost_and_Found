"""Offset 分頁（api.md 第 0 節）。

列表最多翻到前 1000 筆；COUNT 只數到 1001 筆，避免對大表做完整的 COUNT(*)。
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from psycopg import Cursor, sql
from psycopg.rows import DictRow

from .errors import ApiError, FieldErrors, validation_failed

ROW_CAP = 1000
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


# @dataclass 自動產生 __init__ 等方法，frozen=True 讓建立後不能再修改欄位。
@dataclass(frozen=True)
class PageParams:
    page: int
    page_size: int

    # @property 讓方法以屬性的方式讀取：params.offset，不用寫 params.offset()
    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        """最後一頁不超過第 ROW_CAP 筆。"""
        return min(self.page_size, ROW_CAP - self.offset)


def page_params(page: int = 1, page_size: int = DEFAULT_PAGE_SIZE) -> PageParams:
    """驗證分頁參數。

    也直接當 FastAPI 的依賴使用：endpoint 寫 `params: PageParams = Depends(page_params)`，
    FastAPI 會從 query string 讀 page、page_size 傳進來。
    """
    errors: FieldErrors = {}
    if page < 1:
        errors["page"] = ["頁碼須為 1 以上"]
    if not 1 <= page_size <= MAX_PAGE_SIZE:
        errors["page_size"] = [f"每頁筆數須介於 1 到 {MAX_PAGE_SIZE}"]
    if errors:
        raise validation_failed(errors)

    params = PageParams(page, page_size)
    if params.offset >= ROW_CAP:
        raise ApiError(
            422,
            "PAGE_LIMIT_EXCEEDED",
            f"只能瀏覽前 {ROW_CAP} 筆，請增加篩選條件",
        )
    return params


def page_meta(params: PageParams, counted: int) -> dict[str, Any]:
    """counted 為 COUNT(*) FROM (... LIMIT ROW_CAP + 1) 的結果。"""
    return {
        "page": params.page,
        "page_size": params.page_size,
        "total": min(counted, ROW_CAP),
        "total_capped": counted > ROW_CAP,
    }


def fetch_page(
    cur: Cursor[DictRow],
    select: sql.Composable,
    from_where: sql.Composable,
    args: Sequence[Any],
    order_by: sql.Composable,
    params: PageParams,
) -> tuple[list[DictRow], dict[str, Any]]:
    """執行列表查詢的一頁，回傳 (rows, meta)。

    select     SELECT 之後的欄位清單，例如 sql.SQL("i.item_id, i.name, t.name AS type_name")
    from_where FROM 與 WHERE 子句，例如 sql.SQL("FROM item AS i JOIN type AS t ... WHERE i.current_status = %s")
    args       from_where 中 %s 的值，依出現順序

    COUNT 只執行 SELECT 1 FROM ... WHERE ...，不計算欄位清單。
    """
    cur.execute(
        sql.SQL("SELECT COUNT(*) AS n FROM (SELECT 1 {from_where} LIMIT %s) AS t").format(
            from_where=from_where
        ),
        [*args, ROW_CAP + 1],
    )
    count_row = cur.fetchone()
    counted = count_row["n"] if count_row else 0

    cur.execute(
        sql.SQL("SELECT {select} {from_where} ORDER BY {order_by} LIMIT %s OFFSET %s").format(
            select=select, from_where=from_where, order_by=order_by
        ),
        [*args, params.limit, params.offset],
    )
    return cur.fetchall(), page_meta(params, counted)
