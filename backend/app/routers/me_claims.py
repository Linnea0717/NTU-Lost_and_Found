"""認領碼與找回紀錄：api.md 第 5 節的 /api/me/claim-code、/api/me/reclaimed（只接受 Member）。"""

from typing import Any

from fastapi import APIRouter, Depends
from psycopg import sql
from psycopg.rows import DictRow

from .. import db, formats
from ..auth import require_role
from ..claim_codes import issue_claim_code
from ..item_search import ITEM_FROM, SUMMARY_COLUMNS
from ..pagination import PageParams, fetch_page, page_params
from ..responses import ok, ok_page

router = APIRouter(prefix="/me", tags=["me"])

require_member = require_role("member")


@router.post("/claim-code")
def get_claim_code(user: DictRow = Depends(require_member)) -> dict[str, Any]:
    """臨櫃認領時出示；不寫入資料庫，同一 10 分鐘區間內重複呼叫得到相同的碼。"""
    code, expires_at = issue_claim_code(user["user_id"])
    return ok({"user_id": user["user_id"], "claim_code": code, "expires_at": expires_at})


@router.get("/reclaimed")
def list_my_reclaimed(
    params: PageParams = Depends(page_params), user: DictRow = Depends(require_member)
) -> dict[str, Any]:
    """以認領碼連結到自己的領回紀錄，依 reclaimed_time 新到舊；不含領回者的個人資料。"""
    with db.transaction() as cur:
        rows, meta = fetch_page(
            cur,
            sql.SQL("{columns}, r.reclaimed_time").format(columns=SUMMARY_COLUMNS),
            ITEM_FROM
            + sql.SQL(
                "JOIN item_reclaimed AS r ON r.item_id = i.item_id WHERE r.claimant_user_id = %s"
            ),
            [user["user_id"]],
            sql.SQL("r.reclaimed_time DESC, i.item_id DESC"),
            params,
        )
    return ok_page([formats.my_reclaimed(r) for r in rows], meta)
