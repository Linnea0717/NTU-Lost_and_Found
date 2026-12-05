"""Admin 建築物與類別：api.md 8.2 的 /api/admin/buildings 與 /api/admin/types（只接受 role = admin）。

列表沿用公開的 GET /api/buildings、GET /api/types（routers/catalog.py）。不提供刪除端點。
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Literal

from fastapi import APIRouter, Depends
from psycopg import Cursor
from psycopg import errors as pg_errors
from psycopg.rows import DictRow
from pydantic import BaseModel

from .. import db, formats
from ..auth import require_role
from ..errors import ApiError, FieldErrors, validation_error, validation_failed
from ..fields import BuildingId, BuildingName, Department, RuleDays, TypeName
from ..ids import next_id
from ..item_status import SELLABLE_ACTIONS
from ..responses import ok
from .catalog import TYPE_SELECT

router = APIRouter(prefix="/admin", tags=["admin"])

require_admin = require_role("admin")


class BuildingProfile(BaseModel):
    name: BuildingName
    department: Department


class NewBuilding(BuildingProfile):
    building_id: BuildingId


@router.post("/buildings", status_code=201)
def create_building(body: NewBuilding, user: DictRow = Depends(require_admin)) -> dict[str, Any]:
    """building_id 由 Admin 指定；與現有建築物重複時由 PK 擋下，回 422。"""
    with db.transaction() as cur:
        try:
            cur.execute(
                """
                INSERT INTO building (building_id, name, department) VALUES (%s, %s, %s)
                RETURNING building_id, name, department
                """,
                (body.building_id, body.name, body.department),
            )
        except pg_errors.UniqueViolation as exc:
            raise validation_error("building_id", "建築物編號已被使用") from exc
        row = cur.fetchone()
    assert row is not None
    return ok(formats.building(row))


@router.put("/buildings/{building_id}")
def update_building(
    building_id: str, body: BuildingProfile, user: DictRow = Depends(require_admin)
) -> dict[str, Any]:
    """修改名稱與管理單位；building_id 不可修改。"""
    with db.transaction() as cur:
        cur.execute(
            """
            UPDATE building SET name = %s, department = %s WHERE building_id = %s
            RETURNING building_id, name, department
            """,
            (body.name, body.department, building_id),
        )
        row = cur.fetchone()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "找不到此建築物")
    return ok(formats.building(row))


OverdueAction = Literal["discard", "sell", "pending", "donate", "return_to_bank", "send_to_police"]


class TypeProfile(BaseModel):
    name: TypeName
    max_claim_days: RuleDays
    overdue_action: OverdueAction
    max_preserve_days: RuleDays | None


TYPE_NAME_TAKEN = "類別名稱已被使用"


def rule_errors(body: TypeProfile) -> FieldErrors:
    """招領與保存規則的檢查：sell、pending 類別須有 sell_rule（保存期限 = 招領期限 +
    max_preserve_days，pending 物品也可由 Authority 安排販售）。max_claim_days 在 type、
    max_preserve_days 在 sell_rule，兩表之間的關係無法以 CHECK 表達，由後端在寫入兩表的
    同一個 transaction 內驗證。"""
    if body.max_preserve_days is None and body.overdue_action in SELLABLE_ACTIONS:
        return {"max_preserve_days": ["可販售或待決定的類別須填寫保存天數"]}
    return {}


def check_type_fields(
    cur: Cursor[DictRow], body: TypeProfile, exclude_type_id: str | None = None
) -> None:
    """名稱不可與其他類別重複、規則須符合 rule_errors；有任一項不符時回 422，
    errors 一次列出所有有問題的欄位。"""
    cur.execute(
        """
        SELECT EXISTS (
            SELECT 1 FROM type WHERE name = %s AND type_id IS DISTINCT FROM %s
        ) AS taken
        """,
        (body.name, exclude_type_id),
    )
    row = cur.fetchone()
    errors: FieldErrors = {"name": [TYPE_NAME_TAKEN]} if row and row["taken"] else {}
    errors |= rule_errors(body)
    if errors:
        raise validation_failed(errors)


@contextmanager
def unique_name_guard() -> Iterator[None]:
    """包住 INSERT／UPDATE type：check_type_fields 之後若有同時寫入的同名類別搶先，
    由 DB 的 UNIQUE (name) 擋下，同樣轉成 422（用法同 accounts.unique_contact_guard）。
    其他 constraint（例如 type_id 的 PK）的錯誤照常拋出。"""
    try:
        yield
    except pg_errors.UniqueViolation as exc:
        if "name" in (exc.diag.constraint_name or ""):
            raise validation_error("name", TYPE_NAME_TAKEN) from exc
        raise


def fetch_type(cur: Cursor[DictRow], type_id: str) -> formats.Json:
    cur.execute(TYPE_SELECT + " WHERE t.type_id = %s", (type_id,))
    row = cur.fetchone()
    assert row is not None
    return formats.type_(row)


def save_sell_rule(cur: Cursor[DictRow], type_id: str, max_preserve_days: int | None) -> None:
    """max_preserve_days 為 None 時刪除該類別的 sell_rule，有值時新增或更新。"""
    if max_preserve_days is None:
        cur.execute("DELETE FROM sell_rule WHERE type_id = %s", (type_id,))
        return
    cur.execute(
        """
        INSERT INTO sell_rule (type_id, max_preserve_days) VALUES (%s, %s)
        ON CONFLICT (type_id) DO UPDATE SET max_preserve_days = EXCLUDED.max_preserve_days
        """,
        (type_id, max_preserve_days),
    )


@router.post("/types", status_code=201)
def create_type(body: TypeProfile, user: DictRow = Depends(require_admin)) -> dict[str, Any]:
    """新增類別：type_id 依流水號產生，type 與 sell_rule 在同一個 transaction 內寫入。"""
    with db.transaction() as cur:
        check_type_fields(cur, body)
        type_id = next_id(cur, "type", "type_id", "TYPE", 2)
        with unique_name_guard():
            cur.execute(
                """
                INSERT INTO type (type_id, name, max_claim_days, overdue_action)
                VALUES (%s, %s, %s, %s)
                """,
                (type_id, body.name, body.max_claim_days, body.overdue_action),
            )
        save_sell_rule(cur, type_id, body.max_preserve_days)
        data = fetch_type(cur, type_id)
    return ok(data)


@router.put("/types/{type_id}")
def update_type(
    type_id: str, body: TypeProfile, user: DictRow = Depends(require_admin)
) -> dict[str, Any]:
    """修改名稱與規則，request 同 POST（四個欄位都要送）。

    先鎖住該類別的列，同一類別的修改依序執行：type 與 sell_rule 的寫入及兩者關係的驗證
    在同一個 transaction 內完成，不會與另一次修改交錯。
    """
    with db.transaction() as cur:
        cur.execute("SELECT 1 FROM type WHERE type_id = %s FOR UPDATE", (type_id,))
        if cur.fetchone() is None:
            raise ApiError(404, "NOT_FOUND", "找不到此類別")
        check_type_fields(cur, body, type_id)
        with unique_name_guard():
            cur.execute(
                """
                UPDATE type SET name = %s, max_claim_days = %s, overdue_action = %s
                WHERE type_id = %s
                """,
                (body.name, body.max_claim_days, body.overdue_action, type_id),
            )
        save_sell_rule(cur, type_id, body.max_preserve_days)
        data = fetch_type(cur, type_id)
    return ok(data)
