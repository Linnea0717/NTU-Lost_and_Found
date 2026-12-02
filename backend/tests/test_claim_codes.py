"""認領碼：HMAC(user_id, 10 分鐘時間區間) 的產生與驗證，不連資料庫。

驗證接受目前與上一個時間區間的碼，因此碼從取得起有效 10～20 分鐘。
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest

from backend.app.claim_codes import issue_claim_code, verify_claim_code
from backend.app.config import get_settings
from backend.app.timezone import TAIPEI

# 15:10:00～15:20:00 這個時間區間內的時間
WINDOW_START = datetime(2026, 12, 2, 15, 10, tzinfo=TAIPEI)
WINDOW_END = datetime(2026, 12, 2, 15, 20, tzinfo=TAIPEI)
JUST_BEFORE_END = WINDOW_END - timedelta(microseconds=1)
NEXT_WINDOW_END = WINDOW_END + timedelta(minutes=10)  # 15:10～15:20 取得的碼的 expires_at


@pytest.fixture(autouse=True)
def claim_code_secret(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("CLAIM_CODE_SECRET", "unit-test-claim-code-secret-32-bytes")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused")  # Settings 的必填欄位，不會連線
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_code_is_six_digits_and_expires_at_end_of_next_window() -> None:
    code, expires_at = issue_claim_code("USER1036", now=WINDOW_START + timedelta(minutes=3))
    assert len(code) == 6 and code.isdigit()
    assert expires_at == NEXT_WINDOW_END
    assert expires_at.isoformat() == "2026-12-02T15:30:00+08:00"


def test_same_code_within_window() -> None:
    first, _ = issue_claim_code("USER1036", now=WINDOW_START)
    last, _ = issue_claim_code("USER1036", now=JUST_BEFORE_END)
    assert first == last


def test_new_code_from_start_of_next_window() -> None:
    code, expires_at = issue_claim_code("USER1036", now=JUST_BEFORE_END)
    next_code, next_expires_at = issue_claim_code("USER1036", now=WINDOW_END)
    assert next_code != code
    assert next_expires_at == expires_at + timedelta(minutes=10)


def test_code_stays_valid_through_next_window() -> None:
    """15:10～15:20 取得的碼，到 15:30（expires_at）前都有效：至少 10 分鐘，最多 20 分鐘。"""
    code, expires_at = issue_claim_code("USER1036", now=JUST_BEFORE_END)
    assert verify_claim_code("USER1036", code, now=WINDOW_START)
    assert verify_claim_code("USER1036", code, now=WINDOW_END)
    assert verify_claim_code("USER1036", code, now=expires_at - timedelta(microseconds=1))
    assert not verify_claim_code("USER1036", code, now=expires_at)


def test_code_from_future_window_is_rejected() -> None:
    code, _ = issue_claim_code("USER1036", now=WINDOW_END)
    assert not verify_claim_code("USER1036", code, now=JUST_BEFORE_END)


def test_code_of_another_user_is_rejected() -> None:
    code, _ = issue_claim_code("USER1036", now=WINDOW_START)
    assert issue_claim_code("USER1037", now=WINDOW_START)[0] != code
    assert not verify_claim_code("USER1037", code, now=WINDOW_START)
    assert not verify_claim_code("USER0049", code, now=WINDOW_START)


def test_code_signed_with_another_secret_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    code, _ = issue_claim_code("USER1036", now=WINDOW_START)
    monkeypatch.setenv("CLAIM_CODE_SECRET", "another-claim-code-secret-32-bytes!")
    get_settings.cache_clear()
    assert not verify_claim_code("USER1036", code, now=WINDOW_START)


@pytest.mark.parametrize("code", ["", "12345", "1234567", "abcdef", " 12345"])
def test_malformed_code_is_rejected(code: str) -> None:
    assert not verify_claim_code("USER1036", code, now=WINDOW_START)


def test_timezone_of_now_does_not_matter() -> None:
    utc_now = WINDOW_START.astimezone(UTC)
    assert issue_claim_code("USER1036", now=utc_now) == issue_claim_code(
        "USER1036", now=WINDOW_START
    )
