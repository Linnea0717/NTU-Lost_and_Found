"""認領碼（api.md 第 5 節）：會員臨櫃領回時出示，讓領回紀錄連結到自己的帳號。

認領碼 = HMAC-SHA256(CLAIM_CODE_SECRET, "user_id:時間區間編號") 取 6 位數字，不寫入資料庫。
時間區間為 10 分鐘，以 Unix 時間對齊（臺北時間的 :00、:10、…、:50 開始）；
同一區間內重複產生得到相同的碼。驗證接受目前與上一個區間的碼，因此碼到下一個區間結束
（expires_at）前都有效，從取得起算有 10～20 分鐘。

不能從取得時間起算整整 10 分鐘：那需要記下第一次取得的時間（寫入資料庫），或把時間編進碼中
（6 位數放不下時間加簽章），且之後重複呼叫也無從得知第一次的時間以回傳相同的碼。
"""

import hashlib
import hmac
from datetime import datetime

from psycopg import Cursor
from psycopg.rows import DictRow

from .config import get_settings
from .errors import ApiError
from .timezone import TAIPEI

WINDOW_SECONDS = 600  # 10 分鐘
VALID_WINDOWS = 2  # 碼在所屬區間與下一個區間內有效
CODE_DIGITS = 6


def _secret() -> bytes:
    secret = get_settings().claim_code_secret
    if not secret:
        raise RuntimeError("CLAIM_CODE_SECRET 未設定")
    return secret.encode()


def _window(now: datetime) -> int:
    """now 所在時間區間的編號；與 now 的時區無關。"""
    return int(now.timestamp()) // WINDOW_SECONDS


def _code(user_id: str, window: int) -> str:
    digest = hmac.new(_secret(), f"{user_id}:{window}".encode(), hashlib.sha256).digest()
    # 取前 8 bytes 轉成整數後取末 6 位，不足 6 位時前面補 0
    number = int.from_bytes(digest[:8], "big") % 10**CODE_DIGITS
    return f"{number:0{CODE_DIGITS}d}"


def issue_claim_code(user_id: str, now: datetime | None = None) -> tuple[str, datetime]:
    """回傳 (claim_code, expires_at)；expires_at 為下一個時間區間的結束時間（臺北時間）。"""
    window = _window(now or datetime.now(TAIPEI))
    expires_at = datetime.fromtimestamp((window + VALID_WINDOWS) * WINDOW_SECONDS, TAIPEI)
    return _code(user_id, window), expires_at


def verify_claim_code(user_id: str, code: str, now: datetime | None = None) -> bool:
    """code 是否為 user_id 在 now 所在或上一個時間區間的認領碼；過期或其他會員的碼都不符。"""
    current = _window(now or datetime.now(TAIPEI))
    # compare_digest 的比較時間與內容無關，不會從回應時間洩漏碼的前幾位；
    # 先比對完所有區間再判斷，回應時間也不因符合哪個區間而不同
    matches = [
        hmac.compare_digest(code.encode(), _code(user_id, window).encode())
        for window in range(current - VALID_WINDOWS + 1, current + 1)
    ]
    return any(matches)


def check_claimant(cur: Cursor[DictRow], user_id: str, code: str) -> None:
    """登記領回時驗證認領碼（api.md 7.1）：碼須符合，且 user_id 為使用中的 Member。

    取得認領碼後才刪除帳號的會員，碼雖符合也不連結。任一不符回 422 CLAIM_CODE_INVALID，
    呼叫端的 transaction 因例外 rollback，整筆領回不寫入。
    """
    if verify_claim_code(user_id, code):
        cur.execute(
            """
            SELECT 1 FROM users
            WHERE user_id = %s AND role = 'member' AND status = 'active'
            """,
            (user_id,),
        )
        if cur.fetchone() is not None:
            return
    raise ApiError(422, "CLAIM_CODE_INVALID", "認領碼不符或已過期")
