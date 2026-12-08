"""公開販售場次（api.md 第 6 節）：場次列表、場次詳情、販售商品詳情。

場次的 phase 依現在時間計算，因此測試自行建立相對於 now() 的場次（保管單位 USER0012，
匯入資料中沒有它的場次），只比對這些場次；匯入資料的 SESSION49001 只用來核對欄位值。
"""

from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from .test_auth import bearer, register

AUTHORITY_ID = "USER0012"  # 第二學生活動中心（二活）管理室
AUTHORITY_REF = {
    "user_id": "USER0012",
    "user_name": "第二學生活動中心（二活）管理室",
    "building": {"building_id": "BD025", "name": "第二學生活動中心（二活）"},
}

# 測試場次：(session_id, start_time 相對 now(), end_time 相對 now())
ONGOING = "SESSION90001"  # 主要場次，商品各有不同的交易狀態
ONGOING_OTHER = "SESSION90002"  # 與 ONGOING 同時上架部分物品
UPCOMING_SOON = "SESSION90003"
UPCOMING_LATER = "SESSION90004"
ENDED = "SESSION90005"
SESSIONS = [
    (ONGOING, "-1 hour", "1 hour"),
    (ONGOING_OTHER, "-2 hours", "2 hours"),
    (UPCOMING_SOON, "1 day", "1 day 1 hour"),
    (UPCOMING_LATER, "2 days", "3 days"),
    (ENDED, "-3 days", "-2 days"),
]

# USER0012 保管的物品
RESERVED = "ITEM1700352"  # ONGOING 有 pending_payment 交易，也上架在 ONGOING_OTHER
SOLD = "ITEM1800324"  # ONGOING 有 completed 交易，也上架在 ONGOING_OTHER
AVAILABLE = "ITEM1800326"  # 兩個場次都上架，沒有交易
CANCELLED = "ITEM1900515"  # 只在 ONGOING，交易已取消
LISTINGS = [
    (RESERVED, ONGOING, 100),
    (RESERVED, ONGOING_OTHER, 120),
    (SOLD, ONGOING, 80),
    (SOLD, ONGOING_OTHER, 90),
    (AVAILABLE, ONGOING, 50),
    (AVAILABLE, ONGOING_OTHER, 60),
    (CANCELLED, ONGOING, 30),
]


@pytest.fixture(scope="module")
def buyer(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, Any]:
    """建立測試場次、上架與交易；回傳買家的 { token, expires_at, user }。"""
    account = register(client)
    buyer_id = account["user"]["user_id"]
    for session_id, start, end in SESSIONS:
        test_db.execute(
            """
            INSERT INTO selling_session (session_id, authority_id, start_time, end_time)
            VALUES (%s, %s, now() + %s::interval, now() + %s::interval)
            """,
            (session_id, AUTHORITY_ID, start, end),
        )
    for item_id, session_id, price in LISTINGS:
        test_db.execute(
            """
            INSERT INTO selling_item (item_id, session_id, selling_name, photo_url, price)
            VALUES (%s, %s, %s, NULL, %s)
            """,
            (item_id, session_id, f"刊登 {item_id}", price),
        )
    sales = [
        ("SALE90001", RESERVED, "pending_payment", "2026-12-01 10:00:00+08"),
        ("SALE90002", SOLD, "completed", "2026-12-01 11:00:00+08"),
        ("SALE90003", CANCELLED, "cancelled", "2026-12-01 12:00:00+08"),
    ]
    for sale_id, item_id, status, order_time in sales:
        test_db.execute(
            """
            INSERT INTO sales (sale_id, item_id, session_id, buyer_user_id, order_time, status)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (sale_id, item_id, ONGOING, buyer_id, order_time, status),
        )
    return account


def get_data(client: TestClient, path: str, **kwargs: Any) -> Any:
    res = client.get(path, **kwargs)
    assert res.status_code == 200, res.json()
    return res.json()["data"]


def own_session_ids(sessions: list[dict[str, Any]]) -> list[str]:
    """只留下測試建立的場次，保持回傳順序。"""
    own = {s[0] for s in SESSIONS}
    return [s["session_id"] for s in sessions if s["session_id"] in own]


def test_sessions_are_ordered_by_phase_then_start_time(
    client: TestClient, buyer: dict[str, Any]
) -> None:
    sessions = get_data(client, "/api/sessions", params={"authority_id": AUTHORITY_ID})
    assert own_session_ids(sessions) == [
        ONGOING_OTHER,  # 進行中，較早開始
        ONGOING,
        UPCOMING_SOON,
        UPCOMING_LATER,
        ENDED,
    ]
    phases = {s["session_id"]: s["phase"] for s in sessions}
    assert phases[ONGOING] == "ongoing"
    assert phases[UPCOMING_SOON] == "upcoming"
    assert phases[ENDED] == "ended"


def test_phase_filter_is_multi_select(client: TestClient, buyer: dict[str, Any]) -> None:
    sessions = get_data(
        client,
        "/api/sessions",
        params={"authority_id": AUTHORITY_ID, "phase": ["ongoing", "upcoming"]},
    )
    assert own_session_ids(sessions) == [ONGOING_OTHER, ONGOING, UPCOMING_SOON, UPCOMING_LATER]

    ended = get_data(client, "/api/sessions", params={"phase": "ended"})
    assert ENDED in own_session_ids(ended)
    assert {s["phase"] for s in ended} == {"ended"}


def test_unknown_phase_is_rejected(client: TestClient) -> None:
    res = client.get("/api/sessions", params={"phase": "cancelled"})
    assert res.status_code == 422
    assert res.json()["errors"] == {"phase": ["不是允許的值"]}


def test_authority_filter(client: TestClient, buyer: dict[str, Any]) -> None:
    sessions = get_data(client, "/api/sessions", params={"authority_id": "USER0049"})
    assert [s["session_id"] for s in sessions] == ["SESSION49001"]


def test_session_list_is_paginated(client: TestClient, buyer: dict[str, Any]) -> None:
    res = client.get("/api/sessions", params={"authority_id": AUTHORITY_ID, "page_size": 2})
    assert res.status_code == 200
    body = res.json()
    assert body["meta"] == {"page": 1, "page_size": 2, "total": 7, "total_capped": False}
    assert len(body["data"]) == 2


def test_session_summary_counts_exclude_items_reserved_elsewhere(
    client: TestClient, buyer: dict[str, Any]
) -> None:
    sessions = get_data(client, "/api/sessions", params={"authority_id": AUTHORITY_ID})
    by_id = {s["session_id"]: s for s in sessions}
    main = by_id[ONGOING]
    assert main["authority"] == AUTHORITY_REF
    assert main["item_count"] == 4
    assert main["sold_count"] == 1
    # RESERVED、SOLD 已在 ONGOING 成交或被預約，ONGOING_OTHER 只剩 AVAILABLE
    assert by_id[ONGOING_OTHER]["item_count"] == 1
    assert by_id[ONGOING_OTHER]["sold_count"] == 0
    assert by_id[UPCOMING_SOON]["item_count"] == 0


def test_seed_session_summary(client: TestClient) -> None:
    session = get_data(client, "/api/sessions/SESSION49001")
    session.pop("items")
    session.pop("phase")  # 依現在時間而定，由上面的測試核對
    assert session == {
        "session_id": "SESSION49001",
        "authority": {
            "user_id": "USER0049",
            "user_name": "總圖一樓服務台",
            "building": {"building_id": "BD014", "name": "總圖書館"},
        },
        "start_time": "2026-11-06T00:00:00+08:00",
        "end_time": "2027-01-06T23:59:59+08:00",
        "item_count": 8,
        "sold_count": 0,
    }


def test_session_detail_lists_selling_items_with_availability_in_this_session(
    client: TestClient, buyer: dict[str, Any]
) -> None:
    session = get_data(client, f"/api/sessions/{ONGOING}")
    availability = {i["item_id"]: i["availability"] for i in session["items"]}
    assert availability == {
        RESERVED: "reserved",
        SOLD: "sold",
        AVAILABLE: "available",
        CANCELLED: "available",
    }
    assert session["item_count"] == len(session["items"])
    assert session["phase"] == "ongoing"

    other = get_data(client, f"/api/sessions/{ONGOING_OTHER}")
    assert [i["item_id"] for i in other["items"]] == [AVAILABLE]
    assert other["item_count"] == 1


def test_selling_item_summary_has_type_and_description(client: TestClient) -> None:
    session = get_data(client, "/api/sessions/SESSION49001")
    items = {i["item_id"]: i for i in session["items"]}
    assert items["ITEM1201291"] == {
        "item_id": "ITEM1201291",
        "session_id": "SESSION49001",
        "selling_name": "20000mAh 白色行動電源",
        "photo_url": "https://pub-dd46c1d64e9249e59c26a8e9d4b80c5e.r2.dev/SESSION49001/ITEM1201291.jpg",
        "price": 200,
        "type": {"type_id": "TYPE12", "name": "3C相關"},
        "description": "白色行動電源(20000mAh)",
        "availability": "available",
    }
    assert items["ITEM1900442"]["availability"] == "reserved"  # SALE49001


def test_unknown_session_is_404(client: TestClient) -> None:
    res = client.get("/api/sessions/SESSION99999")
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_selling_item_detail_for_guest(client: TestClient) -> None:
    item = get_data(client, "/api/sessions/SESSION49001/items/ITEM1201291")
    session = item.pop("session")
    assert session["session_id"] == "SESSION49001"
    assert session["item_count"] == 8
    assert "items" not in session
    assert item == {
        "item_id": "ITEM1201291",
        "session_id": "SESSION49001",
        "selling_name": "20000mAh 白色行動電源",
        "photo_url": "https://pub-dd46c1d64e9249e59c26a8e9d4b80c5e.r2.dev/SESSION49001/ITEM1201291.jpg",
        "price": 200,
        "type": {"type_id": "TYPE12", "name": "3C相關"},
        "description": "白色行動電源(20000mAh)",
        "availability": "available",
        "colors": ["白色"],
        "my_sale": None,
    }


def test_selling_item_reserved_elsewhere_is_404(
    client: TestClient, buyer: dict[str, Any]
) -> None:
    for item_id in (RESERVED, SOLD):
        res = client.get(f"/api/sessions/{ONGOING_OTHER}/items/{item_id}")
        assert res.status_code == 404
        assert res.json()["code"] == "ITEM_RESERVED_ELSEWHERE"
    # 在預約所在的場次照常顯示
    item = get_data(client, f"/api/sessions/{ONGOING}/items/{RESERVED}")
    assert item["availability"] == "reserved"


@pytest.mark.parametrize(
    "path",
    [
        f"/api/sessions/{UPCOMING_SOON}/items/{AVAILABLE}",  # 物品沒有上架在此場次
        "/api/sessions/SESSION99999/items/ITEM1201291",
        "/api/sessions/SESSION49001/items/ITEM9999999",
    ],
)
def test_selling_item_not_listed_is_404(
    client: TestClient, buyer: dict[str, Any], path: str
) -> None:
    res = client.get(path)
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_buyer_sees_own_active_sale(client: TestClient, buyer: dict[str, Any]) -> None:
    item = get_data(
        client, f"/api/sessions/{ONGOING}/items/{RESERVED}", headers=bearer(buyer["token"])
    )
    sale = item["my_sale"]
    session_ref = {k: item["session"][k] for k in ("session_id", "start_time", "end_time")}
    assert sale == {
        "sale_id": "SALE90001",
        "item_id": RESERVED,
        "session": session_ref,
        "selling_name": f"刊登 {RESERVED}",
        "photo_url": None,
        "price": 100,
        "type": {"type_id": "TYPE17", "name": "水壺、水杯"},
        "authority": AUTHORITY_REF,
        "order_time": "2026-12-01T10:00:00+08:00",
        "payment_deadline": "2026-12-08T10:00:00+08:00",
        "pickup_time": None,
        "status": "pending_payment",
    }

    completed = get_data(
        client, f"/api/sessions/{ONGOING}/items/{SOLD}", headers=bearer(buyer["token"])
    )
    assert completed["my_sale"]["status"] == "completed"


def test_my_sale_is_null_without_active_sale_of_mine(
    client: TestClient, buyer: dict[str, Any]
) -> None:
    # 自己的交易已取消
    cancelled = get_data(
        client, f"/api/sessions/{ONGOING}/items/{CANCELLED}", headers=bearer(buyer["token"])
    )
    assert cancelled["my_sale"] is None

    # 其他會員看別人預約的商品
    other = register(client)
    item = get_data(
        client, f"/api/sessions/{ONGOING}/items/{RESERVED}", headers=bearer(other["token"])
    )
    assert item["availability"] == "reserved"
    assert item["my_sale"] is None


def test_invalid_token_is_treated_as_guest(client: TestClient, buyer: dict[str, Any]) -> None:
    item = get_data(
        client, f"/api/sessions/{ONGOING}/items/{RESERVED}", headers=bearer("not-a-token")
    )
    assert item["my_sale"] is None
