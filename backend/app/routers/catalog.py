"""篩選條件（公開）：api.md 第 3 節。"""

from typing import Any

from fastapi import APIRouter

from .. import db, formats
from ..responses import ok

router = APIRouter(tags=["catalog"])

# Type 的欄位：max_preserve_days 來自 sell_rule，沒有紀錄時為 NULL（routers/admin_catalog.py 共用）
TYPE_SELECT = """
    SELECT t.type_id, t.name, t.max_claim_days, t.overdue_action, sr.max_preserve_days
    FROM type AS t
    LEFT JOIN sell_rule AS sr ON sr.type_id = t.type_id
"""


@router.get("/buildings")
def list_buildings() -> dict[str, Any]:
    with db.transaction() as cur:
        cur.execute(
            "SELECT building_id, name, department FROM building ORDER BY building_id"
        )
        rows = cur.fetchall()
    return ok([formats.building(r) for r in rows])


@router.get("/types")
def list_types() -> dict[str, Any]:
    with db.transaction() as cur:
        cur.execute(TYPE_SELECT + " ORDER BY t.type_id")
        rows = cur.fetchall()
    return ok([formats.type_(r) for r in rows])


@router.get("/colors")
def list_colors() -> dict[str, Any]:
    with db.transaction() as cur:
        cur.execute("SELECT color_name FROM color ORDER BY color_id")
        rows = cur.fetchall()
    return ok([r["color_name"] for r in rows])


@router.get("/buildings/claiming-counts")
def building_claiming_counts() -> dict[str, Any]:
    with db.transaction() as cur:
        cur.execute(
            """
            SELECT found_building_id AS id, COUNT(*) AS n
            FROM item
            WHERE current_status = 'claiming'
            GROUP BY found_building_id
            ORDER BY found_building_id
            """
        )
        rows = cur.fetchall()
    return ok({r["id"]: r["n"] for r in rows})


@router.get("/types/claiming-counts")
def type_claiming_counts() -> dict[str, Any]:
    with db.transaction() as cur:
        cur.execute(
            """
            SELECT type_id AS id, COUNT(*) AS n
            FROM item
            WHERE current_status = 'claiming'
            GROUP BY type_id
            ORDER BY type_id
            """
        )
        rows = cur.fetchall()
    return ok({r["id"]: r["n"] for r in rows})
