"""遺失物列表的篩選與查詢：公開的 GET /api/items、Authority 的 GET /api/authority/items
與 Admin 的 GET /api/admin/items 共用。

    filters: ItemFilters = Depends(item_filters)      # endpoint 從 query string 取得篩選條件
    rows, meta = search_items(cur, filters, params)   # rows 交給 formats.item_summary()

SUMMARY_COLUMNS 的欄位對應 api.md 的 ItemSummary，formats.item_summary() 依此轉換。
"""

from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import Annotated, Any, Literal

from fastapi import Depends, Query
from psycopg import Cursor, sql
from psycopg.rows import DictRow

from .errors import validation_error
from .item_status import CLAIM_DEADLINE, ItemStatus
from .pagination import PageParams, fetch_page
from .timezone import TAIPEI

# Literal：型別只允許列出的字串，FastAPI 收到其他值時回 422「不是允許的值」。
# status 參數為任一物品狀態，另可為 all，代表不限狀態（巢狀的 Literal 會合併成一個）
StatusParam = Literal[ItemStatus, "all"]

# 排序方式 → ORDER BY；item_id 讓同一時間的物品順序固定，翻頁時不重複、不遺漏
ItemSort = Literal["record_time_desc", "found_time_desc"]
ORDER_BY: dict[str, sql.Composable] = {
    "record_time_desc": sql.SQL("i.record_time DESC, i.item_id DESC"),
    "found_time_desc": sql.SQL("i.found_time DESC, i.item_id DESC"),
}

SUMMARY_COLUMNS = sql.SQL(
    """
    i.item_id, i.name,
    i.type_id, t.name AS type_name,
    ARRAY(
        SELECT c.color_name
        FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
        WHERE ic.item_id = i.item_id
        ORDER BY c.color_id
    ) AS colors,
    i.found_time, i.record_time,
    i.found_building_id, fb.name AS found_building_name, i.found_floor,
    i.authority_id, au.user_name AS authority_name,
    a.building_id AS authority_building_id, ab.name AS authority_building_name,
    i.current_status,
    {claim_deadline} AS claim_deadline
    """
).format(claim_deadline=CLAIM_DEADLINE)

# item 的 FK 都是 NOT NULL，LEFT JOIN 與 JOIN 結果相同。用 LEFT JOIN 是因為
# PostgreSQL 會移除「沒有被引用、且以 unique key 連接」的 LEFT JOIN：
# 分頁的 COUNT 只需要 WHERE 用到的表，其餘 JOIN 不會執行。
ITEM_FROM = sql.SQL(
    """
    FROM item AS i
    LEFT JOIN type AS t ON t.type_id = i.type_id
    LEFT JOIN building AS fb ON fb.building_id = i.found_building_id
    LEFT JOIN authorities AS a ON a.user_id = i.authority_id
    LEFT JOIN users AS au ON au.user_id = i.authority_id
    LEFT JOIN building AS ab ON ab.building_id = a.building_id
    """
)


# @dataclass 依欄位宣告自動產生 __init__，frozen=True 讓建立後不能修改欄位
@dataclass(frozen=True)
class ItemFilters:
    """GET /api/items 的篩選條件，已正規化：空白的值視為未指定。"""

    q: str | None = None
    # 多選條件：空的 tuple 代表不限制，否則符合任一值即可
    type_ids: tuple[str, ...] = ()
    colors: tuple[str, ...] = ()
    building_ids: tuple[str, ...] = ()
    statuses: tuple[str, ...] = ()
    floor: str | None = None
    found_from: date | None = None  # 臺北時間的日期，含當天
    found_to: date | None = None  # 臺北時間的日期，含當天
    sort: ItemSort = "record_time_desc"
    # 保管單位（多選）；公開查詢不提供，Authority 的列表固定為登入者，Admin 的列表可任選。
    # 空的 tuple 代表不限單位，Authority 的 endpoint 必須自行填入登入者
    authority_ids: tuple[str, ...] = ()

    # @property：以 filters.has_conditions 取用，不用加括號
    @property
    def has_conditions(self) -> bool:
        """是否帶關鍵字或任一篩選條件（決定是否寫入 MongoDB search 事件）；排序不算。

        新增篩選欄位時一併加入這裡。status=all 已在 item_filters() 轉為空的 statuses；
        authority_ids 不是公開查詢的參數，不算。
        """
        return any(
            (
                self.q,
                self.type_ids,
                self.colors,
                self.building_ids,
                self.statuses,
                self.floor,
                self.found_from,
                self.found_to,
            )
        )


# 多選參數在 query string 中重複出現，例如 ?type_id=TYPE01&type_id=TYPE02；
# 型別為 list 時必須標註 Query()，否則 FastAPI 會當成 request body。
MultiValue = Annotated[list[str], Query()]


def item_filters(
    q: str | None = None,
    type_id: MultiValue = [],
    color: MultiValue = [],
    building_id: MultiValue = [],
    status: Annotated[list[StatusParam], Query()] = [],
    floor: str | None = None,
    found_from: date | None = None,
    found_to: date | None = None,
    sort: ItemSort = "record_time_desc",
) -> ItemFilters:
    """FastAPI 依賴：endpoint 寫 `filters: ItemFilters = Depends(item_filters)`，
    FastAPI 從 query string 讀取參數傳進來（同 pagination.page_params）。"""
    if found_from and found_to and found_from > found_to:
        raise validation_error("found_to", "結束日期不得早於開始日期")
    return ItemFilters(
        q=strip_or_none(q),
        type_ids=non_blank(type_id),
        colors=non_blank(color),
        building_ids=non_blank(building_id),
        # 任一值為 all 時不限狀態
        statuses=() if "all" in status else tuple(status),
        floor=strip_or_none(floor),
        found_from=found_from,
        found_to=found_to,
        sort=sort,
    )


def admin_item_filters(
    filters: ItemFilters = Depends(item_filters), authority_id: MultiValue = []
) -> ItemFilters:
    """GET /api/admin/items 的依賴：公開的篩選條件另加可多選的 ?authority_id=。"""
    # dataclasses.replace：複製一份 filters 並只改 authority_ids（ItemFilters 建立後不能修改）
    return replace(filters, authority_ids=non_blank(authority_id))


def strip_or_none(value: str | None) -> str | None:
    """去除前後空白；結果為空字串時回傳 None（視為未指定）。"""
    if value is None or not value.strip():
        return None
    return value.strip()


def non_blank(values: list[str]) -> tuple[str, ...]:
    """多選參數去除前後空白並略過空白的值，例如 ?type_id= 視為未指定。"""
    return tuple(v.strip() for v in values if v.strip())


def taipei_midnight(day: date) -> datetime:
    """臺北時間 day 的 00:00。"""
    return datetime.combine(day, time(), TAIPEI)


def escape_like(text: str) -> str:
    """跳脫 LIKE 的萬用字元，讓 % 與 _ 以字面比對。PostgreSQL 的 LIKE 預設以反斜線跳脫。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def where_clause(filters: ItemFilters) -> tuple[sql.Composable, list[Any]]:
    """把篩選條件組成 WHERE 子句（沒有條件時為空），回傳 (子句, %s 的值)。

    每個條件都是固定的 SQL 片段，使用者輸入只以 %s 參數傳入，不拼接進 SQL。
    """
    conditions: list[sql.Composable] = []
    args: list[Any] = []

    if filters.q is not None:
        conditions.append(
            sql.SQL(
                "(i.name ILIKE %s OR i.description ILIKE %s"
                " OR i.location_description ILIKE %s OR t.name ILIKE %s)"
            )
        )
        pattern = f"%{escape_like(filters.q)}%"
        args += [pattern, pattern, pattern, pattern]  # 四個 %s 都是同一個比對字串

    if filters.authority_ids:
        conditions.append(sql.SQL("i.authority_id = ANY(%s)"))
        args.append(list(filters.authority_ids))

    if filters.type_ids:
        conditions.append(sql.SQL("i.type_id = ANY(%s)"))
        args.append(list(filters.type_ids))

    if filters.building_ids:
        conditions.append(sql.SQL("i.found_building_id = ANY(%s)"))
        args.append(list(filters.building_ids))

    if filters.statuses:
        conditions.append(sql.SQL("i.current_status = ANY(%s)"))
        args.append(list(filters.statuses))

    if filters.floor is not None:
        conditions.append(sql.SQL("upper(i.found_floor) = upper(%s)"))
        args.append(filters.floor)

    # 日期區間轉為臺北時間 00:00 的時間點比較，found_time 欄位不套函式，可使用 index
    if filters.found_from is not None:
        conditions.append(sql.SQL("i.found_time >= %s"))
        args.append(taipei_midnight(filters.found_from))
    if filters.found_to is not None:
        conditions.append(sql.SQL("i.found_time < %s"))
        args.append(taipei_midnight(filters.found_to + timedelta(days=1)))

    if filters.colors:
        # EXISTS：物品有多個符合的顏色時也只算一次，不會因 JOIN 而重複
        conditions.append(
            sql.SQL(
                """EXISTS (
                    SELECT 1 FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
                    WHERE ic.item_id = i.item_id AND c.color_name = ANY(%s)
                )"""
            )
        )
        args.append(list(filters.colors))

    if not conditions:
        return sql.SQL(""), args
    return sql.SQL("WHERE ") + sql.SQL(" AND ").join(conditions), args


def search_items(
    cur: Cursor[DictRow], filters: ItemFilters, params: PageParams
) -> tuple[list[DictRow], dict[str, Any]]:
    """執行一頁的遺失物查詢，回傳 (rows, meta)。"""
    where, args = where_clause(filters)
    return fetch_page(
        cur,
        SUMMARY_COLUMNS,
        ITEM_FROM + where,
        args,
        ORDER_BY[filters.sort],
        params,
    )


def fetch_item(cur: Cursor[DictRow], item_id: str) -> DictRow | None:
    """單一物品：SUMMARY_COLUMNS 加上 description、location_description，交給 formats.item_detail()。"""
    cur.execute(
        sql.SQL(
            "SELECT {columns}, i.description, i.location_description {from_} WHERE i.item_id = %s"
        ).format(columns=SUMMARY_COLUMNS, from_=ITEM_FROM),
        (item_id,),
    )
    return cur.fetchone()
