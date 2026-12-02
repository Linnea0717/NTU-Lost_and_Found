"""我的帳號：api.md 第 2 節的 /api/me。"""

from typing import Any

from fastapi import APIRouter, Depends
from psycopg.rows import DictRow
from pydantic import BaseModel

from .. import auth, db, formats
from ..accounts import check_contact_unique, unique_contact_guard
from ..auth import current_user, require_role
from ..errors import validation_error
from ..fields import Email, Passwd, Phone, UserName
from ..responses import ok

router = APIRouter(prefix="/me", tags=["me"])


@router.get("")
def get_me(user: DictRow = Depends(current_user)) -> dict[str, Any]:
    return ok(formats.me(user))


class ProfileBody(BaseModel):
    user_name: UserName
    phone_number: Phone
    email: Email


@router.put("")
def update_me(body: ProfileBody, user: DictRow = Depends(current_user)) -> dict[str, Any]:
    # Authority 的 user_name 是處室名稱，只能由 Admin 修改
    if user["role"] == "authority" and body.user_name != user["user_name"]:
        raise validation_error("user_name", "保管單位名稱由管理員修改")
    with db.transaction() as cur:
        check_contact_unique(cur, body.email, body.phone_number, exclude_user_id=user["user_id"])
        with unique_contact_guard():
            cur.execute(
                """
                UPDATE users SET user_name = %s, phone_number = %s, email = %s
                WHERE user_id = %s
                """,
                (body.user_name, body.phone_number, body.email, user["user_id"]),
            )
        updated = auth.fetch_user(cur, user["user_id"])
    assert updated is not None
    return ok(formats.me(updated))


class PasswordBody(BaseModel):
    old_passwd: str
    new_passwd: Passwd


@router.put("/password")
def change_password(body: PasswordBody, user: DictRow = Depends(current_user)) -> dict[str, Any]:
    if not auth.verify_password(body.old_passwd, user["passwd"]):
        raise validation_error("old_passwd", "目前的密碼不正確")
    if body.new_passwd == body.old_passwd:
        raise validation_error("new_passwd", "新密碼不可與目前的密碼相同")
    with db.transaction() as cur:
        # 條件加上剛才驗證過的舊雜湊：期間若密碼已被改過（例如同時送出兩次），不覆寫
        cur.execute(
            "UPDATE users SET passwd = %s WHERE user_id = %s AND passwd = %s",
            (auth.hash_password(body.new_passwd), user["user_id"], user["passwd"]),
        )
        if cur.rowcount == 0:
            raise validation_error("old_passwd", "目前的密碼不正確")
    return ok(None)


@router.delete("")
def delete_me(user: DictRow = Depends(require_role("member"))) -> dict[str, Any]:
    """soft delete；Authority 由 Admin 停用，Admin 不能刪除自己。"""
    with db.transaction() as cur:
        cur.execute(
            "UPDATE users SET status = 'deleted' WHERE user_id = %s", (user["user_id"],)
        )
    return ok(None)
