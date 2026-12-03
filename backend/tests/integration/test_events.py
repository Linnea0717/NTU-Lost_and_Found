"""MongoDB 行為紀錄（api.md 第 4 節「NoSQL 行為紀錄」、docs/nosql.md）。

MongoDB 以假的 collection 取代：只核對後端交給 insert_one 的文件。
"""

import logging
from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app import events

from .test_auth import bearer, login_seed_user, register

SESSION_KEY = "9f8e7d6c5b4a"
IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15"
    " (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
)


class FakeCollection:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    def insert_one(self, doc: dict[str, Any]) -> None:
        self.docs.append(doc)


@pytest.fixture
def recorded(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """本測試期間寫入 user_event 的文件。"""
    fake = FakeCollection()
    monkeypatch.setattr(events, "get_collection", lambda: fake)
    return fake.docs


def assert_recent_utc(ts: datetime, before: datetime) -> None:
    assert ts.tzinfo is not None and ts.utcoffset() == UTC.utcoffset(None)
    assert before <= ts <= datetime.now(UTC)


def test_search_records_keyword_filters_and_result_count(
    client: TestClient, recorded: list[dict[str, Any]]
) -> None:
    member = register(client)
    before = datetime.now(UTC)
    res = client.get(
        "/api/items",
        params={
            "q": "  ＵＳＢ  充電線 ",
            "type_id": ["TYPE12", "TYPE18"],
            "building_id": "BD014",
            "color": ["黑色", "白色"],
            "found_from": "2026-04-18",
            "found_to": "2026-11-30",
            "status": "claiming",
            "page": 2,
        },
        headers={**bearer(member["token"]), "X-Session-Key": SESSION_KEY, "User-Agent": IPHONE},
    )
    assert res.status_code == 200

    assert len(recorded) == 1
    doc = recorded[0]
    assert_recent_utc(doc.pop("ts"), before)
    assert doc == {
        "event_type": "search",
        "user_id": member["user"]["user_id"],
        "session_key": SESSION_KEY,
        "device": "mobile",
        "payload": {
            "keyword": "ＵＳＢ  充電線",  # 去頭尾空白後的輸入
            "keyword_norm": "usb 充電線",
            "filters": {
                "type_ids": ["TYPE12", "TYPE18"],
                "building_ids": ["BD014"],
                "colors": ["黑色", "白色"],
                "found_date_from": "2026-04-18",
                "found_date_to": "2026-11-30",
            },
            "result_count": res.json()["meta"]["total"],
        },
    }


def test_result_count_is_the_total_across_pages(
    client: TestClient, recorded: list[dict[str, Any]]
) -> None:
    # 「雨傘」共 432 件（test_items.py），第 3 頁只回傳其中一部分
    client.get("/api/items", params={"q": "雨傘", "status": "all", "page": 3})
    assert recorded[0]["payload"]["result_count"] == 432


def test_guest_search_has_null_user_and_desktop_by_default(
    client: TestClient, recorded: list[dict[str, Any]]
) -> None:
    # 只帶狀態（前端篩選器的預設 claiming）也算篩選條件；status 不在 filters 格式中
    client.get("/api/items", params={"status": "claiming"}, headers={"X-Session-Key": "bad"})
    assert len(recorded) == 1
    doc = recorded[0]
    assert (doc["user_id"], doc["session_key"], doc["device"]) == (None, None, "desktop")
    assert doc["payload"]["keyword"] is None
    assert doc["payload"]["keyword_norm"] is None
    assert doc["payload"]["filters"] == {
        "type_ids": [],
        "building_ids": [],
        "colors": [],
        "found_date_from": None,
        "found_date_to": None,
    }


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"sort": "found_time_desc", "page": 2, "page_size": 50},
        {"status": "all", "q": "  "},  # all 與空白的值視為未指定
    ],
)
def test_list_without_conditions_is_not_recorded(
    client: TestClient, recorded: list[dict[str, Any]], params: dict[str, Any]
) -> None:
    assert client.get("/api/items", params=params).status_code == 200
    assert recorded == []


# SESSION49001（16_selling_session.csv）：2026-11-06 00:00 至 2026-12-06 23:59:59，臺北時間
SEED_SESSION_START = datetime(2026, 11, 5, 16, 0, tzinfo=UTC)
SEED_SESSION_END = datetime(2026, 12, 6, 15, 59, 59, tzinfo=UTC)


def test_view_listing_records_snapshot(client: TestClient, recorded: list[dict[str, Any]]) -> None:
    member = register(client)
    before = datetime.now(UTC)
    res = client.get(
        "/api/sessions/SESSION49001/items/ITEM1201291",
        headers={**bearer(member["token"]), "X-Session-Key": SESSION_KEY, "User-Agent": IPHONE},
    )
    assert res.status_code == 200

    assert len(recorded) == 1
    doc = recorded[0]
    ts = doc.pop("ts")
    assert_recent_utc(ts, before)
    payload = doc.pop("payload")
    seconds_to_start = payload.pop("seconds_to_start")
    assert isinstance(seconds_to_start, int)
    assert abs(seconds_to_start - (SEED_SESSION_START - ts).total_seconds()) < 1
    assert payload.pop("session_live") == (SEED_SESSION_START <= ts < SEED_SESSION_END)
    assert doc == {
        "event_type": "view_listing",
        "user_id": member["user"]["user_id"],
        "session_key": SESSION_KEY,
        "device": "mobile",
    }
    assert payload == {
        "item_id": "ITEM1201291",
        "sell_session_id": "SESSION49001",
        "type_id": "TYPE12",
        "type_name": "3C相關",
        "price": 200,
        "already_reserved": False,
    }


def test_view_listing_marks_reserved_item(
    client: TestClient, recorded: list[dict[str, Any]]
) -> None:
    # ITEM1900442 在 SESSION49001 有 pending_payment 的 SALE49001
    client.get("/api/sessions/SESSION49001/items/ITEM1900442")
    assert recorded[0]["user_id"] is None
    assert recorded[0]["payload"]["already_reserved"] is True


def test_other_pages_are_not_recorded(
    client: TestClient, test_db: psycopg.Connection[Any], recorded: list[dict[str, Any]]
) -> None:
    authority = bearer(login_seed_user(client, test_db, "USER0049"))
    for path, params, headers in [
        ("/api/items/ITEM1201291", {}, {}),  # 遺失物詳情
        ("/api/sessions/SESSION49001/items/ITEM9999999", {}, {}),  # 404 不記錄
        ("/api/sessions/SESSION49001", {}, {}),
        ("/api/authority/items", {"q": "雨傘"}, authority),
        ("/api/authority/sessions/SESSION49001/items/ITEM1201291", {}, authority),
    ]:
        res = client.get(path, params=params, headers={**headers, "X-Session-Key": SESSION_KEY})
        assert res.status_code in (200, 404), (path, res.json())
    assert recorded == []


class BrokenCollection:
    def insert_one(self, doc: dict[str, Any]) -> None:
        raise ConnectionError("No servers found yet")


def test_api_responds_normally_when_mongodb_fails(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(events, "get_collection", lambda: BrokenCollection())
    with caplog.at_level(logging.WARNING, logger="backend.app.events"):
        search = client.get("/api/items", params={"q": "雨傘"})
        listing = client.get("/api/sessions/SESSION49001/items/ITEM1201291")
    assert search.status_code == 200 and search.json()["meta"]["total"] == 432
    assert listing.status_code == 200
    assert [r.getMessage() for r in caplog.records] == [
        "寫入 user_event 失敗（search）：No servers found yet",
        "寫入 user_event 失敗（view_listing）：No servers found yet",
    ]
