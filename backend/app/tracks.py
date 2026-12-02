"""失物追蹤（api.md 第 5 節）：Track 格式的查詢與追蹤條件的寫入。

endpoint 在 routers/tracks.py。追蹤條件存在四張子表（track_item_types、track_item_buildings、
track_item_keywords、track_item_colors），某張子表沒有列代表該條件不限制。
"""

from typing import Any, Literal

from psycopg import Cursor, sql
from psycopg.rows import DictRow

from .colors import resolve_color_ids
from .errors import ApiError, FieldErrors, validation_failed
from .item_search import ITEM_FROM, SUMMARY_COLUMNS
from .pagination import PageParams, fetch_page

TrackStatus = Literal["active", "paused", "expired", "found"]
# 列表的 ?status= 參數：追蹤狀態，或 all（不限狀態）
TrackStatusParam = Literal[TrackStatus, "all"]

RECENT_NOTIFICATION_LIMIT = 5  # Track.recent_notifications 的筆數

# Track 的欄位，查詢須以 mt 為 member_track。條件與最近通知以子查詢組成 JSON 陣列
# （json_agg 沒有列時為 NULL，以 COALESCE 換成空陣列），一次查詢即可取得整筆 Track，
# 列表也不必為每筆追蹤另外查詢。JSON 中的 notify_date 是 PostgreSQL 依連線時區（db.py 設為
# Asia/Taipei）轉成的字串，formats.track() 再轉回 datetime，與其他時間欄位的格式一致。
TRACK_COLUMNS = sql.SQL(
    """
    mt.track_id, mt.created_at, mt.expires_at, mt.status,
    COALESCE((
        SELECT json_agg(json_build_object('type_id', t.type_id, 'name', t.name)
                        ORDER BY t.type_id)
        FROM track_item_types AS tt JOIN type AS t ON t.type_id = tt.type_id
        WHERE tt.track_id = mt.track_id
    ), '[]') AS types,
    COALESCE((
        SELECT json_agg(json_build_object('building_id', b.building_id, 'name', b.name)
                        ORDER BY b.building_id)
        FROM track_item_buildings AS tb JOIN building AS b ON b.building_id = tb.building_id
        WHERE tb.track_id = mt.track_id
    ), '[]') AS buildings,
    ARRAY(
        SELECT tk.keyword FROM track_item_keywords AS tk
        WHERE tk.track_id = mt.track_id
        ORDER BY tk.keyword
    ) AS keywords,
    ARRAY(
        SELECT c.color_name
        FROM track_item_colors AS tc JOIN color AS c ON c.color_id = tc.color_id
        WHERE tc.track_id = mt.track_id
        ORDER BY c.color_id
    ) AS colors,
    (SELECT COUNT(*) FROM notification AS n WHERE n.track_id = mt.track_id) AS notified_count,
    COALESCE((
        SELECT json_agg(json_build_object(
                   'notification_id', r.notification_id,
                   'notify_date', r.notify_date,
                   'item', json_build_object('item_id', r.item_id, 'name', r.name)
               ) ORDER BY r.notify_date DESC, r.notification_id DESC)
        FROM (
            SELECT n.notification_id, n.notify_date, i.item_id, i.name
            FROM notification AS n JOIN item AS i ON i.item_id = n.item_id
            WHERE n.track_id = mt.track_id
            ORDER BY n.notify_date DESC, n.notification_id DESC
            LIMIT {recent_limit}
        ) AS r
    ), '[]') AS recent_notifications
    """
).format(recent_limit=sql.Literal(RECENT_NOTIFICATION_LIMIT))

# 到期時間：建立日（臺北）+ duration_days + 1 天的 00:00（臺北），即從建立日隔天開始計算。
# {created_at} 為建立時間的 SQL；duration_days 以具名參數 %(duration_days)s 傳入。
# AT TIME ZONE 'Asia/Taipei' 把 timestamptz 轉成臺北的當地時間，date_trunc 取當天 00:00，
# 加上天數後再以 AT TIME ZONE 轉回 timestamptz。
EXPIRES_AT = sql.SQL(
    """(
        date_trunc('day', {created_at} AT TIME ZONE 'Asia/Taipei')
        + make_interval(days => %(duration_days)s + 1)
    ) AT TIME ZONE 'Asia/Taipei'"""
)


def fetch_track(cur: Cursor[DictRow], track_id: str) -> DictRow | None:
    """單筆追蹤的 Track 欄位，交給 formats.track()。"""
    cur.execute(
        sql.SQL("SELECT {columns} FROM member_track AS mt WHERE mt.track_id = %s").format(
            columns=TRACK_COLUMNS
        ),
        (track_id,),
    )
    return cur.fetchone()


# 新到舊；track_id 讓同一時間建立的追蹤順序固定
TRACK_ORDER_BY = sql.SQL("mt.created_at DESC, mt.track_id DESC")


def search_tracks(
    cur: Cursor[DictRow], user_id: str, statuses: list[TrackStatusParam], params: PageParams
) -> tuple[list[DictRow], dict[str, Any]]:
    """會員的一頁追蹤；statuses 為空或含 all 時不限狀態。"""
    from_where: sql.Composable = sql.SQL("FROM member_track AS mt WHERE mt.user_id = %s")
    args: list[Any] = [user_id]
    if statuses and "all" not in statuses:
        from_where += sql.SQL(" AND mt.status = ANY(%s)")
        args.append(list(statuses))
    return fetch_page(cur, TRACK_COLUMNS, from_where, args, TRACK_ORDER_BY, params)


def search_notifications(
    cur: Cursor[DictRow], track_id: str, params: PageParams
) -> tuple[list[DictRow], dict[str, Any]]:
    """追蹤的一頁通知，依 notify_date 新到舊；rows 交給 formats.notification()。"""
    return fetch_page(
        cur,
        sql.SQL("n.notification_id, n.notify_date, {columns}").format(columns=SUMMARY_COLUMNS),
        ITEM_FROM
        + sql.SQL("JOIN notification AS n ON n.item_id = i.item_id WHERE n.track_id = %s"),
        [track_id],
        sql.SQL("n.notify_date DESC, n.notification_id DESC"),
        params,
    )


def check_owner(cur: Cursor[DictRow], track_id: str, user_id: str, lock: bool = False) -> DictRow:
    """追蹤不存在回 404；不是 user_id 的追蹤回 403。回傳 status 與 expired（expires_at 已過）。

    lock 時以 FOR UPDATE 鎖住追蹤列，讓狀態檢查到寫入之間不會被排程或其他請求改掉。
    """
    cur.execute(
        sql.SQL(
            """
            SELECT user_id, status, expires_at <= now() AS expired
            FROM member_track WHERE track_id = %s {lock}
            """
        ).format(lock=sql.SQL("FOR UPDATE") if lock else sql.SQL("")),
        (track_id,),
    )
    track = cur.fetchone()
    if track is None:
        raise ApiError(404, "NOT_FOUND", "找不到此追蹤")
    if track["user_id"] != user_id:
        raise ApiError(403, "FORBIDDEN", "沒有權限")
    return track


def require_modifiable(track: DictRow) -> None:
    """expired、found 的追蹤不可修改條件，也不可暫停或恢復（409 TRACK_EXPIRED），只能刪除。

    expires_at 已過但排程 expire_tracks 尚未把狀態改為 expired 時，同樣視為到期，
    狀態留給排程轉換。track 為 check_owner() 的結果。
    """
    if track["status"] in ("expired", "found") or track["expired"]:
        raise ApiError(409, "TRACK_EXPIRED", "已到期或已找到的追蹤不可修改")


def check_conditions(
    cur: Cursor[DictRow], type_ids: list[str], building_ids: list[str], colors: list[str]
) -> tuple[list[str], list[str], list[str]]:
    """確認類別、建築物、顏色都存在，回傳去除重複後的 (type_ids, building_ids, color_ids)。

    任一查不到回 422，errors 列出所有有問題的欄位。
    """
    # dict.fromkeys 去除重複並保留順序
    type_ids = list(dict.fromkeys(type_ids))
    building_ids = list(dict.fromkeys(building_ids))
    cur.execute(
        """
        SELECT ARRAY(SELECT type_id::text FROM type WHERE type_id = ANY(%s)) AS types,
               ARRAY(SELECT building_id::text FROM building WHERE building_id = ANY(%s))
                   AS buildings
        """,
        (type_ids, building_ids),
    )
    row = cur.fetchone()
    assert row is not None

    errors: FieldErrors = {}
    if missing := [v for v in type_ids if v not in row["types"]]:
        errors["type_ids"] = [f"找不到類別：{'、'.join(missing)}"]
    if missing := [v for v in building_ids if v not in row["buildings"]]:
        errors["building_ids"] = [f"找不到建築物：{'、'.join(missing)}"]
    found_colors = resolve_color_ids(cur, colors, errors)
    if errors:
        raise validation_failed(errors)
    return type_ids, building_ids, found_colors


def replace_conditions(
    cur: Cursor[DictRow],
    track_id: str,
    type_ids: list[str],
    building_ids: list[str],
    keywords: list[str],
    color_ids: list[str],
) -> None:
    """把追蹤的四種條件換成新的值（建立時子表還沒有列，DELETE 不影響任何列）。

    空陣列代表不限制，該子表不寫入任何列。子表的 PK 含值本身，因此值不可重複：
    type_ids、building_ids、color_ids 須為 check_conditions() 的結果（已去除重複），
    keywords 在這裡去除重複。
    """
    for table in (
        "track_item_types",
        "track_item_buildings",
        "track_item_keywords",
        "track_item_colors",
    ):
        cur.execute(
            sql.SQL("DELETE FROM {} WHERE track_id = %s").format(sql.Identifier(table)),
            (track_id,),
        )
    cur.execute(
        "INSERT INTO track_item_types (track_id, type_id)"
        " SELECT %s, type_id FROM unnest(%s::text[]) AS type_id",
        (track_id, type_ids),
    )
    cur.execute(
        "INSERT INTO track_item_buildings (track_id, building_id)"
        " SELECT %s, building_id FROM unnest(%s::text[]) AS building_id",
        (track_id, building_ids),
    )
    cur.execute(
        "INSERT INTO track_item_keywords (track_id, keyword)"
        " SELECT %s, keyword FROM unnest(%s::text[]) AS keyword",
        (track_id, list(dict.fromkeys(keywords))),
    )
    cur.execute(
        "INSERT INTO track_item_colors (track_id, color_id)"
        " SELECT %s, color_id FROM unnest(%s::text[]) AS color_id",
        (track_id, color_ids),
    )


# 追蹤 mt 的條件是否符合物品 i（decisions.md「追蹤條件的比對語意」）：四種條件全部符合；
# 同一種條件內的值符合任一即可；子表沒有列代表不限制。關鍵字以 position() 做不分大小寫的
# 部分比對，不使用 LIKE，關鍵字中的 % 與 _ 照字面比對；description 為 NULL 時只比對 name。
# 登記領回時設為 found 與排程 notify_tracks（ticket 13）共用。
TRACK_MATCHES_ITEM = sql.SQL(
    """(
        (NOT EXISTS (SELECT 1 FROM track_item_types AS tt WHERE tt.track_id = mt.track_id)
         OR EXISTS (SELECT 1 FROM track_item_types AS tt
                    WHERE tt.track_id = mt.track_id AND tt.type_id = i.type_id))
    AND (NOT EXISTS (SELECT 1 FROM track_item_buildings AS tb WHERE tb.track_id = mt.track_id)
         OR EXISTS (SELECT 1 FROM track_item_buildings AS tb
                    WHERE tb.track_id = mt.track_id AND tb.building_id = i.found_building_id))
    AND (NOT EXISTS (SELECT 1 FROM track_item_keywords AS tk WHERE tk.track_id = mt.track_id)
         OR EXISTS (SELECT 1 FROM track_item_keywords AS tk
                    WHERE tk.track_id = mt.track_id
                      AND (position(lower(tk.keyword) IN lower(i.name)) > 0
                           OR position(lower(tk.keyword) IN lower(i.description)) > 0)))
    AND (NOT EXISTS (SELECT 1 FROM track_item_colors AS tc WHERE tc.track_id = mt.track_id)
         OR EXISTS (SELECT 1 FROM track_item_colors AS tc
                    JOIN item_colors AS ic ON ic.color_id = tc.color_id
                    WHERE tc.track_id = mt.track_id AND ic.item_id = i.item_id))
    )"""
)


def mark_found(cur: Cursor[DictRow], user_id: str, item_id: str) -> None:
    """會員以認領碼領回物品時，把他符合此物品的 active、paused 追蹤設為 found。

    expires_at 已過的追蹤視為到期（同 require_modifiable），留給排程轉為 expired。

    先以 FOR UPDATE 鎖住該會員可能變更的追蹤，再以另一個 UPDATE 比對：READ COMMITTED 下
    每個陳述式取新的快照，若剛才等待的是修改追蹤條件的 transaction，UPDATE 讀到的是它
    commit 後的條件。只用一個 UPDATE 時，等鎖後只會重新檢查 member_track 的列，條件子表
    仍是等鎖前的舊快照。
    """
    cur.execute(
        """
        SELECT track_id FROM member_track
        WHERE user_id = %s AND status IN ('active', 'paused')
        ORDER BY track_id
        FOR UPDATE
        """,
        (user_id,),
    )
    cur.execute(
        sql.SQL(
            """
            UPDATE member_track AS mt
            SET status = 'found'
            FROM item AS i
            WHERE i.item_id = %s
              AND mt.user_id = %s
              AND mt.status IN ('active', 'paused')
              AND mt.expires_at > now()
              AND {matches}
            """
        ).format(matches=TRACK_MATCHES_ITEM),
        (item_id, user_id),
    )
