"""查詢結果（dict row）→ api.md 第 1 節的回傳格式。

SQL 以欄位原名 SELECT，這裡只挑出格式需要的欄位，避免多回傳資料表欄位。
"""

from datetime import datetime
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


def type_ref(row: DictRow) -> Json:
    """TypeRef：row 需有 type_id、type_name。"""
    return {"type_id": row["type_id"], "name": row["type_name"]}


def authority_ref(row: DictRow) -> Json:
    """AuthorityRef：row 需有 authority_id、authority_name、authority_building_id、authority_building_name。"""
    return {
        "user_id": row["authority_id"],
        "user_name": row["authority_name"],
        "building": building_ref(row["authority_building_id"], row["authority_building_name"]),
    }


def session_ref(row: DictRow) -> Json:
    """SessionRef：row 需有 session_id、start_time、end_time。"""
    return {
        "session_id": row["session_id"],
        "start_time": row["start_time"],
        "end_time": row["end_time"],
    }


def item_summary(row: DictRow) -> Json:
    """ItemSummary：row 的欄位見 item_search.SUMMARY_COLUMNS。"""
    return {
        "item_id": row["item_id"],
        "name": row["name"],
        "type": type_ref(row),
        "colors": row["colors"],
        "description": row["description"],
        "found_time": row["found_time"],
        "record_time": row["record_time"],
        "found_building": building_ref(row["found_building_id"], row["found_building_name"]),
        "found_floor": row["found_floor"],
        "authority": authority_ref(row),
        "current_status": row["current_status"],
        "claim_deadline": row["claim_deadline"],
    }


def item_detail(row: DictRow) -> Json:
    """ItemDetail：公開的物品詳情，不含領回者資料與狀態歷程。"""
    return {
        **item_summary(row),  # ** 展開 ItemSummary 的所有欄位（含 description），再加上 location_description
        "location_description": row["location_description"],
    }


def authority_item_detail(
    row: DictRow,
    history: list[DictRow],
    reclaimed: DictRow | None,
    listings: list[DictRow],
) -> Json:
    """AuthorityItemDetail：row 另有 preserve_deadline；其餘參數的欄位見 authority_items.fetch_detail()。"""
    return {
        **item_detail(row),
        "status_history": [
            {"status": h["status"], "last_update_time": h["last_update_time"]} for h in history
        ],
        "reclaimed": reclaimed_info(reclaimed) if reclaimed is not None else None,
        "listings": [listing_ref(r) for r in listings],
        "preserve_deadline": row["preserve_deadline"],
    }


def overdue_item(row: DictRow, active_sessions: list[DictRow]) -> Json:
    """OverdueItem：row 的欄位見 overdue.SELLABLE_COLUMNS；active_sessions 為已上架且尚未結束的場次。"""
    return {
        **item_summary(row),
        "overdue_action": row["overdue_action"],
        "preserve_deadline": row["preserve_deadline"],
        "active_sessions": [session_ref(r) for r in active_sessions],
    }


def disposal_item(row: DictRow) -> Json:
    """DisposalItem：row 的欄位見 overdue.DISPOSAL_COLUMNS。"""
    return {
        **item_summary(row),
        "overdue_action": row["overdue_action"],
        "waiting_since": row["waiting_since"],
    }


def reclaimed_info(row: DictRow) -> Json:
    """ReclaimedInfo：item_reclaimed 除 item_id 以外的欄位。"""
    return {
        "claimant_user_id": row["claimant_user_id"],
        "claimant_student_id": row["claimant_student_id"],
        "claimant_name": row["claimant_name"],
        "claimant_phone_number": row["claimant_phone_number"],
        "claimant_id_last4": row["claimant_id_last4"],
        "reclaimed_time": row["reclaimed_time"],
    }


def listing_ref(row: DictRow) -> Json:
    """ListingRef：物品的一次上架，row 需有 SessionRef 的欄位與 selling_name、price。"""
    return {**session_ref(row), "selling_name": row["selling_name"], "price": row["price"]}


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


def admin_user(row: DictRow) -> Json:
    """AdminUser：Me 加上 status（只在 Admin API 回傳）。"""
    return {**me(row), "status": row["status"]}


def session_summary(row: DictRow) -> Json:
    """SessionSummary：row 的欄位見 sessions.SESSION_COLUMNS。"""
    return {
        **session_ref(row),
        "authority": authority_ref(row),
        "phase": row["phase"],
        "item_count": row["item_count"],
        "sold_count": row["sold_count"],
    }


def session_detail(row: DictRow, items: list[DictRow]) -> Json:
    """SessionDetail：items 的欄位見 sessions.SELLING_ITEM_COLUMNS。"""
    return {**session_summary(row), "items": [selling_item_summary(i) for i in items]}


def selling_item_summary(row: DictRow) -> Json:
    """SellingItemSummary：row 的欄位見 sessions.SELLING_ITEM_COLUMNS。"""
    return {
        "item_id": row["item_id"],
        "session_id": row["session_id"],
        "selling_name": row["selling_name"],
        "photo_url": row["photo_url"],
        "price": row["price"],
        "type": type_ref(row),
        "description": row["description"],
        "availability": row["availability"],
    }


def selling_item_detail(row: DictRow, session: DictRow, my_sale: DictRow | None) -> Json:
    """SellingItemDetail：row 另有 colors；session 為場次的 SessionSummary 欄位；my_sale 為 Sale 欄位或 None。"""
    return {
        **selling_item_summary(row),
        "session": session_summary(session),
        "colors": row["colors"],
        "my_sale": sale(my_sale) if my_sale is not None else None,
    }


def sale(row: DictRow) -> Json:
    """Sale：row 的欄位見 sales.SALE_COLUMNS；authority 為場次的保管單位。"""
    return {
        "sale_id": row["sale_id"],
        "item_id": row["item_id"],
        "session": session_ref(row),
        "selling_name": row["selling_name"],
        "photo_url": row["photo_url"],
        "price": row["price"],
        "type": type_ref(row),
        "authority": authority_ref(row),
        "order_time": row["order_time"],
        "payment_deadline": row["payment_deadline"],
        "pickup_time": row["pickup_time"],
        "status": row["status"],
    }


def authority_sale(row: DictRow) -> Json:
    """AuthoritySale：Sale 加上買家的聯絡資料；row 需以 sales.fetch_sale(with_buyer=True) 查詢。"""
    return {
        **sale(row),
        "buyer": {
            "user_id": row["buyer_user_id"],
            "user_name": row["buyer_name"],
            "phone_number": row["buyer_phone_number"],
            "email": row["buyer_email"],
        },
    }


def track(row: DictRow) -> Json:
    """Track：row 的欄位見 tracks.TRACK_COLUMNS；types、buildings、recent_notifications 已由 SQL 組成
    TypeRef[]、BuildingRef[]、NotificationBrief[]。

    JSON 中的 notify_date 是 PostgreSQL 產生的字串（小數秒位數與 Python 不同，例如 .12 與 .120000），
    轉回 datetime 後由 FastAPI 輸出，與 Notification.notify_date 的字串相同。"""
    return {
        "track_id": row["track_id"],
        "types": row["types"],
        "buildings": row["buildings"],
        "keywords": row["keywords"],
        "colors": row["colors"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "status": row["status"],
        "notified_count": row["notified_count"],
        "recent_notifications": [
            {**n, "notify_date": datetime.fromisoformat(n["notify_date"])}
            for n in row["recent_notifications"]
        ],
    }


def my_reclaimed(row: DictRow) -> Json:
    """MyReclaimed：row 為 ItemSummary 的欄位加上 reclaimed_time；不含領回者的個人資料。"""
    return {"item": item_summary(row), "reclaimed_time": row["reclaimed_time"]}


def notification(row: DictRow) -> Json:
    """Notification：row 為 ItemSummary 的欄位（item_search.SUMMARY_COLUMNS）加上 notification_id、notify_date。"""
    return {
        "notification_id": row["notification_id"],
        "notify_date": row["notify_date"],
        "item": item_summary(row),
    }


def log_entry(row: DictRow) -> Json:
    """LogEntry：row 的欄位見 logs.search_logs()；不適用的欄位為 None。"""
    return {
        "time": row["time"],
        "type": row["type"],
        "event": row["event"],
        # ItemRef；追蹤建立（track_created）沒有物品，為 None
        "item": (
            {"item_id": row["item_id"], "name": row["item_name"]}
            if row["item_id"] is not None
            else None
        ),
        "sale_id": row["sale_id"],
        "track_id": row["track_id"],
        "status": row["status"],
        "claimant_name": row["claimant_name"],
        "actor": {"user_id": row["actor_id"], "user_name": row["actor_name"]},
    }
