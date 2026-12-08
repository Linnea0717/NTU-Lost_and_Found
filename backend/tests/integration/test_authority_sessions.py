"""Authority 場次與上架（api.md 7.3）、逾期處理清單（7.2），以及上架後的販售狀態推導（第 6 節）。

以 USER0049（總圖一樓服務台）測試，USER0009 與它同在 BD014。匯入資料中 USER0049 有進行中的
SESSION49001，用來測試開始後的操作；其餘場次與物品由測試建立，模組結束時刪除。
"""

import itertools
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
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
STARTED_SESSION = "SESSION49001"  # USER0049，進行中
SEED_SELLING_ITEM = "ITEM1201291"  # USER0049、selling，上架在 SESSION49001

SELLABLE_TYPE = "TYPE18"  # 雨傘：sell，保存 180 天
SHORT_PRESERVE_TYPE = "TYPE17"  # 水壺、水杯：sell，招領 180 天、保存 60 天
PENDING_TYPE = "TYPE23"  # 其他：pending，保存 180 天
DISCARD_TYPE = "TYPE08"  # 影印卡、悠遊卡：discard，沒有 sell_rule

DAY = timedelta(days=1)
# 現在登錄的 SHORT_PRESERVE_TYPE 物品，保存期限為登記日 + 181 + 60 天的 00:00；
# 此時間之後開始的場次一定晚於保存期限
AFTER_SHORT_PRESERVE = (180 + 1 + 60 + 1) * DAY

# 直接寫入 DB 的場次編號：低於匯入資料的 SESSION49001，不影響 API 依最大流水號產生的編號
DIRECT_SESSION_IDS = (f"SESSION{n}" for n in itertools.count(40001))


@dataclass
class Created:
    """測試建立的資料，模組結束時依 FK 順序刪除。"""

    sales: list[str] = field(default_factory=list)
    sessions: list[str] = field(default_factory=list)
    items: list[str] = field(default_factory=list)


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def neighbor(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, SAME_BUILDING_ID))


@pytest.fixture(scope="module")
def created(test_db: psycopg.Connection[Any]) -> Iterator[Created]:
    data = Created()
    yield data
    test_db.execute("DELETE FROM sales WHERE sale_id = ANY(%s)", (data.sales,))
    test_db.execute("DELETE FROM selling_session WHERE session_id = ANY(%s)", (data.sessions,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (data.items,))


def iso(value: datetime) -> str:
    return value.isoformat()


def create_session(
    client: TestClient,
    headers: dict[str, str],
    created: Created,
    starts_in: timedelta = DAY,
    duration: timedelta = timedelta(hours=6),
) -> dict[str, Any]:
    start = datetime.now(TAIPEI) + starts_in
    res = client.post(
        "/api/authority/sessions",
        headers=headers,
        json={"start_time": iso(start), "end_time": iso(start + duration)},
    )
    assert res.status_code == 201, res.json()
    data: dict[str, Any] = res.json()["data"]
    created.sessions.append(data["session_id"])
    return data


def insert_session(
    test_db: psycopg.Connection[Any],
    created: Created,
    start: str,
    end: str,
    authority_id: str = OWNER_ID,
) -> str:
    """直接寫入 DB 的場次（API 只能建立未開始的場次），start、end 為相對 now() 的 interval。"""
    session_id = next(DIRECT_SESSION_IDS)
    test_db.execute(
        """
        INSERT INTO selling_session (session_id, authority_id, start_time, end_time)
        VALUES (%s, %s, now() + %s::interval, now() + %s::interval)
        """,
        (session_id, authority_id, start, end),
    )
    created.sessions.append(session_id)
    return session_id


def create_item(
    client: TestClient,
    headers: dict[str, str],
    created: Created,
    type_id: str = SELLABLE_TYPE,
    status: str = "overdue_pending",
) -> str:
    """登錄一件物品（record_time 為現在），再把狀態改為 status。"""
    res = client.post(
        "/api/authority/items",
        headers=headers,
        json={
            "name": "測試物品",
            "type_id": type_id,
            "found_time": iso(datetime.now(TAIPEI) - DAY),
            "found_building_id": "BD014",
        },
    )
    assert res.status_code == 201, res.json()
    item_id: str = res.json()["data"]["item_id"]
    created.items.append(item_id)
    if status != "claiming":
        with db.transaction() as cur:
            change_status(cur, item_id, status)  # type: ignore[arg-type]
    return item_id


def list_item(
    client: TestClient,
    headers: dict[str, str],
    session_id: str,
    item_id: str,
    selling_name: str = "刊登名稱",
    price: Any = 50,
) -> Any:
    return client.post(
        f"/api/authority/sessions/{session_id}/items",
        headers=headers,
        json={"item_id": item_id, "selling_name": selling_name, "price": price},
    )


def history(test_db: psycopg.Connection[Any], item_id: str) -> list[str]:
    rows = test_db.execute(
        "SELECT status FROM item_status WHERE item_id = %s ORDER BY last_update_time",
        (item_id,),
    ).fetchall()
    return [r[0] for r in rows]


def current_status(test_db: psycopg.Connection[Any], item_id: str) -> str:
    row = test_db.execute(
        "SELECT current_status FROM item WHERE item_id = %s", (item_id,)
    ).fetchone()
    assert row is not None
    status: str = row[0]
    return status


def assert_error(res: Any, status: int, code: str) -> None:
    assert res.status_code == status, res.json()
    assert res.json()["code"] == code


def get_data(client: TestClient, path: str, headers: dict[str, str], **params: Any) -> Any:
    res = client.get(path, headers=headers, params=params)
    assert res.status_code == 200, res.json()
    return res.json()["data"]


# ---------- 權限 ----------


def test_requires_authority_role(client: TestClient) -> None:
    for path in ("/api/authority/sessions", "/api/authority/overdue?list=sellable"):
        assert client.get(path).status_code == 401
        member = bearer(register(client)["token"])
        assert_error(client.get(path, headers=member), 403, "FORBIDDEN")


def test_same_building_authority_cannot_touch_session(
    client: TestClient,
    owner: dict[str, str],
    neighbor: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    session_id = create_session(client, owner, created)["session_id"]
    item_id = create_item(client, owner, created)
    assert list_item(client, owner, session_id, item_id).status_code == 201

    path = f"/api/authority/sessions/{session_id}"
    times = {
        "start_time": iso(datetime.now(TAIPEI) + DAY),
        "end_time": iso(datetime.now(TAIPEI) + 2 * DAY),
    }
    listing = {"selling_name": "改名", "price": 10}
    responses = [
        client.get(path, headers=neighbor),
        client.put(path, headers=neighbor, json=times),
        client.delete(path, headers=neighbor),
        client.put(f"{path}/items/{item_id}", headers=neighbor, json=listing),
        client.delete(f"{path}/items/{item_id}", headers=neighbor),
        client.get("/api/authority/overdue", headers=neighbor,
                   params={"list": "sellable", "session_id": session_id}),
    ]  # fmt: skip
    for res in responses:
        assert_error(res, 403, "FORBIDDEN")
    assert current_status(test_db, item_id) == "pending_sale"


def test_cannot_list_another_authoritys_item(
    client: TestClient,
    owner: dict[str, str],
    neighbor: dict[str, str],
    created: Created,
) -> None:
    item_id = create_item(client, owner, created)
    neighbor_session = create_session(client, neighbor, created)["session_id"]
    assert_error(list_item(client, neighbor, neighbor_session, item_id), 403, "FORBIDDEN")


def test_unknown_session_or_item_is_404(
    client: TestClient, owner: dict[str, str], created: Created
) -> None:
    assert_error(
        client.get("/api/authority/sessions/SESSION00000", headers=owner), 404, "NOT_FOUND"
    )
    session_id = create_session(client, owner, created)["session_id"]
    assert_error(list_item(client, owner, session_id, "ITEM9999999"), 404, "NOT_FOUND")
    item_id = create_item(client, owner, created)
    res = client.delete(f"/api/authority/sessions/{session_id}/items/{item_id}", headers=owner)
    assert_error(res, 404, "NOT_FOUND")


# ---------- 場次 ----------


def test_create_session(client: TestClient, owner: dict[str, str], created: Created) -> None:
    res = client.post(
        "/api/authority/sessions",
        headers=owner,
        # 不含時區的時間視為臺北時間
        json={"start_time": "2027-01-10T12:00", "end_time": "2027-01-10T18:00"},
    )
    assert res.status_code == 201, res.json()
    data = res.json()["data"]
    created.sessions.append(data["session_id"])
    assert data["session_id"].startswith("SESSION")
    assert data == {
        "session_id": data["session_id"],
        "start_time": "2027-01-10T12:00:00+08:00",
        "end_time": "2027-01-10T18:00:00+08:00",
        "authority": OWNER_REF,
        "phase": "upcoming",
        "item_count": 0,
        "sold_count": 0,
        "items": [],
    }


def test_create_session_validates_times(client: TestClient, owner: dict[str, str]) -> None:
    now = datetime.now(TAIPEI)
    past = client.post(
        "/api/authority/sessions",
        headers=owner,
        json={"start_time": iso(now - timedelta(minutes=1)), "end_time": iso(now + DAY)},
    )
    assert_error(past, 422, "VALIDATION_FAILED")
    assert "start_time" in past.json()["errors"]

    for end in (now + DAY, now + timedelta(hours=1)):
        res = client.post(
            "/api/authority/sessions",
            headers=owner,
            json={"start_time": iso(now + DAY), "end_time": iso(end)},
        )
        assert_error(res, 422, "VALIDATION_FAILED")
        assert "end_time" in res.json()["errors"]


def test_list_own_sessions_by_phase(
    client: TestClient, owner: dict[str, str], neighbor: dict[str, str], created: Created
) -> None:
    mine = create_session(client, owner, created)["session_id"]
    create_session(client, neighbor, created)

    sessions = get_data(client, "/api/authority/sessions", owner, page_size=100)
    assert {s["authority"]["user_id"] for s in sessions} == {OWNER_ID}
    ids = [s["session_id"] for s in sessions]
    assert STARTED_SESSION in ids and mine in ids

    upcoming = get_data(client, "/api/authority/sessions", owner, phase="upcoming", page_size=100)
    assert STARTED_SESSION not in [s["session_id"] for s in upcoming]
    assert {s["phase"] for s in upcoming} == {"upcoming"}


def test_update_session_times(client: TestClient, owner: dict[str, str], created: Created) -> None:
    session_id = create_session(client, owner, created)["session_id"]
    res = client.put(
        f"/api/authority/sessions/{session_id}",
        headers=owner,
        json={"start_time": "2027-02-01T09:00", "end_time": "2027-02-01T17:00"},
    )
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert (data["start_time"], data["end_time"]) == (
        "2027-02-01T09:00:00+08:00",
        "2027-02-01T17:00:00+08:00",
    )

    bad = client.put(
        f"/api/authority/sessions/{session_id}",
        headers=owner,
        json={"start_time": "2027-02-01T09:00", "end_time": "2027-02-01T09:00"},
    )
    assert_error(bad, 422, "VALIDATION_FAILED")


def test_update_session_cannot_start_after_listed_items_preserve_deadline(
    client: TestClient, owner: dict[str, str], created: Created
) -> None:
    session_id = create_session(client, owner, created)["session_id"]
    item_id = create_item(client, owner, created, type_id=SHORT_PRESERVE_TYPE)
    assert list_item(client, owner, session_id, item_id).status_code == 201

    start = datetime.now(TAIPEI) + AFTER_SHORT_PRESERVE
    res = client.put(
        f"/api/authority/sessions/{session_id}",
        headers=owner,
        json={"start_time": iso(start), "end_time": iso(start + DAY)},
    )
    assert_error(res, 422, "PRESERVE_DEADLINE_PASSED")


def test_started_session_is_locked(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    path = f"/api/authority/sessions/{STARTED_SESSION}"
    item_id = create_item(client, owner, created)
    times = {
        "start_time": iso(datetime.now(TAIPEI) + DAY),
        "end_time": iso(datetime.now(TAIPEI) + 2 * DAY),
    }
    responses = [
        client.put(path, headers=owner, json=times),
        client.delete(path, headers=owner),
        list_item(client, owner, STARTED_SESSION, item_id),
        client.put(f"{path}/items/{SEED_SELLING_ITEM}", headers=owner,
                   json={"selling_name": "改名", "price": 1}),
        client.delete(f"{path}/items/{SEED_SELLING_ITEM}", headers=owner),
    ]  # fmt: skip
    for res in responses:
        assert_error(res, 409, "SESSION_LOCKED")
    assert get_data(client, path, owner)["item_count"] == 8
    assert current_status(test_db, item_id) == "overdue_pending"


# ---------- 上架、修改刊登、下架 ----------


def test_list_item_moves_overdue_item_to_pending_sale(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    session = create_session(client, owner, created)
    item_id = create_item(client, owner, created)

    res = list_item(
        client, owner, session["session_id"], item_id, selling_name=" 黑色折疊傘 ", price=0
    )
    assert res.status_code == 201, res.json()
    assert res.json()["data"] == {
        "item_id": item_id,
        "session_id": session["session_id"],
        "selling_name": "黑色折疊傘",
        "photo_url": None,
        "price": 0,
        "type": {"type_id": SELLABLE_TYPE, "name": "雨傘"},
        "description": None,
        "availability": "available",
    }
    assert history(test_db, item_id) == ["claiming", "overdue_pending", "pending_sale"]
    assert current_status(test_db, item_id) == "pending_sale"

    detail = get_data(client, f"/api/authority/items/{item_id}", owner)
    assert [(l["session_id"], l["price"]) for l in detail["listings"]] == [
        (session["session_id"], 0)
    ]  # noqa: E741
    assert (
        get_data(client, f"/api/authority/sessions/{session['session_id']}", owner)["item_count"]
        == 1
    )


def test_list_into_second_session_keeps_status_without_history(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    first = create_session(client, owner, created)["session_id"]
    second = create_session(client, owner, created, starts_in=2 * DAY)["session_id"]
    item_id = create_item(client, owner, created)
    assert list_item(client, owner, first, item_id).status_code == 201
    before = history(test_db, item_id)

    assert list_item(client, owner, second, item_id, price=80).status_code == 201
    assert history(test_db, item_id) == before
    assert current_status(test_db, item_id) == "pending_sale"


def test_list_item_rejections(client: TestClient, owner: dict[str, str], created: Created) -> None:
    session_id = create_session(client, owner, created)["session_id"]

    claiming = create_item(client, owner, created, status="claiming")
    assert_error(list_item(client, owner, session_id, claiming), 409, "INVALID_ITEM_STATUS")

    waiting = create_item(client, owner, created, status="waiting_disposal")
    assert_error(list_item(client, owner, session_id, waiting), 409, "INVALID_ITEM_STATUS")

    discard_type = create_item(client, owner, created, type_id=DISCARD_TYPE)
    assert_error(list_item(client, owner, session_id, discard_type), 422, "ITEM_NOT_SELLABLE")

    listed = create_item(client, owner, created)
    assert list_item(client, owner, session_id, listed).status_code == 201
    assert_error(list_item(client, owner, session_id, listed), 409, "ALREADY_LISTED")

    # 場次在保存期限之後開始
    late = create_session(client, owner, created, starts_in=AFTER_SHORT_PRESERVE)["session_id"]
    short = create_item(client, owner, created, type_id=SHORT_PRESERVE_TYPE)
    assert_error(list_item(client, owner, late, short), 422, "PRESERVE_DEADLINE_PASSED")


def test_list_pending_type_item(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    """overdue_action = pending 的物品由 Authority 決定販售時，依一般上架流程轉 pending_sale。"""
    session_id = create_session(client, owner, created)["session_id"]
    item_id = create_item(client, owner, created, type_id=PENDING_TYPE)

    assert list_item(client, owner, session_id, item_id).status_code == 201
    assert current_status(test_db, item_id) == "pending_sale"


def test_list_item_validates_fields(
    client: TestClient, owner: dict[str, str], created: Created
) -> None:
    session_id = create_session(client, owner, created)["session_id"]
    item_id = create_item(client, owner, created)
    for price in (-1, 1.5, 5.0, "5", "abc", None):
        res = list_item(client, owner, session_id, item_id, price=price)
        assert_error(res, 422, "VALIDATION_FAILED")
        assert "price" in res.json()["errors"]
    for name in ("", "   ", "長" * 101):
        res = list_item(client, owner, session_id, item_id, selling_name=name)
        assert_error(res, 422, "VALIDATION_FAILED")
        assert "selling_name" in res.json()["errors"]


def test_update_listing(client: TestClient, owner: dict[str, str], created: Created) -> None:
    session_id = create_session(client, owner, created)["session_id"]
    item_id = create_item(client, owner, created)
    assert list_item(client, owner, session_id, item_id).status_code == 201

    res = client.put(
        f"/api/authority/sessions/{session_id}/items/{item_id}",
        headers=owner,
        json={"selling_name": "新名稱", "price": 120},
    )
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert (data["selling_name"], data["price"]) == ("新名稱", 120)

    bad = client.put(
        f"/api/authority/sessions/{session_id}/items/{item_id}",
        headers=owner,
        json={"selling_name": "新名稱", "price": -5},
    )
    assert_error(bad, 422, "VALIDATION_FAILED")

    other = create_item(client, owner, created)
    res = client.put(
        f"/api/authority/sessions/{session_id}/items/{other}",
        headers=owner,
        json={"selling_name": "新名稱", "price": 120},
    )
    assert_error(res, 404, "NOT_FOUND")


def test_delist_rederives_status(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    first = create_session(client, owner, created)["session_id"]
    second = create_session(client, owner, created, starts_in=2 * DAY)["session_id"]
    item_id = create_item(client, owner, created)
    assert list_item(client, owner, first, item_id).status_code == 201
    assert list_item(client, owner, second, item_id).status_code == 201
    before = history(test_db, item_id)

    # 仍上架在 second：維持 pending_sale，不寫歷程
    res = client.delete(f"/api/authority/sessions/{first}/items/{item_id}", headers=owner)
    assert res.status_code == 200, res.json()
    assert res.json()["data"] is None
    assert history(test_db, item_id) == before

    # 沒有其他場次、未超過保存期限：回到 overdue_pending
    res = client.delete(f"/api/authority/sessions/{second}/items/{item_id}", headers=owner)
    assert res.status_code == 200
    assert history(test_db, item_id) == [*before, "overdue_pending"]


def test_delist_after_preserve_deadline_waits_for_disposal(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    session_id = create_session(client, owner, created)["session_id"]
    item_id = create_item(client, owner, created)
    assert list_item(client, owner, session_id, item_id).status_code == 201
    # 上架後保存期限才過（例如場次延後或資料修正）：record_time 往前移 400 天
    # （招領 180 天 + 保存 180 天之前）
    test_db.execute(
        "UPDATE item SET record_time = record_time - INTERVAL '400 days' WHERE item_id = %s",
        (item_id,),
    )
    client.delete(f"/api/authority/sessions/{session_id}/items/{item_id}", headers=owner)
    assert current_status(test_db, item_id) == "waiting_disposal"


def test_delist_keeps_selling_while_another_session_is_ongoing(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    ongoing = insert_session(test_db, created, "-1 hour", "5 hours")
    item_id = create_item(client, owner, created, status="selling")
    test_db.execute(
        "INSERT INTO selling_item (item_id, session_id, selling_name, price) VALUES (%s, %s, %s, 10)",
        (item_id, ongoing, "進行中"),
    )
    upcoming = create_session(client, owner, created)["session_id"]
    assert list_item(client, owner, upcoming, item_id).status_code == 201
    before = history(test_db, item_id)

    client.delete(f"/api/authority/sessions/{upcoming}/items/{item_id}", headers=owner)
    assert current_status(test_db, item_id) == "selling"
    assert history(test_db, item_id) == before


def test_delete_session_rederives_each_item(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    session_id = create_session(client, owner, created)["session_id"]
    other = create_session(client, owner, created, starts_in=2 * DAY)["session_id"]
    only_here = create_item(client, owner, created)
    also_other = create_item(client, owner, created)
    for item_id in (only_here, also_other):
        assert list_item(client, owner, session_id, item_id).status_code == 201
    assert list_item(client, owner, other, also_other).status_code == 201

    res = client.delete(f"/api/authority/sessions/{session_id}", headers=owner)
    assert res.status_code == 200, res.json()
    assert res.json()["data"] is None
    assert_error(
        client.get(f"/api/authority/sessions/{session_id}", headers=owner), 404, "NOT_FOUND"
    )
    assert current_status(test_db, only_here) == "overdue_pending"
    assert current_status(test_db, also_other) == "pending_sale"


def test_authority_detail_includes_items_reserved_elsewhere(
    client: TestClient, owner: dict[str, str], created: Created, test_db: psycopg.Connection[Any]
) -> None:
    ongoing = insert_session(test_db, created, "-1 hour", "5 hours")
    upcoming = create_session(client, owner, created)["session_id"]
    item_id = create_item(client, owner, created, status="pending_payment")
    for session_id in (ongoing, upcoming):
        test_db.execute(
            "INSERT INTO selling_item (item_id, session_id, selling_name, price) VALUES (%s, %s, %s, 10)",
            (item_id, session_id, "已在他場預約"),
        )
    buyer_id = register(client)["user"]["user_id"]
    sale_id = "SALE91001"
    test_db.execute(
        "INSERT INTO sales (sale_id, item_id, session_id, buyer_user_id, status)"
        " VALUES (%s, %s, %s, %s, 'pending_payment')",
        (sale_id, item_id, ongoing, buyer_id),
    )
    created.sales.append(sale_id)

    detail = get_data(client, f"/api/authority/sessions/{upcoming}", owner)
    assert [i["item_id"] for i in detail["items"]] == [item_id]
    assert detail["items"][0]["availability"] == "available"  # 此場次沒有交易
    # item_count 依 SessionSummary 的定義，不計入在其他場次已被預約的物品
    assert detail["item_count"] == 0

    public = get_data(client, f"/api/sessions/{upcoming}", {})
    assert public["items"] == [] and public["item_count"] == 0


# ---------- 逾期處理清單 ----------

# USER0049 的 overdue_pending、pending_sale、selling 物品，依 preserve_deadline 由近到遠（同時以 item_id）。
# 測試建立的物品保存期限在一年後，排在這些物品之後
SEED_SELLABLE = [
    "ITEM1900607", "ITEM1900443", "ITEM1900439", "ITEM1900440", "ITEM1900438",
    "ITEM1201293", "ITEM1201294", "ITEM1900436", "ITEM1201291", "ITEM1201292",
]  # fmt: skip


def test_sellable_list(client: TestClient, owner: dict[str, str], created: Created) -> None:
    sellable = create_item(client, owner, created)
    pending_type = create_item(client, owner, created, type_id=PENDING_TYPE)
    no_deadline = create_item(client, owner, created, type_id=DISCARD_TYPE)
    create_item(client, owner, created, status="claiming")

    res = client.get(
        "/api/authority/overdue", headers=owner, params={"list": "sellable", "page_size": 100}
    )
    assert res.status_code == 200, res.json()
    items = res.json()["data"]
    ids = [i["item_id"] for i in items]
    # 沒有保存期限的排最後
    assert ids[: len(SEED_SELLABLE)] == SEED_SELLABLE
    assert ids[-1] == no_deadline
    assert sellable in ids
    assert {i["current_status"] for i in items} <= {"overdue_pending", "pending_sale", "selling"}

    by_id = {i["item_id"]: i for i in items}
    seed = by_id[SEED_SELLING_ITEM]
    assert seed["overdue_action"] == "sell"
    # 招領期限 2026-07-29 + TYPE12 保存 180 天
    assert seed["preserve_deadline"] == "2027-01-25T00:00:00+08:00"
    assert seed["active_sessions"] == [
        {
            "session_id": STARTED_SESSION,
            "start_time": "2026-11-06T00:00:00+08:00",
            "end_time": "2027-01-06T23:59:59+08:00",
        }
    ]
    assert by_id[pending_type]["overdue_action"] == "pending"
    assert by_id[no_deadline]["overdue_action"] == "discard"  # 不可販售的類別也列出
    assert by_id[no_deadline]["preserve_deadline"] is None
    assert by_id[no_deadline]["active_sessions"] == []
    assert seed["claim_deadline"] is not None and seed["authority"] == OWNER_REF


def test_sellable_list_for_session(
    client: TestClient, owner: dict[str, str], created: Created
) -> None:
    session = create_session(client, owner, created)
    session_id = session["session_id"]
    candidate = create_item(client, owner, created)
    listed = create_item(client, owner, created)
    assert list_item(client, owner, session_id, listed).status_code == 201
    pending_type = create_item(client, owner, created, type_id=PENDING_TYPE)
    discard_type = create_item(client, owner, created, type_id=DISCARD_TYPE)

    late = create_session(client, owner, created, starts_in=AFTER_SHORT_PRESERVE)["session_id"]
    short = create_item(client, owner, created, type_id=SHORT_PRESERVE_TYPE)

    def items_for(sid: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = get_data(
            client, "/api/authority/overdue", owner, list="sellable", session_id=sid, page_size=100
        )
        return items

    items = items_for(session_id)
    ids = [i["item_id"] for i in items]
    # 只列 sell、pending 類別，且保存期限晚於場次開始
    for item in items:
        assert item["overdue_action"] in {"sell", "pending"}
        assert item["preserve_deadline"] > session["start_time"]
    assert candidate in ids and short in ids and pending_type in ids
    assert listed not in ids  # 已在此場次
    assert discard_type not in ids
    assert "ITEM1900607" not in ids  # 匯入資料：保存期限 2026-11-09 已過
    # 場次在保存期限之後才開始
    late_ids = [i["item_id"] for i in items_for(late)]
    assert short not in late_ids
    assert candidate in late_ids


def test_overdue_pending_list(client: TestClient, owner: dict[str, str], created: Created) -> None:
    """逾期待處理頁：只列自己保管、狀態為 overdue_pending 的物品（含不可販售的類別）。"""
    session_id = create_session(client, owner, created)["session_id"]
    waiting = create_item(client, owner, created, type_id=PENDING_TYPE)
    listed = create_item(client, owner, created)
    assert list_item(client, owner, session_id, listed).status_code == 201

    items = get_data(
        client, "/api/authority/overdue", owner, list="overdue_pending", page_size=100
    )
    ids = [i["item_id"] for i in items]
    assert {i["current_status"] for i in items} == {"overdue_pending"}
    assert {i["authority"]["user_id"] for i in items} == {OWNER_ID}
    # 匯入資料的 3 件依保存期限排在前面
    assert ids[:3] == ["ITEM1900440", "ITEM1201294", "ITEM1900436"]
    assert waiting in ids
    assert listed not in ids  # 已上架，狀態為 pending_sale
    assert {i["item_id"]: i for i in items}[waiting]["overdue_action"] == "pending"


def test_sellable_list_for_unknown_or_foreign_session(
    client: TestClient, owner: dict[str, str], neighbor: dict[str, str], created: Created
) -> None:
    params = {"list": "sellable", "session_id": "SESSION00000"}
    assert_error(
        client.get("/api/authority/overdue", headers=owner, params=params), 404, "NOT_FOUND"
    )
    params["session_id"] = create_session(client, neighbor, created)["session_id"]
    assert_error(
        client.get("/api/authority/overdue", headers=owner, params=params), 403, "FORBIDDEN"
    )


def test_disposal_list(client: TestClient, owner: dict[str, str]) -> None:
    items = get_data(client, "/api/authority/overdue", owner, list="disposal")
    # 匯入資料在前；本模組其他測試轉為 waiting_disposal 的物品時間較晚，排在後面
    assert [(i["item_id"], i["waiting_since"]) for i in items[:4]] == [
        ("ITEM1900447", "2026-10-08T00:00:00+08:00"),
        ("ITEM1900445", "2026-11-08T00:00:00+08:00"),
        ("ITEM0800362", "2026-11-10T00:00:00+08:00"),
        ("ITEM0800358", "2026-11-15T00:00:00+08:00"),
    ]
    assert {i["current_status"] for i in items} == {"waiting_disposal"}
    assert [i["overdue_action"] for i in items[:4]] == ["sell", "sell", "discard", "discard"]
    assert "preserve_deadline" not in items[0]


def test_overdue_list_requires_valid_list(client: TestClient, owner: dict[str, str]) -> None:
    for params in ({}, {"list": "all"}):
        res = client.get("/api/authority/overdue", headers=owner, params=params)
        assert_error(res, 422, "VALIDATION_FAILED")
        assert "list" in res.json()["errors"]
