"""帳號共用的檢查：註冊、修改個人資料、Admin 建立與修改帳號都會用到。"""

from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Cursor, errors
from psycopg.rows import DictRow

from .errors import FieldErrors, validation_error, validation_failed

TAKEN_MESSAGES = {"email": "email 已被使用", "phone_number": "電話已被使用"}


def contact_errors(
    cur: Cursor[DictRow], email: str, phone_number: str, exclude_user_id: str | None = None
) -> FieldErrors:
    """email、phone_number 與其他帳號（含已刪除的帳號）重複時，回傳每個重複欄位的錯誤。"""
    cur.execute(
        """
        SELECT bool_or(email = %(email)s) AS email,
               bool_or(phone_number = %(phone)s) AS phone_number
        FROM users
        WHERE (email = %(email)s OR phone_number = %(phone)s)
          AND user_id IS DISTINCT FROM %(exclude)s
        """,
        {"email": email, "phone": phone_number, "exclude": exclude_user_id},
    )
    row = cur.fetchone()
    return {field: [message] for field, message in TAKEN_MESSAGES.items() if row and row[field]}


def check_contact_unique(
    cur: Cursor[DictRow], email: str, phone_number: str, exclude_user_id: str | None = None
) -> None:
    """email、phone_number 重複時回 422，errors 列出所有重複的欄位。"""
    taken = contact_errors(cur, email, phone_number, exclude_user_id)
    if taken:
        raise validation_failed(taken)


@contextmanager
def unique_contact_guard() -> Iterator[None]:
    """包住 INSERT／UPDATE users：check_contact_unique 之後若有同時寫入的帳號搶先，
    由 DB 的 UNIQUE 擋下，同樣轉成 422。

    用法：with unique_contact_guard(): cur.execute("INSERT ...")
    with 區塊內拋出的例外會在 yield 這一行出現，因此可以在這裡攔下並轉換；
    raise ... from exc 保留原本的例外，log 中看得到 DB 的錯誤。
    """
    try:
        yield
    except errors.UniqueViolation as exc:
        constraint = exc.diag.constraint_name or ""
        for field in TAKEN_MESSAGES:
            if field in constraint:
                raise validation_error(field, TAKEN_MESSAGES[field]) from exc
        raise


def authority_name_errors(
    cur: Cursor[DictRow], user_name: str, exclude_user_id: str | None = None
) -> FieldErrors:
    """Authority 的 user_name（處室名稱）與其他 Authority（含已停用者）重複時回傳錯誤。

    DB 沒有這條 UNIQUE（Member 可以同名），因此先取得 transaction 層級的 advisory lock，
    讓同時建立或改名的 Authority 排隊，檢查到 commit 之間不會有別人寫入同名的處室。
    """
    cur.execute("SELECT pg_advisory_xact_lock(hashtext('authorities.user_name'))")
    cur.execute(
        """
        SELECT EXISTS (
            SELECT 1 FROM users
            WHERE role = 'authority' AND user_name = %s AND user_id IS DISTINCT FROM %s
        ) AS taken
        """,
        (user_name, exclude_user_id),
    )
    row = cur.fetchone()
    return {"user_name": ["已有同名的保管單位"]} if row and row["taken"] else {}


def check_authority_fields(
    cur: Cursor[DictRow],
    user_name: str,
    email: str,
    phone_number: str,
    building_id: str,
    exclude_user_id: str | None = None,
) -> None:
    """Admin 建立或修改 Authority 前的檢查：處室名稱、email、電話不可重複，建築物須存在。
    有任一項不符時回 422，errors 一次列出所有有問題的欄位。"""
    cur.execute("SELECT 1 FROM building WHERE building_id = %s", (building_id,))
    errors: FieldErrors = {} if cur.fetchone() else {"building_id": ["找不到此建築物"]}
    errors |= authority_name_errors(cur, user_name, exclude_user_id)
    errors |= contact_errors(cur, email, phone_number, exclude_user_id)
    if errors:
        raise validation_failed(errors)
