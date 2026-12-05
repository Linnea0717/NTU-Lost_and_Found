"""逾期處理清單（api.md 7.2）的查詢；endpoint 在 routers/authority_overdue.py。

rows, meta = search_sellable(cur, authority_id, session, params)   # → formats.overdue_item()
rows, meta = search_sellable(cur, authority_id, None, params, ("overdue_pending",))  # 逾期待處理頁
rows, meta = search_disposal(cur, authority_id, params)            # → formats.disposal_item()
"""

from collections import defaultdict
from typing import Any

from psycopg import Cursor, sql
from psycopg.rows import DictRow

from .authority_sessions import LISTABLE_STATUSES
from .item_search import ITEM_FROM, SUMMARY_COLUMNS
from .item_status import PRESERVE_DEADLINE, SELLABLE_ACTIONS, ItemStatus
from .pagination import PageParams, fetch_page

SELLABLE_COLUMNS = sql.SQL(
    "{summary}, t.overdue_action, {preserve_deadline} AS preserve_deadline"
).format(summary=SUMMARY_COLUMNS, preserve_deadline=PRESERVE_DEADLINE)

# 保存期限由近到遠，沒有保存期限（類別沒有 sell_rule）的排最後
SELLABLE_ORDER_BY = sql.SQL("{preserve_deadline} ASC NULLS LAST, i.item_id").format(
    preserve_deadline=PRESERVE_DEADLINE
)

# waiting_since：最近一次轉為 waiting_disposal 的時間
DISPOSAL_COLUMNS = sql.SQL(
    """
    {summary}, t.overdue_action,
    (
        SELECT MAX(st.last_update_time) FROM item_status AS st
        WHERE st.item_id = i.item_id AND st.status = 'waiting_disposal'
    ) AS waiting_since
    """
).format(summary=SUMMARY_COLUMNS)

# ORDER BY 可直接使用 SELECT 中的欄位別名 waiting_since
DISPOSAL_ORDER_BY = sql.SQL("waiting_since, i.item_id")


def search_sellable(
    cur: Cursor[DictRow],
    authority_id: str,
    session: DictRow | None,
    params: PageParams,
    statuses: tuple[ItemStatus, ...] = LISTABLE_STATUSES,
) -> tuple[list[DictRow], dict[str, Any]]:
    """自己保管、狀態在 statuses 中的物品（含不可販售的類別）。

    statuses 預設為 overdue_pending、pending_sale、selling（拍賣會頁）；逾期待處理頁只傳 overdue_pending。

    session 不為 None 時（需有 session_id、start_time），只列可加入該場次的物品：類別為 sell 或 pending、
    尚未上架在此場次，且保存期限晚於場次的開始時間。
    """
    conditions: list[sql.Composable] = [
        sql.SQL("i.authority_id = %s"),
        sql.SQL("i.current_status = ANY(%s)"),
    ]
    args: list[Any] = [authority_id, list(statuses)]
    if session is not None:
        conditions += [
            sql.SQL("t.overdue_action = ANY(%s)"),
            sql.SQL(
                """NOT EXISTS (
                    SELECT 1 FROM selling_item AS si
                    WHERE si.item_id = i.item_id AND si.session_id = %s
                )"""
            ),
            # 沒有保存期限時不限制，與上架的檢查一致
            sql.SQL("({pd} IS NULL OR {pd} > %s)").format(pd=PRESERVE_DEADLINE),
        ]
        args += [list(SELLABLE_ACTIONS), session["session_id"], session["start_time"]]

    from_where = (
        ITEM_FROM
        + sql.SQL("LEFT JOIN sell_rule AS sr ON sr.type_id = i.type_id ")
        + sql.SQL("WHERE ")
        + sql.SQL(" AND ").join(conditions)
    )
    return fetch_page(cur, SELLABLE_COLUMNS, from_where, args, SELLABLE_ORDER_BY, params)


def active_sessions_by_item(cur: Cursor[DictRow], item_ids: list[str]) -> dict[str, list[DictRow]]:
    """item_id → 該物品已上架且尚未結束的場次（SessionRef 欄位），依 start_time 排序。"""
    cur.execute(
        """
        SELECT si.item_id, s.session_id, s.start_time, s.end_time
        FROM selling_item AS si
        JOIN selling_session AS s ON s.session_id = si.session_id
        WHERE si.item_id = ANY(%s) AND s.end_time > now()
        ORDER BY s.start_time, s.session_id
        """,
        (item_ids,),
    )
    # defaultdict(list)：讀取不存在的 key 時自動建立空 list
    sessions: dict[str, list[DictRow]] = defaultdict(list)
    for row in cur.fetchall():
        sessions[row["item_id"]].append(row)
    return sessions


def search_disposal(
    cur: Cursor[DictRow], authority_id: str, params: PageParams
) -> tuple[list[DictRow], dict[str, Any]]:
    """自己保管、狀態為 waiting_disposal 的物品，依 waiting_since 由早到晚。"""
    from_where = ITEM_FROM + sql.SQL(
        "WHERE i.authority_id = %s AND i.current_status = 'waiting_disposal'"
    )
    return fetch_page(cur, DISPOSAL_COLUMNS, from_where, [authority_id], DISPOSAL_ORDER_BY, params)
