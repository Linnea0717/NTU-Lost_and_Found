"""Admin 帳號管理：api.md 8.1 的 /api/admin/users 與 /api/admin/authorities（只接受 role = admin）。"""

import re
from typing import Any, Literal

from fastapi import APIRouter, Depends
from psycopg import Cursor, sql
from psycopg.rows import DictRow
from pydantic import BaseModel

from .. import auth, db, formats
from ..accounts import check_authority_fields, unique_contact_guard
from ..auth import require_role
from ..errors import ApiError
from ..fields import Email, Passwd, Phone, UserName
from ..ids import next_id
from ..item_search import escape_like, strip_or_none
from ..pagination import PageParams, fetch_page, page_params
from ..responses import ok, ok_page

router = APIRouter(prefix="/admin", tags=["admin"])

require_admin = require_role("admin")

Role = Literal["member", "authority", "admin"]
UserStatus = Literal["active", "deleted"]

# AdminUser 需要的欄位與 JOIN（同 auth.USER_SELECT，但不取 passwd）
ADMIN_USER_COLUMNS = sql.SQL(
    "u.user_id, u.user_name, u.email, u.phone_number, u.role, u.status,"
    " a.building_id, b.name AS building_name"
)
ADMIN_USER_FROM = sql.SQL(
    """
    FROM users AS u
    LEFT JOIN authorities AS a ON a.user_id = u.user_id
    LEFT JOIN building AS b ON b.building_id = a.building_id
    """
)


def user_not_found() -> ApiError:
    return ApiError(404, "NOT_FOUND", "找不到此帳號")


def fetch_admin_user(cur: Cursor[DictRow], user_id: str) -> formats.Json:
    """帳號的 AdminUser；不存在時回 404。"""
    cur.execute(
        sql.SQL("SELECT {columns} {from_} WHERE u.user_id = %s").format(
            columns=ADMIN_USER_COLUMNS, from_=ADMIN_USER_FROM
        ),
        (user_id,),
    )
    row = cur.fetchone()
    if row is None:
        raise user_not_found()
    return formats.admin_user(row)


def fetch_role(cur: Cursor[DictRow], user_id: str) -> str | None:
    cur.execute("SELECT role FROM users WHERE user_id = %s", (user_id,))
    row = cur.fetchone()
    return row["role"] if row else None


@router.get("/users")
def list_users(
    role: Role | None = None,
    status: UserStatus | None = None,
    q: str | None = None,
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_admin),
) -> dict[str, Any]:
    """所有帳號，依 user_id 排序；q 以部分比對搜尋 user_name、email、phone_number。"""
    conditions: list[sql.Composable] = []
    args: list[Any] = []
    if role is not None:
        conditions.append(sql.SQL("u.role = %s"))
        args.append(role)
    if status is not None:
        conditions.append(sql.SQL("u.status = %s"))
        args.append(status)
    keyword = strip_or_none(q)
    if keyword is not None:
        conditions.append(
            sql.SQL("(u.user_name ILIKE %s OR u.email ILIKE %s OR u.phone_number ILIKE %s)")
        )
        pattern = f"%{escape_like(keyword)}%"
        # 電話以純數字儲存：0233-665-959 也能找到 0233665959（只剩 - 與空白時沿用原字串）
        phone_pattern = f"%{escape_like(re.sub(r'[-\s]', '', keyword) or keyword)}%"
        args += [pattern, pattern, phone_pattern]

    from_where: sql.Composable = ADMIN_USER_FROM
    if conditions:
        from_where += sql.SQL(" WHERE ") + sql.SQL(" AND ").join(conditions)

    with db.transaction() as cur:
        rows, meta = fetch_page(
            cur, ADMIN_USER_COLUMNS, from_where, args, sql.SQL("u.user_id"), params
        )
    return ok_page([formats.admin_user(r) for r in rows], meta)


@router.get("/users/{user_id}")
def get_user(user_id: str, user: DictRow = Depends(require_admin)) -> dict[str, Any]:
    with db.transaction() as cur:
        data = fetch_admin_user(cur, user_id)
    return ok(data)


class AuthorityProfile(BaseModel):
    user_name: UserName
    email: Email
    phone_number: Phone
    building_id: str


class NewAuthority(AuthorityProfile):
    passwd: Passwd


@router.post("/authorities", status_code=201)
def create_authority(body: NewAuthority, user: DictRow = Depends(require_admin)) -> dict[str, Any]:
    """建立 Authority：同一個 transaction 內 INSERT users（role = authority）與 authorities。"""
    passwd_hash = auth.hash_password(body.passwd)
    with db.transaction() as cur:
        check_authority_fields(
            cur, body.user_name, body.email, body.phone_number, body.building_id
        )
        user_id = next_id(cur, "users", "user_id", "USER", 4)
        with unique_contact_guard():
            cur.execute(
                """
                INSERT INTO users (user_id, user_name, passwd, phone_number, email, role)
                VALUES (%s, %s, %s, %s, %s, 'authority')
                """,
                (user_id, body.user_name, passwd_hash, body.phone_number, body.email),
            )
        cur.execute(
            "INSERT INTO authorities (user_id, building_id) VALUES (%s, %s)",
            (user_id, body.building_id),
        )
        data = fetch_admin_user(cur, user_id)
    return ok(data)


@router.put("/authorities/{user_id}")
def update_authority(
    user_id: str, body: AuthorityProfile, user: DictRow = Depends(require_admin)
) -> dict[str, Any]:
    """修改 Authority 的基本資料與所屬建築物；user_id 不是 Authority 時回 404。"""
    with db.transaction() as cur:
        if fetch_role(cur, user_id) != "authority":
            raise ApiError(404, "NOT_FOUND", "找不到此保管單位")
        check_authority_fields(
            cur, body.user_name, body.email, body.phone_number, body.building_id, user_id
        )
        with unique_contact_guard():
            cur.execute(
                """
                UPDATE users SET user_name = %s, phone_number = %s, email = %s
                WHERE user_id = %s
                """,
                (body.user_name, body.phone_number, body.email, user_id),
            )
        cur.execute(
            "UPDATE authorities SET building_id = %s WHERE user_id = %s",
            (body.building_id, user_id),
        )
        data = fetch_admin_user(cur, user_id)
    return ok(data)


class StatusBody(BaseModel):
    status: UserStatus


@router.put("/users/{user_id}/status")
def set_user_status(
    user_id: str, body: StatusBody, user: DictRow = Depends(require_admin)
) -> dict[str, Any]:
    """停用（deleted）或恢復（active）帳號。Admin 帳號（含自己）不能停用。

    停用後 auth.current_user 查到 status = deleted，該帳號尚未過期的 token 也立即失效。
    """
    with db.transaction() as cur:
        role = fetch_role(cur, user_id)
        if role is None:
            raise user_not_found()
        if role == "admin" and body.status == "deleted":
            raise ApiError(403, "FORBIDDEN", "不能停用管理員帳號")
        cur.execute(
            "UPDATE users SET status = %s WHERE user_id = %s", (body.status, user_id)
        )
        data = fetch_admin_user(cur, user_id)
    return ok(data)


class ResetPasswordBody(BaseModel):
    new_passwd: Passwd


@router.put("/users/{user_id}/password")
def reset_password(
    user_id: str, body: ResetPasswordBody, user: DictRow = Depends(require_admin)
) -> dict[str, Any]:
    passwd_hash = auth.hash_password(body.new_passwd)
    with db.transaction() as cur:
        cur.execute("UPDATE users SET passwd = %s WHERE user_id = %s", (passwd_hash, user_id))
        if cur.rowcount == 0:
            raise user_not_found()
    return ok(None)
