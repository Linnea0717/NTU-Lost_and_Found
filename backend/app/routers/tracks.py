"""失物追蹤：api.md 第 5 節的 /api/me/tracks（只接受 Member）。

每筆追蹤只有建立它的 Member 可以查看與操作，他人的追蹤回 403。
"""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from psycopg import sql
from psycopg.rows import DictRow
from pydantic import BaseModel

from .. import db, formats
from ..auth import require_role
from ..errors import validation_error
from ..fields import DurationDays, Keyword
from ..ids import next_id
from ..pagination import PageParams, page_params
from ..responses import ok, ok_page
from ..tracks import (
    EXPIRES_AT,
    TrackStatusParam,
    check_conditions,
    check_owner,
    fetch_track,
    replace_conditions,
    require_modifiable,
    search_notifications,
    search_tracks,
)

router = APIRouter(prefix="/me/tracks", tags=["me"])

require_member = require_role("member")


class TrackBody(BaseModel):
    """建立與修改共用；空陣列代表該條件不限制。"""

    type_ids: list[str] = []
    building_ids: list[str] = []
    keywords: list[Keyword] = []
    colors: list[str] = []
    duration_days: DurationDays


@router.get("")
def list_tracks(
    status: Annotated[list[TrackStatusParam], Query()] = [],
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_member),
) -> dict[str, Any]:
    """依 created_at 新到舊；status 可多選，任一值為 all 時不限狀態。"""
    with db.transaction() as cur:
        rows, meta = search_tracks(cur, user["user_id"], status, params)
    return ok_page([formats.track(r) for r in rows], meta)


@router.post("", status_code=201)
def create_track(body: TrackBody, user: DictRow = Depends(require_member)) -> dict[str, Any]:
    with db.transaction() as cur:
        type_ids, building_ids, color_ids = check_conditions(
            cur, body.type_ids, body.building_ids, body.colors
        )
        track_id = next_id(cur, "member_track", "track_id", "TRACK", 4)
        # now() 在整個 transaction 內固定，created_at 與計算 expires_at 用的是同一個時間
        cur.execute(
            sql.SQL(
                """
                INSERT INTO member_track (track_id, user_id, created_at, expires_at, status)
                VALUES (%(track_id)s, %(user_id)s, now(), {expires_at}, 'active')
                """
            ).format(expires_at=EXPIRES_AT.format(created_at=sql.SQL("now()"))),
            {"track_id": track_id, "user_id": user["user_id"], "duration_days": body.duration_days},
        )
        replace_conditions(cur, track_id, type_ids, building_ids, body.keywords, color_ids)
        row = fetch_track(cur, track_id)
    assert row is not None
    return ok(formats.track(row))


@router.get("/{track_id}")
def get_track(track_id: str, user: DictRow = Depends(require_member)) -> dict[str, Any]:
    with db.transaction() as cur:
        check_owner(cur, track_id, user["user_id"])
        row = fetch_track(cur, track_id)
    assert row is not None
    return ok(formats.track(row))


@router.get("/{track_id}/notifications")
def list_notifications(
    track_id: str,
    params: PageParams = Depends(page_params),
    user: DictRow = Depends(require_member),
) -> dict[str, Any]:
    with db.transaction() as cur:
        check_owner(cur, track_id, user["user_id"])
        rows, meta = search_notifications(cur, track_id, params)
    return ok_page([formats.notification(r) for r in rows], meta)


@router.put("/{track_id}")
def update_track(
    track_id: str, body: TrackBody, user: DictRow = Depends(require_member)
) -> dict[str, Any]:
    """替換追蹤條件與天數；已通知的物品保留，新條件只用於之後的比對。

    expires_at 仍以原 created_at 計算；新的 expires_at 已過時回 422，整筆不寫入。
    """
    with db.transaction() as cur:
        require_modifiable(check_owner(cur, track_id, user["user_id"], lock=True))
        type_ids, building_ids, color_ids = check_conditions(
            cur, body.type_ids, body.building_ids, body.colors
        )
        cur.execute(
            sql.SQL(
                """
                UPDATE member_track SET expires_at = {expires_at}
                WHERE track_id = %(track_id)s
                RETURNING expires_at <= now() AS expired
                """
            ).format(expires_at=EXPIRES_AT.format(created_at=sql.Identifier("created_at"))),
            {"duration_days": body.duration_days, "track_id": track_id},
        )
        updated = cur.fetchone()
        assert updated is not None
        if updated["expired"]:
            # 例外讓 transaction rollback，UPDATE 不會生效
            raise validation_error("duration_days", "到期時間已過，請增加追蹤天數")
        replace_conditions(cur, track_id, type_ids, building_ids, body.keywords, color_ids)
        row = fetch_track(cur, track_id)
    assert row is not None
    return ok(formats.track(row))


class StatusBody(BaseModel):
    status: Literal["active", "paused"]


@router.put("/{track_id}/status")
def set_track_status(
    track_id: str, body: StatusBody, user: DictRow = Depends(require_member)
) -> dict[str, Any]:
    """暫停或恢復：只限 active、paused 的追蹤；設為目前的狀態時不變更，照常回傳。"""
    with db.transaction() as cur:
        require_modifiable(check_owner(cur, track_id, user["user_id"], lock=True))
        cur.execute(
            "UPDATE member_track SET status = %s WHERE track_id = %s", (body.status, track_id)
        )
        row = fetch_track(cur, track_id)
    assert row is not None
    return ok(formats.track(row))


@router.delete("/{track_id}")
def delete_track(track_id: str, user: DictRow = Depends(require_member)) -> dict[str, Any]:
    """任何狀態都可刪除。條件子表與 notification 對 member_track 的 FK 皆為 ON DELETE CASCADE，
    一併刪除。"""
    with db.transaction() as cur:
        check_owner(cur, track_id, user["user_id"], lock=True)
        cur.execute("DELETE FROM member_track WHERE track_id = %s", (track_id,))
    return ok(None)
