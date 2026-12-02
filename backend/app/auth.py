"""密碼雜湊、登入 token（JWT）與目前使用者的依賴。

endpoint 需要登入時，在參數加上依賴（類似 Laravel 的 auth middleware）：

    def get_me(user: DictRow = Depends(current_user)): ...
    def delete_me(user: DictRow = Depends(require_role("member"))): ...

未登入或 token 無效回 401；角色不符回 403。
"""

from collections.abc import Callable
from datetime import datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Cursor
from psycopg.rows import DictRow

from . import db
from .config import get_settings
from .errors import ApiError
from .fields import PASSWD_MAX_BYTES
from .timezone import TAIPEI

BCRYPT_ROUNDS = 12  # 與 DB 組產生現有密碼時相同（$2b$12$）
TOKEN_LIFETIME = timedelta(days=7)
JWT_ALGORITHM = "HS256"

# 帳號與 Me 格式需要的欄位；Authority 另帶所屬建築物，其他角色為 NULL
USER_SELECT = """
    SELECT u.user_id, u.user_name, u.passwd, u.email, u.phone_number, u.role, u.status,
           a.building_id, b.name AS building_name
    FROM users AS u
    LEFT JOIN authorities AS a ON a.user_id = u.user_id
    LEFT JOIN building AS b ON b.building_id = a.building_id
"""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode()


def verify_password(password: str, hashed: str) -> bool:
    encoded = password.encode()
    # bcrypt 套件遇到超過 72 bytes 的密碼會拋出 ValueError；這種密碼不可能是正確的
    if len(encoded) > PASSWD_MAX_BYTES:
        return False
    return bcrypt.checkpw(encoded, hashed.encode())


def _jwt_secret() -> str:
    secret = get_settings().jwt_secret
    if not secret:
        raise RuntimeError("JWT_SECRET 未設定")
    return secret


def issue_token(user_id: str, now: datetime | None = None) -> tuple[str, datetime]:
    """回傳 (token, expires_at)；expires_at 為臺北時間，精確到秒。"""
    now = now or datetime.now(TAIPEI)
    expires_at = (now + TOKEN_LIFETIME).astimezone(TAIPEI).replace(microsecond=0)
    token = jwt.encode(
        {"sub": user_id, "exp": int(expires_at.timestamp())},
        _jwt_secret(),
        algorithm=JWT_ALGORITHM,
    )
    return token, expires_at


def fetch_user(cur: Cursor[DictRow], user_id: str) -> DictRow | None:
    cur.execute(USER_SELECT + " WHERE u.user_id = %s", (user_id,))
    return cur.fetchone()


def fetch_user_by_email(cur: Cursor[DictRow], email: str) -> DictRow | None:
    cur.execute(USER_SELECT + " WHERE u.email = %s", (email,))
    return cur.fetchone()


def _unauthorized(message: str = "請先登入") -> ApiError:
    return ApiError(401, "UNAUTHORIZED", message)


def user_id_from_token(token: str) -> str:
    """驗證簽章與期限，回傳 user_id；無效或過期時拋出 401。"""
    try:
        payload = jwt.decode(token, _jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise _unauthorized("登入已過期，請重新登入")
    except jwt.InvalidTokenError:
        raise _unauthorized()
    user_id = payload.get("sub")
    if not isinstance(user_id, str):
        raise _unauthorized()
    return user_id


# auto_error=False：沒有 Authorization header 時不讓 FastAPI 自行回 403，改由 current_user 回 401
_bearer = HTTPBearer(auto_error=False)


def fetch_active_user(user_id: str) -> DictRow | None:
    """每次請求都查一次 users：帳號被刪除或停用後，尚未過期的舊 token 也立即失效。"""
    with db.transaction() as cur:
        user = fetch_user(cur, user_id)
    if user is None or user["status"] != "active":
        return None
    return user


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> DictRow:
    """目前登入的使用者（auth.USER_SELECT 的欄位）。"""
    if credentials is None:
        raise _unauthorized()
    user = fetch_active_user(user_id_from_token(credentials.credentials))
    if user is None:
        raise _unauthorized()
    return user


def optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> DictRow | None:
    """公開 API 用：已登入時回傳使用者，否則回傳 None，不回 401。

    token 無效、過期或帳號已停用時同樣視為未登入，公開頁面不因舊 token 而無法瀏覽。
    """
    if credentials is None:
        return None
    try:
        user_id = user_id_from_token(credentials.credentials)
    except ApiError:
        return None
    return fetch_active_user(user_id)


def require_role(*roles: str) -> Callable[..., DictRow]:
    """產生「必須是其中一種角色」的依賴，例如 Depends(require_role("authority", "admin"))。

    未登入由 current_user 回 401；已登入但角色不符回 403。
    回傳的是內部定義的函式（閉包），它記得呼叫時傳入的 roles，FastAPI 每次請求時執行它。
    """

    def dependency(user: DictRow = Depends(current_user)) -> DictRow:
        if user["role"] not in roles:
            raise ApiError(403, "FORBIDDEN", "沒有權限")
        return user

    return dependency
