"""註冊、登入、登出：api.md 第 2 節。"""

from typing import Any

from fastapi import APIRouter, Depends
from psycopg.rows import DictRow
from pydantic import BaseModel

from .. import auth, db, formats
from ..accounts import check_contact_unique, unique_contact_guard
from ..errors import ApiError
from ..fields import Email, Passwd, Phone, UserName, normalize_email
from ..ids import next_id
from ..responses import ok

router = APIRouter(prefix="/auth", tags=["auth"])

# email 不存在時也比對一次雜湊，讓回應時間與密碼錯誤相同，無法藉此得知 email 是否已註冊
_DUMMY_HASH = auth.hash_password("dummy-password")


class RegisterBody(BaseModel):
    user_name: UserName
    passwd: Passwd
    phone_number: Phone
    email: Email


def login_result(user: DictRow) -> dict[str, Any]:
    """登入與註冊共用的回傳：{ token, expires_at, user: Me }。"""
    token, expires_at = auth.issue_token(user["user_id"])
    return {"token": token, "expires_at": expires_at.isoformat(), "user": formats.me(user)}


@router.post("/register", status_code=201)
def register(body: RegisterBody) -> dict[str, Any]:
    passwd_hash = auth.hash_password(body.passwd)
    with db.transaction() as cur:
        check_contact_unique(cur, body.email, body.phone_number)
        user_id = next_id(cur, "users", "user_id", "USER", 4)
        with unique_contact_guard():
            cur.execute(
                """
                INSERT INTO users (user_id, user_name, passwd, phone_number, email, role)
                VALUES (%s, %s, %s, %s, %s, 'member')
                """,
                (user_id, body.user_name, passwd_hash, body.phone_number, body.email),
            )
        user = auth.fetch_user(cur, user_id)
    assert user is not None
    return ok(login_result(user))


class LoginBody(BaseModel):
    email: str
    passwd: str


@router.post("/login")
def login(body: LoginBody) -> dict[str, Any]:
    with db.transaction() as cur:
        user = auth.fetch_user_by_email(cur, normalize_email(body.email))
    passwd_ok = auth.verify_password(body.passwd, user["passwd"] if user else _DUMMY_HASH)
    if user is None or not passwd_ok:
        raise ApiError(401, "INVALID_CREDENTIALS", "email 或密碼錯誤")
    if user["status"] != "active":
        raise ApiError(403, "ACCOUNT_DISABLED", "此帳號已停用")
    return ok(login_result(user))


@router.post("/logout")
def logout(user: DictRow = Depends(auth.current_user)) -> dict[str, Any]:
    """JWT 不存於伺服器，登出由前端丟棄 token；這裡只確認 token 仍有效。"""
    return ok(None)
