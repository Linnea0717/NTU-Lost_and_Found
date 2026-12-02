"""查詢結果（dict row）→ api.md 第 1 節的回傳格式。

SQL 以欄位原名 SELECT，這裡只挑出格式需要的欄位，避免多回傳資料表欄位。
"""

from typing import Any

from psycopg.rows import DictRow

Json = dict[str, Any]


def building(row: DictRow) -> Json:
    return {
        "building_id": row["building_id"],
        "name": row["name"],
        "department": row["department"],
    }


def type_(row: DictRow) -> Json:
    """Type（名稱加底線是為了避開 Python 內建的 type）；max_preserve_days 來自 LEFT JOIN sell_rule，沒有紀錄時為 None。"""
    return {
        "type_id": row["type_id"],
        "name": row["name"],
        "max_claim_days": row["max_claim_days"],
        "overdue_action": row["overdue_action"],
        "max_preserve_days": row["max_preserve_days"],
    }


def me(row: DictRow) -> Json:
    """Me：row 來自 auth.USER_SELECT；building 僅 Authority 有值。"""
    building_ref = (
        {"building_id": row["building_id"], "name": row["building_name"]}
        if row["building_id"] is not None
        else None
    )
    return {
        "user_id": row["user_id"],
        "user_name": row["user_name"],
        "email": row["email"],
        "phone_number": row["phone_number"],
        "role": row["role"],
        "building": building_ref,
    }
