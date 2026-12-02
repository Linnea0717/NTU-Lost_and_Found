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


def building_ref(building_id: str, name: str) -> Json:
    """BuildingRef。"""
    return {"building_id": building_id, "name": name}


def item_summary(row: DictRow) -> Json:
    """ItemSummary：row 的欄位見 item_search.SUMMARY_COLUMNS。"""
    return {
        "item_id": row["item_id"],
        "name": row["name"],
        "type": {"type_id": row["type_id"], "name": row["type_name"]},
        "colors": row["colors"],
        "found_time": row["found_time"],
        "record_time": row["record_time"],
        "found_building": building_ref(row["found_building_id"], row["found_building_name"]),
        "found_floor": row["found_floor"],
        "authority": {
            "user_id": row["authority_id"],
            "user_name": row["authority_name"],
            "building": building_ref(
                row["authority_building_id"], row["authority_building_name"]
            ),
        },
        "current_status": row["current_status"],
        "claim_deadline": row["claim_deadline"],
    }


def item_detail(row: DictRow) -> Json:
    """ItemDetail：公開的物品詳情，不含領回者資料與狀態歷程。"""
    return {
        **item_summary(row),  # ** 展開 ItemSummary 的所有欄位，再加上以下兩個
        "description": row["description"],
        "location_description": row["location_description"],
    }


def authority(row: DictRow) -> Json:
    """Authority：AuthorityRef 加上聯絡方式。"""
    return {
        "user_id": row["user_id"],
        "user_name": row["user_name"],
        "building": building_ref(row["building_id"], row["building_name"]),
        "email": row["email"],
        "phone_number": row["phone_number"],
    }


def me(row: DictRow) -> Json:
    """Me：row 來自 auth.USER_SELECT；building 僅 Authority 有值。"""
    building = (
        building_ref(row["building_id"], row["building_name"])
        if row["building_id"] is not None
        else None
    )
    return {
        "user_id": row["user_id"],
        "user_name": row["user_name"],
        "email": row["email"],
        "phone_number": row["phone_number"],
        "role": row["role"],
        "building": building,
    }
