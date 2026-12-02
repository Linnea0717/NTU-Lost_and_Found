"""排程手動觸發：api.md 8.4 的 POST /api/admin/jobs/{job_name}/run（只接受 role = admin）。"""

from typing import Any

from fastapi import APIRouter, Depends
from psycopg.rows import DictRow
from pydantic import BaseModel

from ..auth import require_role
from ..config import get_settings
from ..errors import ApiError, validation_error
from ..jobs import JOBS, run_job
from ..responses import ok
from ..timezone import TaipeiDatetime

router = APIRouter(prefix="/admin/jobs", tags=["admin"])

require_admin = require_role("admin")


class RunJobRequest(BaseModel):
    # 假設的目前時間，只在 APP_ENV=local 接受；不含時區時視為臺北時間
    now: TaipeiDatetime | None = None


@router.post("/{job_name}/run")
def run_job_now(
    job_name: str,
    body: RunJobRequest | None = None,
    user: DictRow = Depends(require_admin),
) -> dict[str, Any]:
    """立即執行一次排程，回傳 { job_name, affected }；同一 job 正在執行時等它結束後再執行。"""
    if job_name not in JOBS:
        raise ApiError(404, "NOT_FOUND", "找不到此排程")
    now = body.now if body is not None else None
    if now is not None and get_settings().app_env != "local":
        raise validation_error("now", "只有本機環境可以指定目前時間")
    return ok({"job_name": job_name, "affected": run_job(job_name, now)})
