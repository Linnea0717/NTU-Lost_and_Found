"""帳號欄位的正規化與驗證，以 Annotated 型別供 pydantic model 使用：

    class RegisterBody(BaseModel):
        phone_number: Phone

驗證失敗時 raise ValueError("訊息")，main.py 會把訊息放進 422 的 errors。
"""

import re
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

PHONE_MAX_LENGTH = 20  # users.phone_number VARCHAR(20)
EMAIL_MAX_LENGTH = 254  # users.email VARCHAR(254)
USER_NAME_MAX_LENGTH = 20  # users.user_name VARCHAR(20)
PASSWD_MIN_LENGTH = 8
PASSWD_MAX_BYTES = 72  # bcrypt 只使用前 72 bytes，超過時 bcrypt 套件會拋出錯誤


def normalize_phone(value: str) -> str:
    """移除 - 與空白後須為純數字（DB CHECK ^[0-9]+$），例如 0912-345-678 → 0912345678。"""
    digits = re.sub(r"[-\s]", "", value)
    if not re.fullmatch(r"[0-9]+", digits):
        raise ValueError("電話只能包含數字、- 與空白")
    if len(digits) > PHONE_MAX_LENGTH:
        raise ValueError(f"電話最多 {PHONE_MAX_LENGTH} 位數字")
    return digits


def normalize_email(value: str) -> str:
    """去除前後空白並轉小寫：email 的 UNIQUE 區分大小寫，統一以小寫儲存與比對。"""
    return value.strip().lower()


def check_email(value: str) -> str:
    email = normalize_email(value)
    if len(email) > EMAIL_MAX_LENGTH:
        raise ValueError(f"email 最多 {EMAIL_MAX_LENGTH} 個字元")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("email 格式錯誤")
    return email


def check_passwd(value: str) -> str:
    if len(value) < PASSWD_MIN_LENGTH:
        raise ValueError(f"密碼至少 {PASSWD_MIN_LENGTH} 個字元")
    if len(value.encode()) > PASSWD_MAX_BYTES:
        raise ValueError("密碼過長")
    return value


Phone = Annotated[str, AfterValidator(normalize_phone)]
Email = Annotated[str, AfterValidator(check_email)]
Passwd = Annotated[str, AfterValidator(check_passwd)]
UserName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=USER_NAME_MAX_LENGTH),
]
