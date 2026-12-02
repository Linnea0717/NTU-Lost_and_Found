"""販售場次與上架商品的查詢：公開的 /api/sessions 使用，Authority 的場次管理也可共用。

    rows, meta = search_sessions(cur, phases, authority_id, params)  # → formats.session_summary()
    session = fetch_session(cur, session_id)                         # → formats.session_summary()
    items = list_selling_items(cur, session_id)                      # → formats.selling_item_summary()

phase 不存在資料表中，依現在時間與 start_time、end_time 計算：
start_time 之前為 upcoming，start_time 起（含）至 end_time 前為 ongoing，end_time 起（含）為 ended。

同一件物品可以同時上架在多個場次。物品在其他場次已有 pending_payment 或 completed 交易時，
公開端不在此場次顯示它，也不計入 item_count（RESERVED_ELSEWHERE）。
"""

from collections.abc import Sequence
from typing import Any, Literal

from psycopg import Cursor, sql
from psycopg.rows import DictRow

from .pagination import PageParams, fetch_page

Phase = Literal["upcoming", "ongoing", "ended"]

# 條件：上架紀錄 si 的物品在其他場次已有有效交易（pending_payment 或 completed）
RESERVED_ELSEWHERE = sql.SQL(
    """EXISTS (
        SELECT 1 FROM sales AS other
        WHERE other.item_id = si.item_id
          AND other.session_id <> si.session_id
          AND other.status IN ('pending_payment', 'completed')
    )"""
)

# LATERAL 讓 phase 只算一次，並可在 SELECT、WHERE、ORDER BY 中以 p.phase 使用。
# authority 的 FK 皆為 NOT NULL，LEFT JOIN 的理由同 item_search.ITEM_FROM：COUNT 時不執行。
SESSION_FROM = sql.SQL(
    """
    FROM selling_session AS s
    CROSS JOIN LATERAL (
        SELECT CASE
            WHEN now() < s.start_time THEN 'upcoming'
            WHEN now() < s.end_time THEN 'ongoing'
            ELSE 'ended'
        END AS phase
    ) AS p
    LEFT JOIN authorities AS a ON a.user_id = s.authority_id
    LEFT JOIN users AS au ON au.user_id = s.authority_id
    LEFT JOIN building AS ab ON ab.building_id = a.building_id
    """
)

SESSION_COLUMNS = sql.SQL(
    """
    s.session_id, s.start_time, s.end_time, p.phase,
    s.authority_id, au.user_name AS authority_name,
    a.building_id AS authority_building_id, ab.name AS authority_building_name,
    (
        SELECT COUNT(*) FROM selling_item AS si
        WHERE si.session_id = s.session_id AND NOT {reserved_elsewhere}
    ) AS item_count,
    (
        SELECT COUNT(*) FROM sales AS sa
        WHERE sa.session_id = s.session_id AND sa.status = 'completed'
    ) AS sold_count
    """
).format(reserved_elsewhere=RESERVED_ELSEWHERE)

# 進行中、未開始、已結束；同一階段依開始時間由早到晚，session_id 讓順序固定
SESSION_ORDER_BY = sql.SQL(
    """
    CASE p.phase WHEN 'ongoing' THEN 0 WHEN 'upcoming' THEN 1 ELSE 2 END,
    s.start_time, s.session_id
    """
)

# availability 只看此場次的交易：completed → sold、pending_payment → reserved
SELLING_ITEM_COLUMNS = sql.SQL(
    """
    si.item_id, si.session_id, si.selling_name, si.photo_url, si.price,
    i.type_id, t.name AS type_name, i.description,
    CASE
        WHEN EXISTS (
            SELECT 1 FROM sales AS sa
            WHERE sa.item_id = si.item_id AND sa.session_id = si.session_id
              AND sa.status = 'completed'
        ) THEN 'sold'
        WHEN EXISTS (
            SELECT 1 FROM sales AS sa
            WHERE sa.item_id = si.item_id AND sa.session_id = si.session_id
              AND sa.status = 'pending_payment'
        ) THEN 'reserved'
        ELSE 'available'
    END AS availability
    """
)

SELLING_ITEM_FROM = sql.SQL(
    """
    FROM selling_item AS si
    JOIN item AS i ON i.item_id = si.item_id
    JOIN type AS t ON t.type_id = i.type_id
    """
)


def search_sessions(
    cur: Cursor[DictRow],
    phases: Sequence[Phase],
    authority_id: str | None,
    params: PageParams,
) -> tuple[list[DictRow], dict[str, Any]]:
    """一頁的場次列表；phases 為空時不限階段，authority_id 為 None 時不限保管單位。"""
    conditions: list[sql.Composable] = []
    args: list[Any] = []
    if phases:
        conditions.append(sql.SQL("p.phase = ANY(%s)"))
        args.append(list(phases))
    if authority_id is not None:
        conditions.append(sql.SQL("s.authority_id = %s"))
        args.append(authority_id)

    where = sql.SQL("WHERE ") + sql.SQL(" AND ").join(conditions) if conditions else sql.SQL("")
    return fetch_page(cur, SESSION_COLUMNS, SESSION_FROM + where, args, SESSION_ORDER_BY, params)


def fetch_session(cur: Cursor[DictRow], session_id: str) -> DictRow | None:
    """單一場次的 SessionSummary 欄位。"""
    cur.execute(
        sql.SQL("SELECT {columns} {from_} WHERE s.session_id = %s").format(
            columns=SESSION_COLUMNS, from_=SESSION_FROM
        ),
        (session_id,),
    )
    return cur.fetchone()


def list_selling_items(
    cur: Cursor[DictRow], session_id: str, include_reserved_elsewhere: bool = False
) -> list[DictRow]:
    """場次的商品列表，依 item_id 排序。

    公開端排除在其他場次已被預約或售出的物品；Authority 的場次管理頁
    （include_reserved_elsewhere=True）列出所有上架的物品。
    """
    visible = (
        sql.SQL("")
        if include_reserved_elsewhere
        else sql.SQL("AND NOT {}").format(RESERVED_ELSEWHERE)
    )
    cur.execute(
        sql.SQL(
            """
            SELECT {columns} {from_}
            WHERE si.session_id = %s {visible}
            ORDER BY si.item_id
            """
        ).format(
            columns=SELLING_ITEM_COLUMNS,
            from_=SELLING_ITEM_FROM,
            visible=visible,
        ),
        (session_id,),
    )
    return cur.fetchall()


def fetch_selling_item(cur: Cursor[DictRow], session_id: str, item_id: str) -> DictRow | None:
    """單一上架商品：SELLING_ITEM_COLUMNS 加上 colors 與 reserved_elsewhere（是否在其他場次已有有效交易）。"""
    cur.execute(
        sql.SQL(
            """
            SELECT {columns},
                ARRAY(
                    SELECT c.color_name
                    FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
                    WHERE ic.item_id = si.item_id
                    ORDER BY c.color_id
                ) AS colors,
                {reserved_elsewhere} AS reserved_elsewhere
            {from_}
            WHERE si.session_id = %s AND si.item_id = %s
            """
        ).format(
            columns=SELLING_ITEM_COLUMNS,
            from_=SELLING_ITEM_FROM,
            reserved_elsewhere=RESERVED_ELSEWHERE,
        ),
        (session_id, item_id),
    )
    return cur.fetchone()
