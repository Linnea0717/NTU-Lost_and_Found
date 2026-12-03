"""MongoDB user_event（docs/nosql.md）：欄位轉換（關鍵字正規化、device 判定、session_key 驗證）與寫入失敗的處理。"""

import json
import logging
import time

import pytest

from backend.app import events
from backend.app.config import REPO_ROOT, Settings
from backend.app.events import device_from_user_agent, normalize_keyword, session_key_from_header


@pytest.mark.parametrize(
    ("keyword", "expected"),
    [
        ("  ＡｉｒＰｏｄｓ　Pro  ", "airpods pro"),  # 全形轉半形、去頭尾空白、轉小寫
        ("黑色   折疊\t傘", "黑色 折疊 傘"),  # 合併連續空白
        ("雨傘", "雨傘"),
        (None, None),
    ],
)
def test_normalize_keyword(keyword: str | None, expected: str | None) -> None:
    assert normalize_keyword(keyword) == expected


IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15"
    " (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
)
ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
)
ANDROID_TABLET = (
    "Mozilla/5.0 (Linux; Android 13; SM-X710) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
WINDOWS_CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    " (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
MAC_SAFARI = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15"
    " (KHTML, like Gecko) Version/17.5 Safari/605.1.15"
)


@pytest.mark.parametrize(
    ("user_agent", "expected"),
    [
        (IPHONE, "mobile"),
        (ANDROID, "mobile"),
        (ANDROID_TABLET, "mobile"),  # 既有資料只有 mobile、desktop，平板歸為 mobile
        (WINDOWS_CHROME, "desktop"),
        (MAC_SAFARI, "desktop"),
        ("testclient", "desktop"),
        (None, "desktop"),
    ],
)
def test_device_from_user_agent(user_agent: str | None, expected: str) -> None:
    assert device_from_user_agent(user_agent) == expected


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("9f8e7d6c5b4a", "9f8e7d6c5b4a"),
        ("9F8E7D6C5B4A", "9f8e7d6c5b4a"),  # 既有資料全為小寫
        (" 9f8e7d6c5b4a ", "9f8e7d6c5b4a"),
        ("9f8e7d6c5b4", None),  # 11 碼
        ("9f8e7d6c5b4a0", None),  # 13 碼
        ("9f8e7d6c5b4g", None),  # 非 hex
        ("", None),
        (None, None),
    ],
)
def test_session_key_from_header(header: str | None, expected: str | None) -> None:
    assert session_key_from_header(header) == expected


def test_normalize_keyword_matches_imported_events() -> None:
    """與 DB 組產生的既有資料使用同一套規則，否則熱門關鍵字統計會對不上。"""
    pairs = set()
    with (REPO_ROOT / "data" / "user_events.jsonl").open(encoding="utf-8") as f:
        for line in f:
            payload = json.loads(line)["payload"]
            if payload.get("keyword") is not None:
                pairs.add((payload["keyword"], payload["keyword_norm"]))
    assert pairs
    mismatched = [(k, n) for k, n in pairs if normalize_keyword(k) != n]
    assert mismatched == []


def use_mongodb_uri(monkeypatch: pytest.MonkeyPatch, uri: str | None) -> None:
    settings = Settings(database_url="postgresql://unused", _env_file=None, mongodb_uri=uri)
    monkeypatch.setattr(events, "get_settings", lambda: settings)


def test_write_event_without_mongodb_uri_does_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    use_mongodb_uri(monkeypatch, None)
    assert events.get_collection() is None
    events.write_event({"event_type": "search"})


def test_unreachable_mongodb_only_logs_after_short_timeout(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """真的 MongoClient 連到沒有服務的 port：逾時後只寫 log，不拋出例外（pymongo 預設要等 30 秒）。"""
    use_mongodb_uri(monkeypatch, "mongodb://127.0.0.1:9")
    monkeypatch.setattr(events, "TIMEOUT_MS", 200)
    events.close_client()
    try:
        started = time.monotonic()
        with caplog.at_level(logging.WARNING, logger="backend.app.events"):
            events.write_event({"event_type": "search"})
        assert time.monotonic() - started < 5
        assert [r.getMessage().split("：")[0] for r in caplog.records] == [
            "寫入 user_event 失敗（search）"
        ]
    finally:
        events.close_client()
