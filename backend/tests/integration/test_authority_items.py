"""Authority 物品管理（api.md 7.1）：列表、登錄、詳情、修改、登記領回、登記處置。

主要以 USER0049（總圖一樓服務台）測試；USER0009（總圖行政組）與它同在 BD014，用來確認
同建築物的 Authority 也無權限。登錄的物品在模組結束時刪除，不影響其他測試檔的筆數；
匯入資料中的物品只讀取或只測試被拒絕的操作，不改變其狀態。
"""

from collections.abc import Iterator
from datetime import datetime, time, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app import db
from backend.app.item_status import change_status
from backend.app.timezone import TAIPEI

from .test_auth import bearer, login_seed_user, register

OWNER_ID = "USER0049"
SAME_BUILDING_ID = "USER0009"
OWNER_REF = {
    "user_id": "USER0049",
    "user_name": "總圖一樓服務台",
    "building": {"building_id": "BD014", "name": "總圖書館"},
}
SELLING_ITEM = "ITEM1201291"  # USER0049、selling，上架在 SESSION49001
RECLAIMED_ITEM = "ITEM0102037"  # USER0049、reclaimed，類別 TYPE01 沒有 sell_rule

NEW_ITEM = {
    "name": "黑色折疊傘",
    "type_id": "TYPE18",
    "colors": ["黑色", "灰色"],
    "description": "握把有貼紙",
    "found_time": "2026-11-20T14:30:00+08:00",
    "found_building_id": "BD014",
    "found_floor": "3F",
    "location_description": "自習區靠窗座位",
}

RECLAIM = {
    "claimant_name": "王小明",
    "claimant_phone_number": "0912-345 678",
    "claimant_student_id": "B13705099",
    "claimant_id_last4": "123A",
    "reclaimed_time": "2026-11-24T15:00",
}


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def neighbor(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, SAME_BUILDING_ID))


@pytest.fixture(scope="module")
def created(test_db: psycopg.Connection[Any]) -> Iterator[list[str]]:
    """登錄過的 item_id；模組結束時連同領回紀錄、狀態歷程、顏色一起刪除。"""
    item_ids: list[str] = []
    yield item_ids
    test_db.execute("DELETE FROM item_reclaimed WHERE item_id = ANY(%s)", (item_ids,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (item_ids,))


def create_item(
    client: TestClient, headers: dict[str, str], created: list[str], **overrides: Any
) -> dict[str, Any]:
    res = client.post("/api/authority/items", headers=headers, json={**NEW_ITEM, **overrides})
    assert res.status_code == 201, res.json()
    data: dict[str, Any] = res.json()["data"]
    created.append(data["item_id"])
    return data


def detail(client: TestClient, headers: dict[str, str], item_id: str) -> dict[str, Any]:
    res = client.get(f"/api/authority/items/{item_id}", headers=headers)
    assert res.status_code == 200, res.json()
    data: dict[str, Any] = res.json()["data"]
    return data


def assert_history_matches_status(data: dict[str, Any]) -> None:
    assert data["status_history"][-1]["status"] == data["current_status"]


# ---------- 權限 ----------


def test_requires_authority_role(client: TestClient) -> None:
    assert client.get("/api/authority/items").status_code == 401
    member = bearer(register(client)["token"])
    res = client.get("/api/authority/items", headers=member)
    assert res.status_code == 403
    assert res.json()["code"] == "FORBIDDEN"


def test_same_building_authority_cannot_touch_item(
    client: TestClient, neighbor: dict[str, str]
) -> None:
    path = f"/api/authority/items/{SELLING_ITEM}"
    responses = [
        client.get(path, headers=neighbor),
        client.put(path, headers=neighbor, json=NEW_ITEM),
        client.post(f"{path}/reclaim", headers=neighbor, json=RECLAIM),
        client.post(f"{path}/dispose", headers=neighbor),
        client.post(f"{path}/send-to-disposal", headers=neighbor),
    ]
    for res in responses:
        assert res.status_code == 403, res.json()
        assert res.json()["code"] == "FORBIDDEN"


def test_unknown_item_is_404(client: TestClient, owner: dict[str, str]) -> None:
    res = client.get("/api/authority/items/ITEM9999999", headers=owner)
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


# ---------- 列表 ----------


def test_list_only_includes_own_items_with_public_filters(
    client: TestClient, owner: dict[str, str]
) -> None:
    res = client.get("/api/authority/items", headers=owner, params={"status": "selling"})
    assert res.status_code == 200
    body = res.json()
    assert body["meta"]["total"] == 7
    assert {i["authority"]["user_id"] for i in body["data"]} == {OWNER_ID}
    assert {i["current_status"] for i in body["data"]} == {"selling"}


def test_list_does_not_include_same_building_items(
    client: TestClient, neighbor: dict[str, str]
) -> None:
    res = client.get("/api/authority/items", headers=neighbor, params={"status": "selling"})
    assert res.json()["meta"]["total"] == 0


def test_list_rejects_invalid_filter(client: TestClient, owner: dict[str, str]) -> None:
    res = client.get("/api/authority/items", headers=owner, params={"status": "lost"})
    assert res.status_code == 422
    assert "status" in res.json()["errors"]


# ---------- 詳情 ----------


def test_detail_includes_history_listings_and_preserve_deadline(
    client: TestClient, owner: dict[str, str]
) -> None:
    data = detail(client, owner, SELLING_ITEM)
    assert data == {
        "item_id": SELLING_ITEM,
        "name": "行動電源",
        "type": {"type_id": "TYPE12", "name": "3C相關"},
        "colors": ["白色"],
        "found_time": "2026-01-29T00:00:00+08:00",
        "record_time": "2026-01-29T00:00:00+08:00",
        "found_building": {"building_id": "BD014", "name": "總圖書館"},
        "found_floor": "1F",
        "authority": OWNER_REF,
        "current_status": "selling",
        "claim_deadline": "2026-07-29T00:00:00+08:00",
        "description": "白色行動電源(20000mAh)",
        "location_description": "總圖1F 影音聆賞席",
        "status_history": [
            {"status": "claiming", "last_update_time": "2026-01-29T00:00:00+08:00"},
            {"status": "overdue_pending", "last_update_time": "2026-07-29T00:00:00+08:00"},
            {"status": "pending_sale", "last_update_time": "2026-11-05T11:04:00+08:00"},
            {"status": "selling", "last_update_time": "2026-11-06T00:00:00+08:00"},
        ],
        "reclaimed": None,
        "listings": [
            {
                "session_id": "SESSION49001",
                "start_time": "2026-11-06T00:00:00+08:00",
                "end_time": "2027-01-06T23:59:59+08:00",
                "selling_name": "20000mAh 白色行動電源",
                "price": 200,
            }
        ],
        "preserve_deadline": "2027-01-25T00:00:00+08:00",  # 招領期限 + TYPE12 保存 180 天
    }


def test_detail_includes_reclaimed_info(client: TestClient, owner: dict[str, str]) -> None:
    data = detail(client, owner, RECLAIMED_ITEM)
    assert data["reclaimed"] == {
        "claimant_user_id": None,
        "claimant_student_id": "B13502028",
        "claimant_name": "蕭昕",
        "claimant_phone_number": "0964480861",
        "claimant_id_last4": None,
        "reclaimed_time": "2026-10-29T12:24:00+08:00",
    }
    assert data["listings"] == []
    assert data["preserve_deadline"] is None  # TYPE01 沒有 sell_rule
    assert_history_matches_status(data)


# ---------- 登錄 ----------


def test_create_item(client: TestClient, owner: dict[str, str], created: list[str]) -> None:
    before = datetime.now(TAIPEI)
    data = create_item(client, owner, created, authority_id="USER0001", current_status="sold")

    record_time = datetime.fromisoformat(data["record_time"])
    assert before - timedelta(seconds=5) <= record_time <= datetime.now(TAIPEI)
    # 登記日（臺北）隔天起算 180 天，期滿隔日 00:00
    claim_deadline = datetime.combine(
        record_time.astimezone(TAIPEI).date() + timedelta(days=181), time(), TAIPEI
    )
    # 編號為 ITEM + 類別編號 + 類別內流水號
    assert data["item_id"].startswith("ITEM18")
    assert len(data["item_id"]) == 11
    assert data == {
        "item_id": data["item_id"],
        "name": "黑色折疊傘",
        "type": {"type_id": "TYPE18", "name": "雨傘"},
        "colors": ["黑色", "灰色"],
        "found_time": "2026-11-20T14:30:00+08:00",
        "record_time": data["record_time"],
        "found_building": {"building_id": "BD014", "name": "總圖書館"},
        "found_floor": "3F",
        "authority": OWNER_REF,  # 取自登入者，忽略 body 的 authority_id
        "current_status": "claiming",
        "claim_deadline": claim_deadline.isoformat(),
        "description": "握把有貼紙",
        "location_description": "自習區靠窗座位",
        "status_history": [{"status": "claiming", "last_update_time": data["record_time"]}],
        "reclaimed": None,
        "listings": [],
        "preserve_deadline": (claim_deadline + timedelta(days=180)).isoformat(),
    }
    assert detail(client, owner, data["item_id"]) == data


def test_create_assigns_increasing_ids_per_type(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    first = create_item(client, owner, created)["item_id"]
    second = create_item(client, owner, created)["item_id"]
    assert second == f"ITEM18{int(first[6:]) + 1:05d}"


def test_create_optional_fields_may_be_omitted(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    body = {k: NEW_ITEM[k] for k in ("name", "type_id", "found_time", "found_building_id")}
    res = client.post("/api/authority/items", headers=owner, json=body)
    assert res.status_code == 201, res.json()
    data = res.json()["data"]
    created.append(data["item_id"])
    assert data["colors"] == []
    assert data["description"] is None
    assert data["found_floor"] is None
    assert data["location_description"] is None


def test_create_treats_time_without_timezone_as_taipei(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    data = create_item(client, owner, created, found_time="2026-11-20T14:30")
    assert data["found_time"] == "2026-11-20T14:30:00+08:00"


def test_create_rejects_future_found_time(client: TestClient, owner: dict[str, str]) -> None:
    future = (datetime.now(TAIPEI) + timedelta(minutes=5)).isoformat()
    res = client.post("/api/authority/items", headers=owner, json={**NEW_ITEM, "found_time": future})
    assert res.status_code == 422
    assert res.json()["code"] == "VALIDATION_FAILED"
    assert list(res.json()["errors"]) == ["found_time"]


def test_create_rejects_unknown_references(client: TestClient, owner: dict[str, str]) -> None:
    res = client.post(
        "/api/authority/items",
        headers=owner,
        json={
            **NEW_ITEM,
            "type_id": "TYPE99",
            "found_building_id": "BD999",
            "colors": ["黑色", "螢光色"],
        },
    )
    assert res.status_code == 422
    errors = res.json()["errors"]
    assert set(errors) == {"type_id", "found_building_id", "colors"}
    assert "螢光色" in errors["colors"][0]


def test_create_validates_text_fields(client: TestClient, owner: dict[str, str]) -> None:
    res = client.post(
        "/api/authority/items",
        headers=owner,
        json={**NEW_ITEM, "name": "  ", "found_floor": "F" * 21},
    )
    assert res.status_code == 422
    assert set(res.json()["errors"]) == {"name", "found_floor"}


# ---------- 修改 ----------


def test_update_claiming_item(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item = create_item(client, owner, created)
    changes = {
        "name": "藍色長傘",
        "type_id": "TYPE18",
        "colors": ["藍色"],
        "description": None,
        "found_time": "2026-11-21T09:00:00+08:00",
        "found_building_id": "BD025",
        "found_floor": "B1",
        "location_description": "地下室樓梯口",
    }
    res = client.put(f"/api/authority/items/{item['item_id']}", headers=owner, json=changes)
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert data["name"] == "藍色長傘"
    assert data["colors"] == ["藍色"]
    assert data["description"] is None
    assert data["found_time"] == "2026-11-21T09:00:00+08:00"
    assert data["found_building"]["building_id"] == "BD025"
    assert data["found_floor"] == "B1"
    # 修改不改變狀態與登錄時間
    assert data["record_time"] == item["record_time"]
    assert data["status_history"] == item["status_history"]
    assert detail(client, owner, item["item_id"]) == data


def test_update_rejects_non_claiming_item(client: TestClient, owner: dict[str, str]) -> None:
    res = client.put(f"/api/authority/items/{SELLING_ITEM}", headers=owner, json=NEW_ITEM)
    assert res.status_code == 409
    assert res.json()["code"] == "INVALID_ITEM_STATUS"
    assert detail(client, owner, SELLING_ITEM)["name"] == "行動電源"


def test_update_validates_like_create(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item = create_item(client, owner, created)
    res = client.put(
        f"/api/authority/items/{item['item_id']}",
        headers=owner,
        json={**NEW_ITEM, "colors": ["不存在的顏色"]},
    )
    assert res.status_code == 422
    assert list(res.json()["errors"]) == ["colors"]
    assert detail(client, owner, item["item_id"])["colors"] == ["黑色", "灰色"]


# ---------- 登記領回 ----------


def test_reclaim_claiming_item(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item = create_item(client, owner, created)
    res = client.post(f"/api/authority/items/{item['item_id']}/reclaim", headers=owner, json=RECLAIM)
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert data["current_status"] == "reclaimed"
    assert data["reclaimed"] == {
        "claimant_user_id": None,
        "claimant_student_id": "B13705099",
        "claimant_name": "王小明",
        "claimant_phone_number": "0912345678",  # 去除 - 與空白
        "claimant_id_last4": "123A",
        "reclaimed_time": "2026-11-24T15:00:00+08:00",
    }
    assert [h["status"] for h in data["status_history"]] == ["claiming", "reclaimed"]
    assert_history_matches_status(data)


def test_reclaim_optional_fields_may_be_omitted(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item = create_item(client, owner, created)
    body = {k: RECLAIM[k] for k in ("claimant_name", "claimant_phone_number", "reclaimed_time")}
    res = client.post(f"/api/authority/items/{item['item_id']}/reclaim", headers=owner, json=body)
    assert res.status_code == 200, res.json()
    reclaimed = res.json()["data"]["reclaimed"]
    assert reclaimed["claimant_student_id"] is None
    assert reclaimed["claimant_id_last4"] is None


def test_short_student_id_is_returned_without_padding(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    """claimant_student_id 為 CHAR(9)，較短的值在 DB 中補空白；回傳時去除。"""
    item = create_item(client, owner, created)
    res = client.post(
        f"/api/authority/items/{item['item_id']}/reclaim",
        headers=owner,
        json={**RECLAIM, "claimant_student_id": "R1234"},
    )
    assert res.status_code == 200, res.json()
    assert res.json()["data"]["reclaimed"]["claimant_student_id"] == "R1234"


def test_reclaim_twice_is_rejected(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item = create_item(client, owner, created)
    path = f"/api/authority/items/{item['item_id']}/reclaim"
    assert client.post(path, headers=owner, json=RECLAIM).status_code == 200
    res = client.post(path, headers=owner, json={**RECLAIM, "claimant_name": "李大華"})
    assert res.status_code == 409
    assert res.json()["code"] == "INVALID_ITEM_STATUS"
    assert detail(client, owner, item["item_id"])["reclaimed"]["claimant_name"] == "王小明"


def test_existing_reclaim_record_blocks_second_record(
    client: TestClient,
    owner: dict[str, str],
    created: list[str],
    test_db: psycopg.Connection[Any],
) -> None:
    """狀態被改回 claiming 時，item_reclaimed 的 PK 仍保證每件物品最多一筆，且整筆不寫入。"""
    item = create_item(client, owner, created)
    path = f"/api/authority/items/{item['item_id']}/reclaim"
    assert client.post(path, headers=owner, json=RECLAIM).status_code == 200
    with db.transaction() as cur:
        change_status(cur, item["item_id"], "claiming")
    history_before = detail(client, owner, item["item_id"])["status_history"]

    res = client.post(path, headers=owner, json={**RECLAIM, "claimant_name": "李大華"})
    assert res.status_code == 409
    assert res.json()["code"] == "INVALID_ITEM_STATUS"
    after = detail(client, owner, item["item_id"])
    assert after["status_history"] == history_before
    assert after["current_status"] == "claiming"
    assert after["reclaimed"]["claimant_name"] == "王小明"


def test_reclaim_rejects_non_claiming_item(client: TestClient, owner: dict[str, str]) -> None:
    res = client.post(f"/api/authority/items/{SELLING_ITEM}/reclaim", headers=owner, json=RECLAIM)
    assert res.status_code == 409
    assert res.json()["code"] == "INVALID_ITEM_STATUS"
    assert detail(client, owner, SELLING_ITEM)["reclaimed"] is None


def test_reclaim_validates_fields(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item = create_item(client, owner, created)
    future = (datetime.now(TAIPEI) + timedelta(minutes=5)).isoformat()
    res = client.post(
        f"/api/authority/items/{item['item_id']}/reclaim",
        headers=owner,
        json={
            "claimant_name": "",
            "claimant_phone_number": "09ab",
            "claimant_student_id": "B137050999",
            "claimant_id_last4": "12",
            "reclaimed_time": future,
        },
    )
    assert res.status_code == 422
    assert set(res.json()["errors"]) == {
        "claimant_name",
        "claimant_phone_number",
        "claimant_student_id",
        "claimant_id_last4",
        "reclaimed_time",
    }
    assert detail(client, owner, item["item_id"])["current_status"] == "claiming"


# ---------- 逾期待處理：不販售 ----------


def overdue_item(
    client: TestClient, headers: dict[str, str], created: list[str], type_id: str
) -> str:
    item_id: str = create_item(client, headers, created, type_id=type_id)["item_id"]
    with db.transaction() as cur:
        change_status(cur, item_id, "overdue_pending")
    return item_id


def test_send_pending_type_item_to_disposal(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item_id = overdue_item(client, owner, created, "TYPE23")  # 其他：pending

    res = client.post(f"/api/authority/items/{item_id}/send-to-disposal", headers=owner)
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert data["current_status"] == "waiting_disposal"
    assert [h["status"] for h in data["status_history"]] == [
        "claiming",
        "overdue_pending",
        "waiting_disposal",
    ]


def test_send_to_disposal_rejects_sell_type(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    """sell 類別不能手動處置，由排程在保存期限到期時轉 waiting_disposal。"""
    item_id = overdue_item(client, owner, created, "TYPE18")

    res = client.post(f"/api/authority/items/{item_id}/send-to-disposal", headers=owner)
    assert res.status_code == 422
    assert res.json()["code"] == "ITEM_NOT_DISPOSABLE"
    assert detail(client, owner, item_id)["current_status"] == "overdue_pending"


def test_send_to_disposal_rejects_other_statuses(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    """只接受 overdue_pending：招領中、已上架或已有交易的物品不能處置。"""
    claiming = create_item(client, owner, created, type_id="TYPE23")["item_id"]
    listed = overdue_item(client, owner, created, "TYPE23")
    with db.transaction() as cur:
        change_status(cur, listed, "pending_sale")
    for item_id in (claiming, listed, SELLING_ITEM):
        res = client.post(f"/api/authority/items/{item_id}/send-to-disposal", headers=owner)
        assert res.status_code == 409
        assert res.json()["code"] == "INVALID_ITEM_STATUS"


# ---------- 登記處置 ----------


def test_dispose_waiting_item(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item = create_item(client, owner, created)
    with db.transaction() as cur:
        change_status(cur, item["item_id"], "waiting_disposal")

    res = client.post(f"/api/authority/items/{item['item_id']}/dispose", headers=owner)
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert data["current_status"] == "disposed"
    assert [h["status"] for h in data["status_history"]] == [
        "claiming",
        "waiting_disposal",
        "disposed",
    ]


def test_dispose_rejects_other_statuses(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item = create_item(client, owner, created)
    for item_id in (item["item_id"], SELLING_ITEM):
        res = client.post(f"/api/authority/items/{item_id}/dispose", headers=owner)
        assert res.status_code == 409
        assert res.json()["code"] == "INVALID_ITEM_STATUS"
    assert detail(client, owner, item["item_id"])["status_history"] == item["status_history"]
