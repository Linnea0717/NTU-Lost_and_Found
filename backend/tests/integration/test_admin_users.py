"""Admin 帳號管理（api.md 8.1）：列出與搜尋、建立與修改 Authority、停用與恢復、重設密碼。

停用、重設密碼只對測試中新建的帳號操作，不改動匯入資料的帳號，以免影響其他測試。
"""

import itertools
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from .test_auth import (
    ADMIN_ID,
    AUTHORITY_ID,
    bearer,
    login_seed_user,
    new_account,
    register,
)
from .test_authority_sessions import assert_error

AUTHORITY_NAME = "綜合體育館（新體）管理室"  # USER0001
AUTHORITY_EMAIL = "ntupe@ntu.edu.tw"
AUTHORITY_PHONE = "0233665959"
OTHER_AUTHORITY_ID = "USER0002"  # 新生教學館管理室，BD003

_names = itertools.count(1)


@pytest.fixture(scope="module")
def admin(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, ADMIN_ID))


@pytest.fixture(scope="module")
def authority(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, AUTHORITY_ID))


def authority_body(**overrides: Any) -> dict[str, Any]:
    account = new_account()
    body = {
        "user_name": f"測試處室{next(_names)}",
        "email": account["email"],
        "phone_number": account["phone_number"],
        "passwd": account["passwd"],
        "building_id": "BD001",
    }
    body.update(overrides)
    return body


def create_authority(client: TestClient, admin: dict[str, str], **overrides: Any) -> Any:
    res = client.post("/api/admin/authorities", json=authority_body(**overrides), headers=admin)
    assert res.status_code == 201, res.json()
    return res.json()["data"]


def login(client: TestClient, email: str, passwd: str) -> Any:
    return client.post("/api/auth/login", json={"email": email, "passwd": passwd})


# ---------- 權限 ----------

ENDPOINTS = [
    ("GET", "/api/admin/users", None),
    ("GET", f"/api/admin/users/{AUTHORITY_ID}", None),
    ("POST", "/api/admin/authorities", {}),
    ("PUT", f"/api/admin/authorities/{AUTHORITY_ID}", {}),
    ("PUT", f"/api/admin/users/{AUTHORITY_ID}/status", {"status": "deleted"}),
    ("PUT", f"/api/admin/users/{AUTHORITY_ID}/password", {"new_passwd": "password123"}),
]


@pytest.mark.parametrize(("method", "path", "body"), ENDPOINTS)
def test_requires_admin(
    client: TestClient, authority: dict[str, str], method: str, path: str, body: Any
) -> None:
    member = bearer(register(client)["token"])
    for headers in (member, authority):
        assert_error(client.request(method, path, json=body, headers=headers), 403, "FORBIDDEN")
    assert_error(client.request(method, path, json=body), 401, "UNAUTHORIZED")


# ---------- 列表與詳情 ----------


def test_get_user_returns_admin_user(client: TestClient, admin: dict[str, str]) -> None:
    res = client.get(f"/api/admin/users/{AUTHORITY_ID}", headers=admin)

    assert res.status_code == 200
    assert res.json()["data"] == {
        "user_id": AUTHORITY_ID,
        "user_name": AUTHORITY_NAME,
        "email": AUTHORITY_EMAIL,
        "phone_number": AUTHORITY_PHONE,
        "role": "authority",
        "building": {"building_id": "BD001", "name": "綜合體育館（新體）"},
        "status": "active",
    }


def test_get_unknown_user_is_404(client: TestClient, admin: dict[str, str]) -> None:
    assert_error(client.get("/api/admin/users/USER0000", headers=admin), 404, "NOT_FOUND")


def list_users(client: TestClient, admin: dict[str, str], **params: Any) -> Any:
    res = client.get("/api/admin/users", params=params, headers=admin)
    assert res.status_code == 200, res.json()
    return res.json()


def test_list_filters_by_role(client: TestClient, admin: dict[str, str]) -> None:
    body = list_users(client, admin, role="admin")
    assert [u["user_id"] for u in body["data"]] == [ADMIN_ID]
    assert body["meta"]["total"] == 1

    authorities = list_users(client, admin, role="authority", page_size=100)
    assert authorities["meta"]["total"] >= 59
    assert all(u["role"] == "authority" for u in authorities["data"])
    assert all(u["building"] is not None for u in authorities["data"])


def test_list_is_paginated_in_user_id_order(client: TestClient, admin: dict[str, str]) -> None:
    body = list_users(client, admin, page_size=5)
    ids = [u["user_id"] for u in body["data"]]
    assert ids == sorted(ids)
    assert len(ids) == 5
    assert body["meta"]["total"] >= 360
    assert body["meta"]["total_capped"] is False


@pytest.mark.parametrize("q", ["新體", "NTUPE@", "0233665959", "02-3366 5959"])
def test_list_searches_name_email_and_phone(
    client: TestClient, admin: dict[str, str], q: str
) -> None:
    ids = [u["user_id"] for u in list_users(client, admin, q=q)["data"]]
    assert AUTHORITY_ID in ids


def test_list_search_treats_wildcards_literally(client: TestClient, admin: dict[str, str]) -> None:
    assert list_users(client, admin, q="%")["data"] == []


def test_list_filters_by_status(client: TestClient, admin: dict[str, str]) -> None:
    member = register(client)["user"]
    client.put(
        f"/api/admin/users/{member['user_id']}/status", json={"status": "deleted"}, headers=admin
    )

    deleted = list_users(client, admin, status="deleted", page_size=100)["data"]
    assert member["user_id"] in [u["user_id"] for u in deleted]
    assert all(u["status"] == "deleted" for u in deleted)

    active = list_users(client, admin, status="active", q=member["email"])["data"]
    assert active == []


def test_list_rejects_unknown_role(client: TestClient, admin: dict[str, str]) -> None:
    res = client.get("/api/admin/users", params={"role": "boss"}, headers=admin)
    assert_error(res, 422, "VALIDATION_FAILED")
    assert "role" in res.json()["errors"]


# ---------- 建立 Authority ----------


def test_create_authority(
    client: TestClient, admin: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    body = authority_body(email="  New.Office@NTU.edu.tw ", phone_number="02-3366-1234")
    res = client.post("/api/admin/authorities", json=body, headers=admin)

    assert res.status_code == 201, res.json()
    data = res.json()["data"]
    assert data == {
        "user_id": data["user_id"],
        "user_name": body["user_name"],
        "email": "new.office@ntu.edu.tw",
        "phone_number": "0233661234",
        "role": "authority",
        "building": {"building_id": "BD001", "name": "綜合體育館（新體）"},
        "status": "active",
    }
    row = test_db.execute(
        "SELECT building_id FROM authorities WHERE user_id = %s", (data["user_id"],)
    ).fetchone()
    assert row == ("BD001",)

    logged_in = login(client, "new.office@ntu.edu.tw", body["passwd"])
    assert logged_in.status_code == 200
    assert logged_in.json()["data"]["user"]["role"] == "authority"


def test_create_authority_rejects_duplicate_authority_name(
    client: TestClient, admin: dict[str, str]
) -> None:
    res = client.post(
        "/api/admin/authorities", json=authority_body(user_name=AUTHORITY_NAME), headers=admin
    )
    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == ["user_name"]


def test_authority_name_may_match_a_member(client: TestClient, admin: dict[str, str]) -> None:
    member_name = register(client)["user"]["user_name"]
    create_authority(client, admin, user_name=member_name)


def test_create_authority_validates_fields(client: TestClient, admin: dict[str, str]) -> None:
    res = client.post(
        "/api/admin/authorities",
        json=authority_body(
            email=AUTHORITY_EMAIL.upper(), phone_number=AUTHORITY_PHONE, passwd="short"
        ),
        headers=admin,
    )
    assert_error(res, 422, "VALIDATION_FAILED")
    assert set(res.json()["errors"]) == {"passwd"}

    res = client.post(
        "/api/admin/authorities",
        json=authority_body(email=AUTHORITY_EMAIL.upper(), phone_number=AUTHORITY_PHONE),
        headers=admin,
    )
    assert_error(res, 422, "VALIDATION_FAILED")
    assert set(res.json()["errors"]) == {"email", "phone_number"}


def test_create_authority_rejects_unknown_building(
    client: TestClient, admin: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    body = authority_body(building_id="BD999")
    res = client.post("/api/admin/authorities", json=body, headers=admin)

    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == ["building_id"]
    row = test_db.execute("SELECT 1 FROM users WHERE email = %s", (body["email"],)).fetchone()
    assert row is None


# ---------- 修改 Authority ----------


def profile(data: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    body = {
        "user_name": data["user_name"],
        "email": data["email"],
        "phone_number": data["phone_number"],
        "building_id": data["building"]["building_id"],
    }
    body.update(overrides)
    return body


def test_update_authority(client: TestClient, admin: dict[str, str]) -> None:
    created = create_authority(client, admin)
    contact = new_account()
    body = profile(
        created,
        user_name=f"改名處室{next(_names)}",
        email=contact["email"],
        phone_number=contact["phone_number"],
        building_id="BD003",
    )
    res = client.put(f"/api/admin/authorities/{created['user_id']}", json=body, headers=admin)

    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert data["user_name"] == body["user_name"]
    assert data["email"] == body["email"]
    assert data["phone_number"] == body["phone_number"]
    assert data["building"] == {"building_id": "BD003", "name": "新生教學館"}
    assert client.get(f"/api/admin/users/{created['user_id']}", headers=admin).json()[
        "data"
    ] == data


def test_update_authority_keeps_own_name(client: TestClient, admin: dict[str, str]) -> None:
    created = create_authority(client, admin)
    res = client.put(
        f"/api/admin/authorities/{created['user_id']}", json=profile(created), headers=admin
    )
    assert res.status_code == 200, res.json()


def test_update_authority_rejects_taken_name_and_contact(
    client: TestClient, admin: dict[str, str]
) -> None:
    created = create_authority(client, admin)
    res = client.put(
        f"/api/admin/authorities/{created['user_id']}",
        json=profile(
            created,
            user_name=AUTHORITY_NAME,
            email=AUTHORITY_EMAIL,
            phone_number=AUTHORITY_PHONE,
        ),
        headers=admin,
    )
    assert_error(res, 422, "VALIDATION_FAILED")
    assert set(res.json()["errors"]) == {"user_name", "email", "phone_number"}


def test_update_authority_rejects_unknown_building(
    client: TestClient, admin: dict[str, str]
) -> None:
    created = create_authority(client, admin)
    res = client.put(
        f"/api/admin/authorities/{created['user_id']}",
        json=profile(created, building_id="BD999"),
        headers=admin,
    )
    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == ["building_id"]


def test_update_non_authority_is_404(client: TestClient, admin: dict[str, str]) -> None:
    member = register(client)["user"]
    body = {**profile({**member, "building": {"building_id": "BD001"}})}
    for user_id in (member["user_id"], ADMIN_ID, "USER0000"):
        res = client.put(f"/api/admin/authorities/{user_id}", json=body, headers=admin)
        assert_error(res, 404, "NOT_FOUND")


# ---------- 停用與恢復 ----------


def set_status(client: TestClient, admin: dict[str, str], user_id: str, status: str) -> Any:
    return client.put(
        f"/api/admin/users/{user_id}/status", json={"status": status}, headers=admin
    )


def test_disable_and_restore_member(client: TestClient, admin: dict[str, str]) -> None:
    account = new_account()
    res = client.post("/api/auth/register", json=account)
    member = res.json()["data"]
    token = bearer(member["token"])
    user_id = member["user"]["user_id"]

    res = set_status(client, admin, user_id, "deleted")
    assert res.status_code == 200, res.json()
    assert res.json()["data"]["status"] == "deleted"
    assert_error(client.get("/api/me", headers=token), 401, "UNAUTHORIZED")
    assert_error(login(client, account["email"], account["passwd"]), 403, "ACCOUNT_DISABLED")

    res = set_status(client, admin, user_id, "active")
    assert res.status_code == 200
    assert res.json()["data"]["status"] == "active"
    assert login(client, account["email"], account["passwd"]).status_code == 200
    assert client.get("/api/me", headers=token).status_code == 200


def test_disable_authority_blocks_login(client: TestClient, admin: dict[str, str]) -> None:
    body = authority_body()
    created = create_authority(client, admin, **body)

    token = bearer(login(client, body["email"], body["passwd"]).json()["data"]["token"])

    assert set_status(client, admin, created["user_id"], "deleted").status_code == 200
    assert_error(login(client, body["email"], body["passwd"]), 403, "ACCOUNT_DISABLED")
    assert_error(client.get("/api/authority/items", headers=token), 401, "UNAUTHORIZED")


def test_cannot_disable_admin(client: TestClient, admin: dict[str, str]) -> None:
    assert_error(set_status(client, admin, ADMIN_ID, "deleted"), 403, "FORBIDDEN")
    assert client.get("/api/me", headers=admin).status_code == 200


def test_status_validates_value_and_user(client: TestClient, admin: dict[str, str]) -> None:
    res = set_status(client, admin, AUTHORITY_ID, "banned")
    assert_error(res, 422, "VALIDATION_FAILED")
    assert "status" in res.json()["errors"]
    assert_error(set_status(client, admin, "USER0000", "deleted"), 404, "NOT_FOUND")


# ---------- 重設密碼 ----------


def test_reset_password(client: TestClient, admin: dict[str, str]) -> None:
    account = new_account()
    user_id = register(client, **account)["user"]["user_id"]

    res = client.put(
        f"/api/admin/users/{user_id}/password", json={"new_passwd": "reset-pass-1"}, headers=admin
    )
    assert res.status_code == 200, res.json()
    assert res.json()["data"] is None
    assert_error(login(client, account["email"], account["passwd"]), 401, "INVALID_CREDENTIALS")
    assert login(client, account["email"], "reset-pass-1").status_code == 200


def test_reset_password_validates(client: TestClient, admin: dict[str, str]) -> None:
    member = register(client)["user"]
    res = client.put(
        f"/api/admin/users/{member['user_id']}/password",
        json={"new_passwd": "short"},
        headers=admin,
    )
    assert_error(res, 422, "VALIDATION_FAILED")
    assert "new_passwd" in res.json()["errors"]

    res = client.put(
        "/api/admin/users/USER0000/password", json={"new_passwd": "password123"}, headers=admin
    )
    assert_error(res, 404, "NOT_FOUND")
