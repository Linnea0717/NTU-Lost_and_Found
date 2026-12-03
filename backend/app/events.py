"""MongoDB 行為紀錄 user_event（docs/nosql.md、api.md 第 4 節「NoSQL 行為紀錄」）。

endpoint 以 BackgroundTasks 在回應送出後才寫入，寫入失敗只寫 log：

    def list_items(background: BackgroundTasks, ctx: EventContext = Depends(event_context), ...):
        if filters.has_conditions:
            background.add_task(events.write_event, events.search_event(ctx, filters, total))

MONGODB_URI 未設定（例如整合測試）時不寫入。
"""

import logging
import re
import threading
import unicodedata
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Annotated, Any

from fastapi import Depends, Header
from psycopg.rows import DictRow
from pymongo import MongoClient
from pymongo.collection import Collection

from .auth import optional_user
from .config import get_settings
from .item_search import ItemFilters

logger = logging.getLogger(__name__)

COLLECTION = "user_event"
# 連不上 MongoDB 時，背景寫入最多佔用一條執行緒這麼久（毫秒）；pymongo 預設要等 30 秒
TIMEOUT_MS = 2000

Event = dict[str, Any]

_client: MongoClient[Event] | None = None
_client_lock = threading.Lock()


def get_collection() -> Collection[Event] | None:
    """user_event collection；MONGODB_URI 未設定時為 None。

    MongoClient 在第一次寫入時建立（mongodb+srv 要查 DNS），之後共用；它本身有連線池，可跨執行緒使用。
    """
    global _client  # 修改模組層級的 _client（同 db.py 的 _pool）
    settings = get_settings()
    if not settings.mongodb_uri:
        return None
    with _client_lock:
        if _client is None:
            _client = MongoClient(
                settings.mongodb_uri,
                serverSelectionTimeoutMS=TIMEOUT_MS,
                connectTimeoutMS=TIMEOUT_MS,
                socketTimeoutMS=TIMEOUT_MS,
            )
    return _client[settings.mongodb_db][COLLECTION]


def close_client() -> None:
    """後端關閉時釋放連線（main.py 的 lifespan）；下次寫入時會重新建立。"""
    global _client
    with _client_lock:
        if _client is not None:
            _client.close()
            _client = None


def write_event(doc: Event) -> None:
    """寫入一筆事件。由 BackgroundTasks 在回應送出後執行；任何錯誤只寫 log，不影響 API。"""
    try:
        collection = get_collection()
        if collection is not None:
            collection.insert_one(doc)
    except Exception as exc:
        logger.warning("寫入 user_event 失敗（%s）：%s", doc.get("event_type"), exc)


# 手機與平板：iOS 的 iPhone、iPad、iPod，Android（手機的 UA 另含 Mobile），其他行動瀏覽器的 Mobi。
# 既有資料只有 mobile、desktop 兩種值，平板歸為 mobile；無法判定（含沒有 User-Agent）時為 desktop。
MOBILE_UA_PATTERN = re.compile(r"Mobi|Android|iPhone|iPad|iPod", re.IGNORECASE)


def device_from_user_agent(user_agent: str | None) -> str:
    return "mobile" if user_agent and MOBILE_UA_PATTERN.search(user_agent) else "desktop"


SESSION_KEY_PATTERN = re.compile(r"[0-9a-f]{12}")


def session_key_from_header(value: str | None) -> str | None:
    """X-Session-Key：前端產生的 12 碼 hex，存小寫；格式不符或未提供時為 None。"""
    if value is None:
        return None
    key = value.strip().lower()
    return key if SESSION_KEY_PATTERN.fullmatch(key) else None


def normalize_keyword(keyword: str | None) -> str | None:
    """keyword_norm：NFKC（全形轉半形）、去頭尾空白、英文轉小寫、合併連續空白。"""
    if keyword is None:
        return None
    text = unicodedata.normalize("NFKC", keyword).strip().lower()
    return re.sub(r"\s+", " ", text)


@dataclass(frozen=True)
class EventContext:
    """每筆事件共通的發送者資訊：user_id（未登入為 None）、session_key、device。"""

    user_id: str | None
    session_key: str | None
    device: str


def event_context(
    user: DictRow | None = Depends(optional_user),
    x_session_key: Annotated[str | None, Header()] = None,
    user_agent: Annotated[str | None, Header()] = None,
) -> EventContext:
    """FastAPI 依賴：從登入狀態與 X-Session-Key、User-Agent header 取得 EventContext。"""
    return EventContext(
        user_id=user["user_id"] if user is not None else None,
        session_key=session_key_from_header(x_session_key),
        device=device_from_user_agent(user_agent),
    )


def _event(event_type: str, ctx: EventContext, payload: dict[str, Any], now: datetime) -> Event:
    return {
        "event_type": event_type,
        "ts": now,  # UTC；pymongo 存成 BSON date
        "user_id": ctx.user_id,
        "session_key": ctx.session_key,
        "device": ctx.device,
        "payload": payload,
    }


def _iso_date(day: date | None) -> str | None:
    # 既有資料的日期為 YYYY-MM-DD 字串，不是 BSON date
    return day.isoformat() if day is not None else None


def search_event(ctx: EventContext, filters: ItemFilters, result_count: int) -> Event:
    """search 事件。status、floor 不在既有資料的 filters 格式中，不記錄。"""
    return _event(
        "search",
        ctx,
        {
            "keyword": filters.q,
            "keyword_norm": normalize_keyword(filters.q),
            "filters": {
                "type_ids": list(filters.type_ids),
                "building_ids": list(filters.building_ids),
                "colors": list(filters.colors),
                "found_date_from": _iso_date(filters.found_from),
                "found_date_to": _iso_date(filters.found_to),
            },
            "result_count": result_count,
        },
        datetime.now(UTC),
    )


def view_listing_event(ctx: EventContext, item: DictRow, session: DictRow) -> Event:
    """view_listing 事件：瀏覽當下的快照。

    item 為 sessions.fetch_selling_item() 的結果；在其他場次已被預約的商品，endpoint 已回 404，
    因此 already_reserved（物品當下有 pending_payment 或 completed 的 SALES）只需看此場次的 availability。
    session 為 sessions.fetch_session() 的結果。
    """
    now = datetime.now(UTC)
    start_time, end_time = session["start_time"], session["end_time"]
    return _event(
        "view_listing",
        ctx,
        {
            "item_id": item["item_id"],
            "sell_session_id": item["session_id"],  # 沿用既有資料的欄位名稱
            "type_id": item["type_id"],
            "type_name": item["type_name"],
            "price": item["price"],
            "already_reserved": item["availability"] != "available",
            "session_live": start_time <= now < end_time,
            # 負值代表場次已開始；與既有資料相同取整數秒
            "seconds_to_start": int((start_time - now).total_seconds()),
        },
        now,
    )
