"""Authority 物品管理（api.md 7.1）的查詢：詳情、保管單位檢查、欄位參照的驗證。

endpoint 在 routers/authority_items.py；狀態變更經過 item_status.change_status()。
"""

from psycopg import Cursor, sql
from psycopg.rows import DictRow

from . import formats
from .errors import ApiError, FieldErrors, validation_failed
from .item_search import ITEM_FROM, SUMMARY_COLUMNS
from .item_status import PRESERVE_DEADLINE


def check_owner(item: DictRow | None, user: DictRow) -> DictRow:
    """物品不存在回 404；不是登入者保管的物品回 403（同建築物的 Authority 也一樣）。"""
    if item is None:
        raise ApiError(404, "NOT_FOUND", "找不到此物品")
    if item["authority_id"] != user["user_id"]:
        raise ApiError(403, "FORBIDDEN", "沒有權限")
    return item


def fetch_detail_row(cur: Cursor[DictRow], item_id: str) -> DictRow | None:
    """ItemDetail 的欄位加上 preserve_deadline（類別沒有 sell_rule 時為 NULL）。"""
    cur.execute(
        sql.SQL(
            """
            SELECT {columns}, i.description, i.location_description,
                   {preserve_deadline} AS preserve_deadline
            {from_}
            LEFT JOIN sell_rule AS sr ON sr.type_id = i.type_id
            WHERE i.item_id = %s
            """
        ).format(columns=SUMMARY_COLUMNS, from_=ITEM_FROM, preserve_deadline=PRESERVE_DEADLINE),
        (item_id,),
    )
    return cur.fetchone()


def build_detail(cur: Cursor[DictRow], row: DictRow) -> formats.Json:
    """以 fetch_detail_row() 的結果為基礎，再查出狀態歷程、領回紀錄、上架紀錄，組成 AuthorityItemDetail。"""
    item_id = row["item_id"]
    cur.execute(
        """
        SELECT status, last_update_time
        FROM item_status
        WHERE item_id = %s
        ORDER BY last_update_time
        """,
        (item_id,),
    )
    history = cur.fetchall()

    cur.execute(
        """
        -- claimant_student_id 為 CHAR(9)：較短的值在 DB 中補空白，以 rtrim 去除
        SELECT claimant_user_id, rtrim(claimant_student_id) AS claimant_student_id, claimant_name,
               claimant_phone_number, claimant_id_last4, reclaimed_time
        FROM item_reclaimed
        WHERE item_id = %s
        """,
        (item_id,),
    )
    reclaimed = cur.fetchone()

    cur.execute(
        """
        SELECT s.session_id, s.start_time, s.end_time, si.selling_name, si.price
        FROM selling_item AS si
        JOIN selling_session AS s ON s.session_id = si.session_id
        WHERE si.item_id = %s
        ORDER BY s.start_time, s.session_id
        """,
        (item_id,),
    )
    listings = cur.fetchall()

    return formats.authority_item_detail(row, history, reclaimed, listings)


def fetch_detail(cur: Cursor[DictRow], item_id: str) -> formats.Json:
    """剛寫入的物品（一定存在）的 AuthorityItemDetail。"""
    row = fetch_detail_row(cur, item_id)
    assert row is not None
    return build_detail(cur, row)


def check_references(
    cur: Cursor[DictRow], type_id: str, building_id: str, colors: list[str]
) -> list[str]:
    """確認類別、建築物存在，並把顏色名稱轉成 color_id 回傳（已去除重複）。

    任一查不到回 422，errors 列出所有有問題的欄位。
    """
    errors: FieldErrors = {}

    cur.execute(
        """
        SELECT EXISTS (SELECT 1 FROM type WHERE type_id = %s) AS type_exists,
               EXISTS (SELECT 1 FROM building WHERE building_id = %s) AS building_exists
        """,
        (type_id, building_id),
    )
    row = cur.fetchone()
    assert row is not None
    if not row["type_exists"]:
        errors["type_id"] = ["找不到此類別"]
    if not row["building_exists"]:
        errors["found_building_id"] = ["找不到此建築物"]

    # dict.fromkeys 去除重複並保留順序
    names = list(dict.fromkeys(colors))
    # color.color_name 在 Supabase 上沒有 UNIQUE：名稱重複時取最小的 color_id
    cur.execute(
        """
        SELECT color_name, MIN(color_id) AS color_id
        FROM color
        WHERE color_name = ANY(%s)
        GROUP BY color_name
        """,
        (names,),
    )
    found = {r["color_name"]: r["color_id"] for r in cur.fetchall()}
    unknown = [name for name in names if name not in found]
    if unknown:
        errors["colors"] = [f"找不到顏色：{'、'.join(unknown)}"]

    if errors:
        raise validation_failed(errors)
    return [found[name] for name in names]


def replace_colors(cur: Cursor[DictRow], item_id: str, color_ids: list[str]) -> None:
    """把物品的顏色換成 color_ids（登錄時物品還沒有顏色，DELETE 不影響任何列）。"""
    cur.execute("DELETE FROM item_colors WHERE item_id = %s", (item_id,))
    cur.execute(
        """
        INSERT INTO item_colors (item_id, color_id)
        SELECT %s, color_id FROM unnest(%s::text[]) AS color_id
        """,
        (item_id, color_ids),
    )

