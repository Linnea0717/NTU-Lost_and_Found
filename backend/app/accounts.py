"""帳號共用的檢查：註冊、修改個人資料、Admin 建立與修改帳號都會用到。"""

from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Cursor, errors
from psycopg.rows import DictRow

from .errors import FieldErrors, validation_error, validation_failed

TAKEN_MESSAGES = {"email": "email 已被使用", "phone_number": "電話已被使用"}


def check_contact_unique(
    cur: Cursor[DictRow], email: str, phone_number: str, exclude_user_id: str | None = None
) -> None:
    """email、phone_number 與其他帳號（含已刪除的帳號）重複時回 422，errors 列出所有重複的欄位。"""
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
    taken: FieldErrors = {
        field: [message] for field, message in TAKEN_MESSAGES.items() if row and row[field]
    }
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
