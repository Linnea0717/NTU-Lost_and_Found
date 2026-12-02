"""Admin 系統紀錄（api.md 第 1 節「系統紀錄」、8.5）。

各事件來源各寫一段 SELECT，以 UNION ALL 合併後依時間新到舊分頁。每段的欄位依序為 LOG_COLUMNS：

    time, type, event, item_id, sale_id, track_id, status, claimant_name, actor_id, sort_key

欄位名稱在合併後的子查詢統一命名，各段不寫別名。

sort_key 在同一來源內唯一，與 time、event 一起決定同一時間的紀錄順序，讓分頁結果固定。

物品狀態變更與領回的 actor 是物品的保管單位（item.authority_id）。這兩段的 actor_id 寫 NULL，
分頁後才與 item 連接取得：若在各段內 JOIN item，PostgreSQL 會先連接 item_status 全部 4.5 萬筆
再排序，取第 1 頁的時間約為不 JOIN 的 2.5 倍。
"""

from typing import Any, Literal, get_args

from psycopg import Cursor, sql
from psycopg.rows import DictRow

from .pagination import ROW_CAP, PageParams, page_meta

LogType = Literal["item", "sale", "reclaim", "track"]
# get_args 取出 Literal 列出的值：("item", "sale", "reclaim", "track")
LOG_TYPES: tuple[LogType, ...] = get_args(LogType)

# 每個來源先依自己的時間倒序取前 %(n)s 筆（n = 這一頁最後一筆的位置）：
# 合併後的前 n 筆，在各自的來源中也一定在前 n 筆，因此不必排序整張表。
SOURCES: dict[LogType, list[sql.SQL]] = {
    "item": [
        sql.SQL(
            """
            SELECT st.last_update_time, 'item', 'item_status',
                   st.item_id, NULL, NULL, st.status,
                   NULL, NULL, st.item_id
            FROM item_status AS st
            ORDER BY st.last_update_time DESC, st.item_id DESC
            LIMIT %(n)s
            """
        ),
    ],
    "sale": [
        sql.SQL(
            """
            SELECT sa.order_time, 'sale', 'sale_ordered',
                   sa.item_id, sa.sale_id, NULL, NULL,
                   NULL, sa.buyer_user_id, sa.sale_id
            FROM sales AS sa
            ORDER BY sa.order_time DESC, sa.sale_id DESC
            LIMIT %(n)s
            """
        ),
        sql.SQL(
            """
            SELECT sa.pickup_time, 'sale', 'sale_picked_up',
                   sa.item_id, sa.sale_id, NULL, NULL,
                   NULL, ss.authority_id, sa.sale_id
            FROM sales AS sa
            JOIN selling_session AS ss ON ss.session_id = sa.session_id
            WHERE sa.pickup_time IS NOT NULL
            ORDER BY sa.pickup_time DESC, sa.sale_id DESC
            LIMIT %(n)s
            """
        ),
    ],
    "reclaim": [
        sql.SQL(
            """
            SELECT r.reclaimed_time, 'reclaim', 'reclaimed',
                   r.item_id, NULL, NULL, NULL,
                   r.claimant_name, NULL, r.item_id
            FROM item_reclaimed AS r
            ORDER BY r.reclaimed_time DESC, r.item_id DESC
            LIMIT %(n)s
            """
        ),
    ],
    "track": [
        sql.SQL(
            """
            SELECT mt.created_at, 'track', 'track_created',
                   NULL, NULL, mt.track_id, NULL,
                   NULL, mt.user_id, mt.track_id
            FROM member_track AS mt
            ORDER BY mt.created_at DESC, mt.track_id DESC
            LIMIT %(n)s
            """
        ),
        sql.SQL(
            """
            SELECT n.notify_date, 'track', 'notification_sent',
                   n.item_id, NULL, n.track_id, NULL,
                   NULL, mt.user_id, n.notification_id
            FROM notification AS n
            JOIN member_track AS mt ON mt.track_id = n.track_id
            ORDER BY n.notify_date DESC, n.notification_id DESC
            LIMIT %(n)s
            """
        ),
    ],
}

# 各 type 的筆數，數到 ROW_CAP + 1 筆為止
COUNTS: dict[LogType, sql.SQL] = {
    "item": sql.SQL("SELECT 1 FROM item_status"),
    "reclaim": sql.SQL("SELECT 1 FROM item_reclaimed"),
    "sale": sql.SQL(
        "(SELECT 1 FROM sales) UNION ALL (SELECT 1 FROM sales WHERE pickup_time IS NOT NULL)"
    ),
    "track": sql.SQL(
        "(SELECT 1 FROM member_track) UNION ALL (SELECT 1 FROM notification)"
    ),
}

LOG_COLUMNS = sql.SQL(
    "time, type, event, item_id, sale_id, track_id, status, claimant_name, actor_id, sort_key"
)
LOG_ORDER_BY = sql.SQL("time DESC, event, sort_key DESC")


def count_types(cur: Cursor[DictRow]) -> dict[LogType, int]:
    """各 type 的筆數，每項數到 ROW_CAP + 1 為止。

    不在這裡截成 ROW_CAP：分頁的 total_capped 要知道是否超過 ROW_CAP。
    組出的 SQL 為一句 SELECT，每個 type 一個子查詢，例如
    (SELECT COUNT(*) FROM (SELECT 1 FROM item_status LIMIT 1001) AS t) AS item
    """
    columns: list[sql.Composable] = []
    for t in LOG_TYPES:
        columns.append(
            sql.SQL("(SELECT COUNT(*) FROM ({} LIMIT %(cap)s) AS t) AS {}").format(
                COUNTS[t], sql.Identifier(t)
            )
        )
    cur.execute(sql.SQL("SELECT ") + sql.SQL(", ").join(columns), {"cap": ROW_CAP + 1})
    row = cur.fetchone()
    assert row is not None
    return {t: row[t] for t in LOG_TYPES}


def search_logs(
    cur: Cursor[DictRow], log_type: LogType | None, params: PageParams
) -> tuple[list[DictRow], dict[str, Any]]:
    """一頁的系統紀錄，meta 另附 type_counts（不受 log_type 篩選影響）。"""
    types = [log_type] if log_type is not None else list(LOG_TYPES)
    branches: list[sql.Composable] = []
    for t in types:
        for branch in SOURCES[t]:
            branches.append(sql.SQL("({})").format(branch))
    union = sql.SQL(" UNION ALL ").join(branches)

    # 先排序、分頁，再為這一頁的紀錄查物品名稱、保管單位與帳號名稱
    cur.execute(
        sql.SQL(
            """
            SELECT l.time, l.type, l.event, l.item_id, it.name AS item_name,
                   l.sale_id, l.track_id, l.status, l.claimant_name,
                   u.user_id AS actor_id, u.user_name AS actor_name
            FROM (
              SELECT * FROM ({union}) AS merged ({columns})
              ORDER BY {order_by}
              LIMIT %(limit)s OFFSET %(offset)s
            ) AS l
            LEFT JOIN item AS it ON it.item_id = l.item_id
            JOIN users AS u ON u.user_id = COALESCE(l.actor_id, it.authority_id)
            ORDER BY {order_by}
            """
        ).format(union=union, columns=LOG_COLUMNS, order_by=LOG_ORDER_BY),
        {"n": params.offset + params.limit, "limit": params.limit, "offset": params.offset},
    )
    rows = cur.fetchall()

    counted = count_types(cur)
    meta = page_meta(params, sum(counted[t] for t in types))
    meta["type_counts"] = {t: min(counted[t], ROW_CAP) for t in LOG_TYPES}
    return rows, meta
