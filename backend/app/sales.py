"""交易（sales）的查詢：Sale 格式的欄位，交給 formats.sale()。

Sale 的 authority 是場次的保管單位（付款與取貨的地方），payment_deadline 為 order_time + 7 天。
"""

from psycopg import Cursor, sql
from psycopg.rows import DictRow

SALE_COLUMNS = sql.SQL(
    """
    sa.sale_id, sa.item_id, sa.session_id, s.start_time, s.end_time,
    si.selling_name, si.photo_url, si.price,
    i.type_id, t.name AS type_name,
    s.authority_id, au.user_name AS authority_name,
    a.building_id AS authority_building_id, ab.name AS authority_building_name,
    sa.order_time, sa.order_time + INTERVAL '7 days' AS payment_deadline,
    sa.pickup_time, sa.status
    """
)

SALE_FROM = sql.SQL(
    """
    FROM sales AS sa
    JOIN selling_item AS si ON si.item_id = sa.item_id AND si.session_id = sa.session_id
    JOIN selling_session AS s ON s.session_id = sa.session_id
    JOIN item AS i ON i.item_id = sa.item_id
    JOIN type AS t ON t.type_id = i.type_id
    JOIN authorities AS a ON a.user_id = s.authority_id
    JOIN users AS au ON au.user_id = s.authority_id
    JOIN building AS ab ON ab.building_id = a.building_id
    """
)


def fetch_active_sale(
    cur: Cursor[DictRow], session_id: str, item_id: str, buyer_user_id: str
) -> DictRow | None:
    """買家對此場次此商品的有效交易（pending_payment 或 completed），沒有時回傳 None。

    同一件物品最多一筆有效交易（預約時以 row lock 保證），因此至多一筆。
    """
    cur.execute(
        sql.SQL(
            """
            SELECT {columns} {from_}
            WHERE sa.session_id = %s AND sa.item_id = %s AND sa.buyer_user_id = %s
              AND sa.status IN ('pending_payment', 'completed')
            """
        ).format(columns=SALE_COLUMNS, from_=SALE_FROM),
        (session_id, item_id, buyer_user_id),
    )
    return cur.fetchone()
