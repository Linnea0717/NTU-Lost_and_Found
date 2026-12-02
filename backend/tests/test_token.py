"""登入 token：簽發、期限與驗證，不連資料庫。"""

from collections.abc import Iterator
from datetime import datetime, timedelta

import pytest

from backend.app.auth import issue_token, user_id_from_token
from backend.app.config import get_settings
from backend.app.errors import ApiError
from backend.app.timezone import TAIPEI


@pytest.fixture(autouse=True)
def jwt_secret(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret-at-least-32-bytes")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused")  # Settings 的必填欄位，不會連線
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_token_carries_user_id_and_expires_after_seven_days() -> None:
    now = datetime(2026, 12, 2, 10, 30, 15, 123456, tzinfo=TAIPEI)
    token, expires_at = issue_token("USER1036", now=now)

    assert expires_at.isoformat() == "2026-12-09T10:30:15+08:00"
    assert user_id_from_token(token) == "USER1036"


def test_expired_token_is_rejected() -> None:
    token, _ = issue_token("USER1036", now=datetime.now(TAIPEI) - timedelta(days=8))
    with pytest.raises(ApiError) as exc:
        user_id_from_token(token)
    assert exc.value.status == 401
    assert exc.value.message == "登入已過期，請重新登入"


def test_token_signed_with_another_secret_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    token, _ = issue_token("USER1036")
    monkeypatch.setenv("JWT_SECRET", "another-secret-also-at-least-32-bytes")
    get_settings.cache_clear()
    with pytest.raises(ApiError) as exc:
        user_id_from_token(token)
    assert exc.value.status == 401
