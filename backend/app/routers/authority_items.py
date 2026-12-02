"""Authority 物品管理：api.md 7.1 的 /api/authority/items。

只接受 role = authority；每件物品只有它的保管單位（item.authority_id）可以查看與操作，
同建築物的其他 Authority 也回 403。
"""

import dataclasses
from typing import Any

from fastapi import APIRouter, Depends
from psycopg import errors as pg_errors
from psycopg.rows import DictRow
from pydantic import BaseModel

from .. import db, formats
from ..auth import require_role
from ..authority_items import (
    build_detail,
    check_owner,
    check_references,
    fetch_detail,
    fetch_detail_row,
    replace_colors,
)
from ..errors import ApiError
from ..fields import (
    ClaimantName,
    Floor,
    FoundTime,
    IdLast4,
    ItemName,
    OptionalText,
    Phone,
    ReclaimedTime,
    StudentId,
)
from ..ids import next_id
from ..item_search import ItemFilters, item_filters, search_items
from ..item_status import change_status, lock_item, require_status
from ..pagination import PageParams, page_params
from ..responses import ok, ok_page

router = APIRouter(prefix="/authority/items", tags=["authority items"])

require_authority = require_role("authority")


class ItemBody(BaseModel):
    """登錄與修改物品共用；authority_id、record_time、current_status 由後端決定，body 中的值忽略。"""

    name: ItemName
    type_id: str
    colors: list[str] = []
    description: OptionalText = None
    found_time: FoundTime
    found_building_id: str
    found_floor: Floor = None
    location_description: OptionalText = None


class ReclaimBody(BaseModel):
    claimant_name: ClaimantName
    claimant_phone_number: Phone
    claimant_student_id: StudentId = None
    claimant_id_last4: IdLast4 = None
    reclaimed_time: ReclaimedTime


@router.get("")
def list_items(
    filters: ItemFilters = Depends(item_filters),
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_authority),
) -> dict[str, Any]:
    """篩選參數同 GET /api/items，另外限定保管單位為登入者。"""
    # dataclasses.replace：複製一份 filters 並只改 authority_id（ItemFilters 建立後不能修改）
    own = dataclasses.replace(filters, authority_id=user["user_id"])
    with db.transaction() as cur:
        rows, meta = search_items(cur, own, params)
    return ok_page([formats.item_summary(r) for r in rows], meta)


@router.post("", status_code=201)
def create_item(body: ItemBody, user: DictRow = Depends(require_authority)) -> dict[str, Any]:
    with db.transaction() as cur:
        color_ids = check_references(cur, body.type_id, body.found_building_id, body.colors)
        # 編號沿用現有資料的規則：ITEM + 類別編號 2 位 + 該類別內的流水號 5 位，例如 TYPE18 → ITEM1800424
        item_id = next_id(cur, "item", "item_id", f"ITEM{body.type_id.removeprefix('TYPE')}", 5)
        cur.execute(
            """
            INSERT INTO item (item_id, name, type_id, description, found_time, record_time,
                              found_building_id, found_floor, location_description,
                              authority_id, current_status)
            VALUES (%(item_id)s, %(name)s, %(type_id)s, %(description)s, %(found_time)s, now(),
                    %(found_building_id)s, %(found_floor)s, %(location_description)s,
                    %(authority_id)s, 'claiming')
            RETURNING record_time
            """,
            # model_dump() 把 body 轉成 {欄位名稱: 值}，對應 SQL 中的 %(欄位名稱)s；
            # colors 另外寫入 item_colors。** 展開後再加上 item_id、authority_id
            {
                **body.model_dump(exclude={"colors"}),
                "item_id": item_id,
                "authority_id": user["user_id"],
            },
        )
        inserted = cur.fetchone()
        assert inserted is not None
        replace_colors(cur, item_id, color_ids)
        # 第一筆狀態歷程，時間與 record_time 相同
        change_status(cur, item_id, "claiming", at=inserted["record_time"])
        data = fetch_detail(cur, item_id)
    return ok(data)


@router.get("/{item_id}")
def get_item(item_id: str, user: DictRow = Depends(require_authority)) -> dict[str, Any]:
    with db.transaction() as cur:
        row = check_owner(fetch_detail_row(cur, item_id), user)
        data = build_detail(cur, row)
    return ok(data)


@router.put("/{item_id}")
def update_item(
    item_id: str, body: ItemBody, user: DictRow = Depends(require_authority)
) -> dict[str, Any]:
    """只限 claiming；不改變狀態，不寫入 item_status。"""
    with db.transaction() as cur:
        item = check_owner(lock_item(cur, item_id), user)
        require_status(item, "claiming")
        color_ids = check_references(cur, body.type_id, body.found_building_id, body.colors)
        cur.execute(
            """
            UPDATE item
            SET name = %(name)s, type_id = %(type_id)s, description = %(description)s,
                found_time = %(found_time)s, found_building_id = %(found_building_id)s,
                found_floor = %(found_floor)s, location_description = %(location_description)s
            WHERE item_id = %(item_id)s
            """,
            {**body.model_dump(exclude={"colors"}), "item_id": item_id},
        )
        replace_colors(cur, item_id, color_ids)
        data = fetch_detail(cur, item_id)
    return ok(data)


@router.post("/{item_id}/reclaim")
def reclaim_item(
    item_id: str, body: ReclaimBody, user: DictRow = Depends(require_authority)
) -> dict[str, Any]:
    """登記領回：只限 claiming，寫入 item_reclaimed 並轉為 reclaimed。

    以認領碼連結會員（claimant_user_id、claim_code，api.md 第 5 節）尚未實作，
    body 中的這兩個欄位目前被忽略，claimant_user_id 一律為 NULL。
    """
    with db.transaction() as cur:
        item = check_owner(lock_item(cur, item_id), user)
        require_status(item, "claiming")
        try:
            cur.execute(
                """
                INSERT INTO item_reclaimed (item_id, claimant_user_id, claimant_student_id,
                                            claimant_name, claimant_phone_number,
                                            claimant_id_last4, reclaimed_time)
                VALUES (%(item_id)s, NULL, %(claimant_student_id)s, %(claimant_name)s,
                        %(claimant_phone_number)s, %(claimant_id_last4)s, %(reclaimed_time)s)
                """,
                {**body.model_dump(), "item_id": item_id},
            )
        except pg_errors.UniqueViolation as exc:
            # item_reclaimed 的 PK 為 item_id：每件物品最多一筆。正常流程中 reclaimed 的物品
            # 已被上面的狀態檢查擋下；狀態與領回紀錄不一致時由 PK 擋下，整筆 rollback。
            # from exc 保留原本的 DB 錯誤，log 中看得到
            raise ApiError(409, "INVALID_ITEM_STATUS", "此物品已有領回紀錄") from exc
        change_status(cur, item_id, "reclaimed")
        data = fetch_detail(cur, item_id)
    return ok(data)


@router.post("/{item_id}/dispose")
def dispose_item(item_id: str, user: DictRow = Depends(require_authority)) -> dict[str, Any]:
    """登記處置：waiting_disposal → disposed。"""
    with db.transaction() as cur:
        item = check_owner(lock_item(cur, item_id), user)
        require_status(item, "waiting_disposal")
        change_status(cur, item_id, "disposed")
        data = fetch_detail(cur, item_id)
    return ok(data)
