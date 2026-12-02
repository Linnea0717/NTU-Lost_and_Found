"""表單欄位的正規化與驗證，以 Annotated 型別供 pydantic model 使用：

    class RegisterBody(BaseModel):
        phone_number: Phone

驗證失敗時 raise ValueError("訊息")，main.py 會把訊息放進 422 的 errors。
"""

import re
from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BeforeValidator, Field, StringConstraints

from .timezone import TaipeiDatetime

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


# ---------- 物品與領回紀錄 ----------

ITEM_NAME_MAX_LENGTH = 100  # item.name VARCHAR(100)
FLOOR_MAX_LENGTH = 20  # item.found_floor VARCHAR(20)
CLAIMANT_NAME_MAX_LENGTH = 50  # item_reclaimed.claimant_name VARCHAR(50)
STUDENT_ID_MAX_LENGTH = 9  # item_reclaimed.claimant_student_id CHAR(9)


def blank_to_none(value: object) -> object:
    """選填的文字欄位：空字串或只有空白時視為未填（前端表單的空欄位會送出空字串）。"""
    if isinstance(value, str) and not value.strip():
        return None
    return value


def not_after_now(label: str) -> Callable[[datetime], datetime]:
    """產生「不得晚於現在」的 validator，label 為錯誤訊息中的欄位名稱，例如「拾獲時間」。"""

    def check(value: datetime) -> datetime:
        if value > datetime.now(value.tzinfo):
            raise ValueError(f"{label}不得晚於現在")
        return value

    return check


# 必填：去除前後空白後至少 1 個字元
ItemName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=ITEM_NAME_MAX_LENGTH)
]
ClaimantName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=CLAIMANT_NAME_MAX_LENGTH),
]

# 選填：空白時為 None，否則去除前後空白。BeforeValidator 在型別檢查之前執行，
# 先把空字串換成 None，長度與格式的限制只套用在有填的值。
OptionalText = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True)] | None,
    BeforeValidator(blank_to_none),
]
Floor = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=FLOOR_MAX_LENGTH)] | None,
    BeforeValidator(blank_to_none),
]
StudentId = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=STUDENT_ID_MAX_LENGTH)]
    | None,
    BeforeValidator(blank_to_none),
]
# 證件末四碼：4 個英數字（與前端表單的 pattern 相同）
IdLast4 = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9A-Za-z]{4}$")] | None,
    BeforeValidator(blank_to_none),
]

FoundTime = Annotated[TaipeiDatetime, AfterValidator(not_after_now("拾獲時間"))]
ReclaimedTime = Annotated[TaipeiDatetime, AfterValidator(not_after_now("領回時間"))]


# ---------- 販售場次 ----------

SELLING_NAME_MAX_LENGTH = 100  # selling_item.selling_name VARCHAR(100)
PRICE_MAX = 2_147_483_647  # selling_item.price INT 的上限，超過時 DB 會拋出錯誤

SellingName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=SELLING_NAME_MAX_LENGTH),
]
# 0 以上的整數。strict=True：只接受 JSON 整數，"5"、5.0 等字串或小數也回 422
Price = Annotated[int, Field(strict=True, ge=0, le=PRICE_MAX)]


# ---------- 失物追蹤 ----------

KEYWORD_MAX_LENGTH = 100  # track_item_keywords.keyword VARCHAR(100)
TRACK_MIN_DAYS = 1
TRACK_MAX_DAYS = 180

Keyword = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=KEYWORD_MAX_LENGTH)
]
# 追蹤天數：1～180 的 JSON 整數（strict 同 Price）
DurationDays = Annotated[int, Field(strict=True, ge=TRACK_MIN_DAYS, le=TRACK_MAX_DAYS)]


# ---------- 建築物與類別 ----------

BUILDING_NAME_MAX_LENGTH = 100  # building.name VARCHAR(100)
DEPARTMENT_MAX_LENGTH = 20  # building.department VARCHAR(20)
TYPE_NAME_MAX_LENGTH = 50  # type.name VARCHAR(50)
# 招領與保存天數的上限：期限以 record_time + 天數計算，過大的值會讓日期超出範圍
RULE_MAX_DAYS = 3650

# 現有編號分組：BD + 3 位數字，或 BDA、BDB + 2 位數字（docs/db-schema.md「ID 格式」）
BUILDING_ID_PATTERN = re.compile(r"BD[0-9]{3}|BD[AB][0-9]{2}")


def check_building_id(value: str) -> str:
    if not BUILDING_ID_PATTERN.fullmatch(value):
        raise ValueError("建築物編號須為 BD 加 3 位數字，或 BDA、BDB 加 2 位數字")
    return value


BuildingId = Annotated[
    str, StringConstraints(strip_whitespace=True), AfterValidator(check_building_id)
]
BuildingName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=BUILDING_NAME_MAX_LENGTH),
]
Department = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=DEPARTMENT_MAX_LENGTH)
]
TypeName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TYPE_NAME_MAX_LENGTH)
]
# 招領天數、保存天數：1～RULE_MAX_DAYS 的 JSON 整數（strict 同 Price）
RuleDays = Annotated[int, Field(strict=True, ge=1, le=RULE_MAX_DAYS)]
