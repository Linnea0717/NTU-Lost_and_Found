"""寄信（backend-plan.md 第 7 節）：notify_tracks 的通知信，設定 SMTP 時寄出，未設定時只寫 log。"""

import logging
import smtplib
from email.message import EmailMessage
from typing import Any

import pytest

from backend.app import mailer
from backend.app.config import Settings
from backend.app.mailer import Mail, send_mails, track_notification_mails

ROWS: list[dict[str, Any]] = [
    {
        "email": "a@example.com",
        "user_name": "王小明",
        "track_id": "TRACK0263",
        "item_id": "ITEM1800001",
        "item_name": "黑色折疊傘",
        "found_building_name": "總圖書館",
        "authority_name": "總圖一樓服務台",
    },
    {
        "email": "b@example.com",
        "user_name": "李小華",
        "track_id": "TRACK0264",
        "item_id": "ITEM1800001",
        "item_name": "黑色折疊傘",
        "found_building_name": "總圖書館",
        "authority_name": "總圖一樓服務台",
    },
    {
        "email": "a@example.com",
        "user_name": "王小明",
        "track_id": "TRACK0265",
        "item_id": "ITEM1400002",
        "item_name": "藍色水壺",
        "found_building_name": "新生教學館",
        "authority_name": "新生教學館管理室",
    },
]


def use_settings(monkeypatch: pytest.MonkeyPatch, **smtp: Any) -> None:
    settings = Settings(database_url="postgresql://unused", _env_file=None, **smtp)
    monkeypatch.setattr(mailer, "get_settings", lambda: settings)


class FakeSMTP:
    """取代 smtplib.SMTP：記錄寄出的信；fail_to 中的收件者寄送時拋出 SMTPException。"""

    instances: list["FakeSMTP"] = []
    fail_to: set[str] = set()

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.address = (host, port)
        self.started_tls = False
        self.login_as: tuple[str, str] | None = None
        self.sent: list[EmailMessage] = []
        FakeSMTP.instances.append(self)

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *exc: object) -> None:
        pass

    def starttls(self) -> None:
        self.started_tls = True

    def login(self, user: str, password: str) -> None:
        self.login_as = (user, password)

    def send_message(self, message: EmailMessage) -> None:
        if message["To"] in FakeSMTP.fail_to:
            raise smtplib.SMTPRecipientsRefused({message["To"]: (550, b"no such user")})
        self.sent.append(message)


@pytest.fixture
def fake_smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    FakeSMTP.instances = []
    FakeSMTP.fail_to = set()
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    return FakeSMTP


def test_one_mail_per_member_listing_all_matched_items() -> None:
    mails = track_notification_mails(ROWS)

    assert [m.to for m in mails] == ["a@example.com", "b@example.com"]
    first = mails[0]
    assert "2 件" in first.subject
    assert "王小明" in first.body
    for text in ("黑色折疊傘", "ITEM1800001", "總圖書館", "總圖一樓服務台", "TRACK0263"):
        assert text in first.body
    for text in ("藍色水壺", "ITEM1400002", "TRACK0265"):
        assert text in first.body
    assert "1 件" in mails[1].subject


def test_without_smtp_only_logs(
    monkeypatch: pytest.MonkeyPatch, fake_smtp: type[FakeSMTP], caplog: pytest.LogCaptureFixture
) -> None:
    use_settings(monkeypatch, smtp_host=None)
    caplog.set_level(logging.INFO, logger=mailer.__name__)

    assert send_mails([Mail("a@example.com", "主旨", "內文")]) == 0
    assert fake_smtp.instances == []
    assert "a@example.com" in caplog.text and "內文" in caplog.text


def test_sends_with_starttls_and_login(
    monkeypatch: pytest.MonkeyPatch, fake_smtp: type[FakeSMTP]
) -> None:
    use_settings(
        monkeypatch,
        smtp_host="smtp.example.com",
        smtp_port=2525,
        smtp_user="bot@example.com",
        smtp_password="secret",
    )

    mails = track_notification_mails(ROWS)
    assert send_mails(mails) == 2

    [smtp] = fake_smtp.instances
    assert smtp.address == ("smtp.example.com", 2525)
    assert smtp.started_tls
    assert smtp.login_as == ("bot@example.com", "secret")
    assert [m["To"] for m in smtp.sent] == ["a@example.com", "b@example.com"]
    # 未設定 SMTP_FROM 時以 SMTP_USER 為寄件者
    assert smtp.sent[0]["From"] == "bot@example.com"
    assert smtp.sent[0]["Subject"] == mails[0].subject
    assert smtp.sent[0].get_content().strip() == mails[0].body.strip()


def test_failed_recipient_does_not_stop_others(
    monkeypatch: pytest.MonkeyPatch, fake_smtp: type[FakeSMTP], caplog: pytest.LogCaptureFixture
) -> None:
    use_settings(monkeypatch, smtp_host="smtp.example.com", smtp_from="noreply@example.com")
    fake_smtp.fail_to = {"a@example.com"}

    assert send_mails(track_notification_mails(ROWS)) == 1
    [smtp] = fake_smtp.instances
    assert [m["To"] for m in smtp.sent] == ["b@example.com"]
    assert smtp.login_as is None
    assert "a@example.com" in caplog.text


def test_connection_failure_is_logged_not_raised(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # 本機的 port 1 沒有服務，連線立即被拒
    use_settings(monkeypatch, smtp_host="127.0.0.1", smtp_port=1, smtp_starttls=False)

    assert send_mails([Mail("a@example.com", "主旨", "內文")]) == 0
    assert "SMTP" in caplog.text
