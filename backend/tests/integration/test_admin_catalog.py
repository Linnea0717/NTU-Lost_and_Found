"""Admin 建築物與類別（api.md 8.2）：新增與修改建築物、新增與修改類別及其 sell_rule。

只修改測試中新建的建築物與類別，不改動匯入資料，以免影響其他測試。
"""

import itertools
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from .test_auth import ADMIN_ID, AUTHORITY_ID, bearer, login_seed_user, register
from .test_authority_sessions import assert_error

_serials = itertools.count(1)


@pytest.fixture(scope="module")
def admin(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, ADMIN_ID))


def new_building_id() -> str:
    """測試用的建築物編號：BD9xx 中匯入資料沒有用到的號碼（匯入資料最大為 BD906）。"""
    return f"BD{950 + next(_serials)}"


def create_building(client: TestClient, admin: dict[str, str], **overrides: Any) -> Any:
    body = {"building_id": new_building_id(), "name": "測試館", "department": "測試處"}
    body.update(overrides)
    res = client.post("/api/admin/buildings", json=body, headers=admin)
    assert res.status_code == 201, res.json()
    return res.json()["data"]


def list_data(client: TestClient, path: str) -> Any:
    res = client.get(path)
    assert res.status_code == 200
    return res.json()["data"]


# ---------- 建築物 ----------


def test_create_building(client: TestClient, admin: dict[str, str]) -> None:
    body = {"building_id": "BD990", "name": " 新建大樓 ", "department": "總務處"}
    res = client.post("/api/admin/buildings", json=body, headers=admin)

    assert res.status_code == 201, res.json()
    expected = {"building_id": "BD990", "name": "新建大樓", "department": "總務處"}
    assert res.json()["data"] == expected
    assert expected in list_data(client, "/api/buildings")


@pytest.mark.parametrize("building_id", ["BDA03", "BDB99"])
def test_create_building_accepts_grouped_ids(
    client: TestClient, admin: dict[str, str], building_id: str
) -> None:
    assert create_building(client, admin, building_id=building_id)["building_id"] == building_id


@pytest.mark.parametrize("building_id", ["BD01", "BD0001", "bd991", "BDC01", "BDA001", "XX123", ""])
def test_create_building_rejects_malformed_id(
    client: TestClient, admin: dict[str, str], building_id: str
) -> None:
    body = {"building_id": building_id, "name": "測試館", "department": "測試處"}
    res = client.post("/api/admin/buildings", json=body, headers=admin)
    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == ["building_id"]


def test_create_building_rejects_duplicate_id(client: TestClient, admin: dict[str, str]) -> None:
    body = {"building_id": "BD001", "name": "測試館", "department": "測試處"}
    res = client.post("/api/admin/buildings", json=body, headers=admin)
    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == ["building_id"]
    assert {"building_id": "BD001", "name": "綜合體育館（新體）"}.items() <= next(
        b for b in list_data(client, "/api/buildings") if b["building_id"] == "BD001"
    ).items()


def test_update_building(client: TestClient, admin: dict[str, str]) -> None:
    building = create_building(client, admin)
    path = f"/api/admin/buildings/{building['building_id']}"
    res = client.put(path, json={"name": "改名大樓", "department": " 教務處 "}, headers=admin)

    assert res.status_code == 200, res.json()
    expected = {"building_id": building["building_id"], "name": "改名大樓", "department": "教務處"}
    assert res.json()["data"] == expected
    assert expected in list_data(client, "/api/buildings")


def test_update_unknown_building_is_404(client: TestClient, admin: dict[str, str]) -> None:
    res = client.put(
        "/api/admin/buildings/BD999", json={"name": "不存在", "department": "測試處"}, headers=admin
    )
    assert_error(res, 404, "NOT_FOUND")


@pytest.mark.parametrize("field", ["name", "department"])
def test_building_rejects_blank_fields(
    client: TestClient, admin: dict[str, str], field: str
) -> None:
    body = {"building_id": new_building_id(), "name": "測試館", "department": "測試處", field: "  "}
    res = client.post("/api/admin/buildings", json=body, headers=admin)
    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == [field]


# ---------- 權限 ----------

ENDPOINTS = [
    ("POST", "/api/admin/buildings"),
    ("PUT", "/api/admin/buildings/BD001"),
    ("POST", "/api/admin/types"),
    ("PUT", "/api/admin/types/TYPE01"),
]


@pytest.mark.parametrize(("method", "path"), ENDPOINTS)
def test_requires_admin(
    client: TestClient, test_db: psycopg.Connection[Any], method: str, path: str
) -> None:
    authority = bearer(login_seed_user(client, test_db, AUTHORITY_ID))
    member = bearer(register(client)["token"])
    for headers in (member, authority):
        assert_error(client.request(method, path, json={}, headers=headers), 403, "FORBIDDEN")
    assert_error(client.request(method, path, json={}), 401, "UNAUTHORIZED")


@pytest.mark.parametrize("path", ["/api/admin/buildings/BD001", "/api/admin/types/TYPE01"])
def test_no_delete_endpoint(client: TestClient, admin: dict[str, str], path: str) -> None:
    assert_error(client.delete(path, headers=admin), 405, "METHOD_NOT_ALLOWED")


# ---------- 類別 ----------


def type_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": f"測試類別{next(_serials)}",
        "max_claim_days": 30,
        "overdue_action": "sell",
        "max_preserve_days": 60,
    }
    body.update(overrides)
    return body


def create_type(client: TestClient, admin: dict[str, str], **overrides: Any) -> Any:
    res = client.post("/api/admin/types", json=type_body(**overrides), headers=admin)
    assert res.status_code == 201, res.json()
    return res.json()["data"]


def public_type(client: TestClient, type_id: str) -> Any:
    return next(t for t in list_data(client, "/api/types") if t["type_id"] == type_id)


def test_create_type_generates_serial_id(client: TestClient, admin: dict[str, str]) -> None:
    body = type_body(name=" 樂器 ")
    res = client.post("/api/admin/types", json=body, headers=admin)

    assert res.status_code == 201, res.json()
    data = res.json()["data"]
    assert data == {
        "type_id": data["type_id"],
        "name": "樂器",
        "max_claim_days": 30,
        "overdue_action": "sell",
        "max_preserve_days": 60,
    }
    # 匯入資料為 TYPE01～TYPE23，新類別接在最大流水號之後
    assert data["type_id"].startswith("TYPE") and int(data["type_id"][4:]) > 23
    assert public_type(client, data["type_id"]) == data

    second = create_type(client, admin)
    assert int(second["type_id"][4:]) == int(data["type_id"][4:]) + 1


def test_create_type_without_preserve_days(client: TestClient, admin: dict[str, str]) -> None:
    data = create_type(client, admin, overdue_action="discard", max_preserve_days=None)
    assert data["max_preserve_days"] is None
    assert public_type(client, data["type_id"])["max_preserve_days"] is None


def test_create_type_allows_equal_preserve_and_claim_days(
    client: TestClient, admin: dict[str, str]
) -> None:
    data = create_type(client, admin, max_claim_days=45, max_preserve_days=45)
    assert data["max_preserve_days"] == 45


def test_create_type_keeps_preserve_days_for_non_sell_action(
    client: TestClient, admin: dict[str, str]
) -> None:
    # 同 TYPE23 其他：pending 類別也可以有 sell_rule
    data = create_type(client, admin, overdue_action="pending", max_preserve_days=90)
    assert public_type(client, data["type_id"])["max_preserve_days"] == 90


def assert_type_rejected(res: Any, fields: list[str]) -> None:
    assert_error(res, 422, "VALIDATION_FAILED")
    assert sorted(res.json()["errors"]) == sorted(fields)


@pytest.mark.parametrize("action", ["sell", "pending"])
def test_sellable_actions_require_preserve_days(
    client: TestClient, admin: dict[str, str], action: str
) -> None:
    body = type_body(overdue_action=action, max_preserve_days=None)
    res = client.post("/api/admin/types", json=body, headers=admin)
    assert_type_rejected(res, ["max_preserve_days"])
    assert all(t["name"] != body["name"] for t in list_data(client, "/api/types"))


def test_preserve_days_may_be_less_than_claim_days(
    client: TestClient, admin: dict[str, str]
) -> None:
    """max_preserve_days 是招領期限之後的天數，不需大於或等於 max_claim_days。"""
    data = create_type(client, admin, max_claim_days=30, max_preserve_days=7)
    assert (data["max_claim_days"], data["max_preserve_days"]) == (30, 7)


def test_create_type_rejects_duplicate_name(client: TestClient, admin: dict[str, str]) -> None:
    name = public_type(client, "TYPE01")["name"]
    res = client.post("/api/admin/types", json=type_body(name=name), headers=admin)
    assert_type_rejected(res, ["name"])


def test_type_errors_are_reported_together(client: TestClient, admin: dict[str, str]) -> None:
    name = public_type(client, "TYPE01")["name"]
    body = type_body(name=name, max_preserve_days=None)
    res = client.post("/api/admin/types", json=body, headers=admin)
    assert_type_rejected(res, ["name", "max_preserve_days"])


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("max_claim_days", 0),
        ("max_claim_days", "30"),
        ("max_claim_days", None),
        ("max_preserve_days", 0),
        ("max_preserve_days", 3651),
        ("overdue_action", "burn"),
        ("name", " "),
    ],
)
def test_type_rejects_invalid_fields(
    client: TestClient, admin: dict[str, str], field: str, value: Any
) -> None:
    res = client.post("/api/admin/types", json=type_body(**{field: value}), headers=admin)
    assert_type_rejected(res, [field])


def update_type(client: TestClient, admin: dict[str, str], type_id: str, body: Any) -> Any:
    return client.put(f"/api/admin/types/{type_id}", json=body, headers=admin)


def test_update_type_changes_rules(client: TestClient, admin: dict[str, str]) -> None:
    created = create_type(client, admin)
    body = type_body(name="改名類別", max_claim_days=20, max_preserve_days=90)
    res = update_type(client, admin, created["type_id"], body)

    assert res.status_code == 200, res.json()
    expected = {"type_id": created["type_id"], **body}
    assert res.json()["data"] == expected
    assert public_type(client, created["type_id"]) == expected


def test_update_type_null_preserve_days_deletes_sell_rule(
    client: TestClient, admin: dict[str, str]
) -> None:
    created = create_type(client, admin)
    body = type_body(name=created["name"], overdue_action="donate", max_preserve_days=None)
    res = update_type(client, admin, created["type_id"], body)

    assert res.status_code == 200, res.json()
    assert res.json()["data"]["max_preserve_days"] is None
    assert public_type(client, created["type_id"])["max_preserve_days"] is None


def test_update_type_adds_sell_rule(client: TestClient, admin: dict[str, str]) -> None:
    created = create_type(client, admin, overdue_action="discard", max_preserve_days=None)
    body = type_body(name=created["name"], overdue_action="sell", max_preserve_days=40)
    res = update_type(client, admin, created["type_id"], body)

    assert res.status_code == 200, res.json()
    assert public_type(client, created["type_id"])["max_preserve_days"] == 40


def test_update_type_keeps_own_name(client: TestClient, admin: dict[str, str]) -> None:
    created = create_type(client, admin)
    res = update_type(client, admin, created["type_id"], type_body(name=created["name"]))
    assert res.status_code == 200, res.json()


def test_update_type_rejects_other_types_name(client: TestClient, admin: dict[str, str]) -> None:
    created = create_type(client, admin)
    name = public_type(client, "TYPE01")["name"]
    res = update_type(client, admin, created["type_id"], type_body(name=name))
    assert_type_rejected(res, ["name"])


def test_rejected_update_leaves_type_unchanged(client: TestClient, admin: dict[str, str]) -> None:
    created = create_type(client, admin)
    body = type_body(name="不該寫入", max_claim_days=50, max_preserve_days=None)
    res = update_type(client, admin, created["type_id"], body)

    assert_type_rejected(res, ["max_preserve_days"])
    assert public_type(client, created["type_id"]) == created


def test_update_unknown_type_is_404(client: TestClient, admin: dict[str, str]) -> None:
    assert_error(update_type(client, admin, "TYPE00", type_body()), 404, "NOT_FOUND")
