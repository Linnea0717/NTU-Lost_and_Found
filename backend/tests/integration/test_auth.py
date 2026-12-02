"""帳號 API（api.md 第 2 節）：註冊、登入、/api/me。

所有測試共用同一個測試資料庫，註冊時以 new_account() 產生不重複的 email 與電話。
"""

import itertools
from typing import Any

import bcrypt
import psycopg
import pytest
from fastapi.testclient import TestClient

AUTHORITY_ID = "USER0001"  # 綜合體育館（新體）管理室，建築物 BD001（03_authorities.csv）
ADMIN_ID = "USER7777"
SEED_PASSWD = "seed-password"

_serial = itertools.count(1)


def new_account(**overrides: Any) -> dict[str, Any]:
    n = next(_serial)
    body = {
        "user_name": f"測試會員{n}",
        "passwd": "password123",
        "phone_number": f"09{n:08d}",
        "email": f"tester{n}@ntu.edu.tw",
    }
    body.update(overrides)
    return body


def test_register_creates_member_and_logs_in(client: TestClient) -> None:
    body = new_account()
    res = client.post("/api/auth/register", json=body)

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["token"]
    assert data["expires_at"].endswith("+08:00")
    user = data["user"]
    assert user["user_id"].startswith("USER")
    assert user == {
        "user_id": user["user_id"],
        "user_name": body["user_name"],
        "email": body["email"],
        "phone_number": body["phone_number"],
        "role": "member",
        "building": None,
    }


def register(client: TestClient, **overrides: Any) -> dict[str, Any]:
    """註冊新會員，回傳 { token, expires_at, user }。"""
    res = client.post("/api/auth/register", json=new_account(**overrides))
    assert res.status_code == 201, res.json()
    data: dict[str, Any] = res.json()["data"]
    return data


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_returns_token_that_restores_session(client: TestClient) -> None:
    account = new_account()
    client.post("/api/auth/register", json=account)

    res = client.post(
        "/api/auth/login", json={"email": account["email"], "passwd": account["passwd"]}
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["user"]["email"] == account["email"]

    me = client.get("/api/me", headers=bearer(data["token"]))
    assert me.status_code == 200
    assert me.json()["data"] == data["user"]


def test_me_requires_login(client: TestClient) -> None:
    assert client.get("/api/me").status_code == 401
    res = client.get("/api/me", headers=bearer("not-a-jwt"))
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"


def test_login_with_unknown_email_or_wrong_password_gives_same_error(
    client: TestClient,
) -> None:
    account = new_account()
    client.post("/api/auth/register", json=account)

    wrong_passwd = client.post(
        "/api/auth/login", json={"email": account["email"], "passwd": "wrong-password"}
    )
    unknown_email = client.post(
        "/api/auth/login", json={"email": "nobody@ntu.edu.tw", "passwd": account["passwd"]}
    )
    for res in (wrong_passwd, unknown_email):
        assert res.status_code == 401
        assert res.json()["code"] == "INVALID_CREDENTIALS"
    assert wrong_passwd.json()["message"] == unknown_email.json()["message"]


def test_deleted_member_cannot_use_old_token_or_log_in(client: TestClient) -> None:
    account = new_account()
    token = client.post("/api/auth/register", json=account).json()["data"]["token"]

    res = client.delete("/api/me", headers=bearer(token))
    assert res.status_code == 200
    assert res.json() == {"success": True, "data": None}

    assert client.get("/api/me", headers=bearer(token)).status_code == 401

    correct = client.post(
        "/api/auth/login", json={"email": account["email"], "passwd": account["passwd"]}
    )
    assert correct.status_code == 403
    assert correct.json()["code"] == "ACCOUNT_DISABLED"

    wrong = client.post(
        "/api/auth/login", json={"email": account["email"], "passwd": "wrong-password"}
    )
    assert wrong.status_code == 401
    assert wrong.json()["code"] == "INVALID_CREDENTIALS"


def login_seed_user(client: TestClient, test_db: psycopg.Connection[Any], user_id: str) -> str:
    """把匯入資料中的帳號密碼設為 SEED_PASSWD 後登入，回傳 token。"""
    hashed = bcrypt.hashpw(SEED_PASSWD.encode(), bcrypt.gensalt(rounds=4)).decode()
    row = test_db.execute(
        "UPDATE users SET passwd = %s WHERE user_id = %s RETURNING email", (hashed, user_id)
    ).fetchone()
    assert row is not None
    res = client.post("/api/auth/login", json={"email": row[0], "passwd": SEED_PASSWD})
    assert res.status_code == 200, res.json()
    token: str = res.json()["data"]["token"]
    return token


@pytest.fixture(scope="module")
def authority_token(client: TestClient, test_db: psycopg.Connection[Any]) -> str:
    return login_seed_user(client, test_db, AUTHORITY_ID)


@pytest.fixture(scope="module")
def admin_token(client: TestClient, test_db: psycopg.Connection[Any]) -> str:
    return login_seed_user(client, test_db, ADMIN_ID)


def test_only_members_can_delete_their_account(
    client: TestClient, authority_token: str, admin_token: str
) -> None:
    for token in (authority_token, admin_token):
        res = client.delete("/api/me", headers=bearer(token))
        assert res.status_code == 403
        assert res.json()["code"] == "FORBIDDEN"
        # 沒有被刪除
        assert client.get("/api/me", headers=bearer(token)).status_code == 200

    assert client.delete("/api/me").status_code == 401


def test_authority_me_includes_building(client: TestClient, authority_token: str) -> None:
    res = client.get("/api/me", headers=bearer(authority_token))
    assert res.json()["data"] == {
        "user_id": AUTHORITY_ID,
        "user_name": "綜合體育館（新體）管理室",
        "email": "ntupe@ntu.edu.tw",
        "phone_number": "0233665959",
        "role": "authority",
        "building": {"building_id": "BD001", "name": "綜合體育館（新體）"},
    }


def test_register_stores_phone_without_dashes(client: TestClient) -> None:
    data = register(client, phone_number="0987-654-321")
    assert data["user"]["phone_number"] == "0987654321"


def test_register_validates_fields(client: TestClient) -> None:
    res = client.post(
        "/api/auth/register",
        json=new_account(passwd="short", phone_number="09-abc", email="not-an-email", user_name=" "),
    )
    assert res.status_code == 422
    body = res.json()
    assert body["code"] == "VALIDATION_FAILED"
    assert set(body["errors"]) == {"passwd", "phone_number", "email", "user_name"}


def test_register_rejects_duplicate_email_and_phone(client: TestClient) -> None:
    existing = register(client)["user"]

    res = client.post(
        "/api/auth/register",
        json=new_account(email=existing["email"], phone_number=existing["phone_number"]),
    )
    assert res.status_code == 422
    assert set(res.json()["errors"]) == {"email", "phone_number"}

    only_phone = client.post(
        "/api/auth/register",
        json=new_account(phone_number=existing["phone_number"]),
    )
    assert set(only_phone.json()["errors"]) == {"phone_number"}


def test_member_updates_profile(client: TestClient) -> None:
    data = register(client)
    token, user = data["token"], data["user"]
    new_email = f"renamed{user['user_id']}@ntu.edu.tw"

    res = client.put(
        "/api/me",
        headers=bearer(token),
        json={"user_name": "新名字", "phone_number": "0911 222 333", "email": new_email},
    )
    assert res.status_code == 200
    # email 以小寫儲存（new_email 含大寫的 USER）
    expected = {
        **user,
        "user_name": "新名字",
        "phone_number": "0911222333",
        "email": new_email.lower(),
    }
    assert res.json()["data"] == expected
    assert client.get("/api/me", headers=bearer(token)).json()["data"] == expected

    # 送出與自己原本相同的 email、電話不算重複
    same = client.put(
        "/api/me",
        headers=bearer(token),
        json={"user_name": "新名字", "phone_number": "0911222333", "email": new_email},
    )
    assert same.status_code == 200


def test_update_profile_rejects_contact_used_by_another_account(client: TestClient) -> None:
    other = register(client)["user"]
    data = register(client)

    res = client.put(
        "/api/me",
        headers=bearer(data["token"]),
        json={
            "user_name": data["user"]["user_name"],
            "phone_number": data["user"]["phone_number"],
            "email": other["email"],
        },
    )
    assert res.status_code == 422
    assert set(res.json()["errors"]) == {"email"}


def test_authority_cannot_rename_itself(client: TestClient, authority_token: str) -> None:
    me = client.get("/api/me", headers=bearer(authority_token)).json()["data"]
    contact = {"phone_number": me["phone_number"], "email": me["email"]}

    renamed = client.put(
        "/api/me", headers=bearer(authority_token), json={**contact, "user_name": "改名"}
    )
    assert renamed.status_code == 422
    assert set(renamed.json()["errors"]) == {"user_name"}

    phone_only = client.put(
        "/api/me",
        headers=bearer(authority_token),
        json={**contact, "user_name": me["user_name"], "phone_number": "0233660000"},
    )
    assert phone_only.status_code == 200
    assert phone_only.json()["data"] == {**me, "phone_number": "0233660000"}


def test_change_password(client: TestClient) -> None:
    account = new_account(passwd="old-password")
    token = client.post("/api/auth/register", json=account).json()["data"]["token"]

    def change(old: str, new: str) -> Any:
        return client.put(
            "/api/me/password",
            headers=bearer(token),
            json={"old_passwd": old, "new_passwd": new},
        )

    for old, new, field in [
        ("wrong-password", "new-password", "old_passwd"),
        ("old-password", "old-password", "new_passwd"),
        ("old-password", "short", "new_passwd"),
    ]:
        res = change(old, new)
        assert res.status_code == 422, (old, new)
        assert set(res.json()["errors"]) == {field}

    res = change("old-password", "new-password")
    assert res.status_code == 200
    assert res.json() == {"success": True, "data": None}

    def login(passwd: str) -> int:
        res = client.post("/api/auth/login", json={"email": account["email"], "passwd": passwd})
        status: int = res.status_code
        return status

    assert login("old-password") == 401
    assert login("new-password") == 200


def test_logout_requires_login(client: TestClient) -> None:
    token = register(client)["token"]
    res = client.post("/api/auth/logout", headers=bearer(token))
    assert res.status_code == 200
    assert res.json() == {"success": True, "data": None}
    assert client.post("/api/auth/logout").status_code == 401


def test_overlong_password_is_a_wrong_password_not_a_server_error(client: TestClient) -> None:
    account = new_account()
    token = register(client, **account)["token"]
    overlong = "x" * 80  # bcrypt 只接受 72 bytes 以內

    login = client.post("/api/auth/login", json={"email": account["email"], "passwd": overlong})
    assert login.status_code == 401
    assert login.json()["code"] == "INVALID_CREDENTIALS"

    change = client.put(
        "/api/me/password",
        headers=bearer(token),
        json={"old_passwd": overlong, "new_passwd": "new-password"},
    )
    assert change.status_code == 422
    assert set(change.json()["errors"]) == {"old_passwd"}
