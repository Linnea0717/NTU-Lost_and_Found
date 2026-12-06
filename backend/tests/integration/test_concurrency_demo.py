"""併行預約展示腳本（backend/scripts/concurrency_demo.py）。

腳本平常對執行中的後端送 HTTP 請求；這裡改傳入 TestClient（同為 httpx.Client），
連到整合測試的資料庫，確認各情境的結果與資料清理。
"""

from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.db import POOL_SIZE
from backend.scripts import concurrency_demo as demo

from .conftest import get_test_database_url

# 多於連線池大小：部分請求在後端等待連線，其餘在 DB 等待 row lock
BUYERS = POOL_SIZE + 2


@pytest.fixture(scope="module")
def db_url(client: TestClient) -> str:
    url = get_test_database_url()
    assert url
    return url


@pytest.fixture(scope="module")
def members(client: TestClient) -> list[demo.Headers]:
    """各 Member 的 Authorization header；模組內共用，只登入一次。"""
    return demo.demo_members(client, BUYERS)


def item_exists(test_db: psycopg.Connection[Any], item_id: str) -> bool:
    row = test_db.execute("SELECT EXISTS (SELECT 1 FROM item WHERE item_id = %s)", (item_id,))
    found = row.fetchone()
    assert found is not None
    exists: bool = found[0]
    return exists


def assert_one_winner(result: demo.ScenarioResult, requests: int) -> None:
    """逐項檢查（失敗時看得出是哪一項），與 result.passed 的條件相同。"""
    for race in result.races:
        assert race.requests == requests
        assert race.created == 1
        assert race.conflicts == requests - 1
        assert race.unexpected == []
        # 每一輪結束時 DB 中恰好一筆有效交易，即該輪成功的那一筆
        assert race.active_sales == [race.winner_sale_id]
        # 請求確實同時送出：連線池內的連線全部停在 row lock
        assert race.lock_waiters == min(requests, POOL_SIZE)
    assert result.item_status == "pending_payment"
    assert result.passed


def test_same_session_only_one_buyer_wins(
    client: TestClient, db_url: str, members: list[demo.Headers], test_db: psycopg.Connection[Any]
) -> None:
    result = demo.same_session(client, db_url, members)

    assert_one_winner(result, BUYERS)
    assert not item_exists(test_db, result.item_id)  # 執行後清除測試資料


def test_two_sessions_only_one_buyer_wins(
    client: TestClient, db_url: str, members: list[demo.Headers], test_db: psycopg.Connection[Any]
) -> None:
    result = demo.two_sessions(client, db_url, members)

    assert_one_winner(result, BUYERS)
    assert len(result.session_ids) == 2
    assert not item_exists(test_db, result.item_id)


def test_cancel_then_race_again(
    client: TestClient, db_url: str, members: list[demo.Headers], test_db: psycopg.Connection[Any]
) -> None:
    result = demo.cancel_then_retry(client, db_url, members)

    assert len(result.races) == 2  # 取消前後各搶一次
    assert_one_winner(result, BUYERS)
    assert result.cancelled_sales == 1
    assert not item_exists(test_db, result.item_id)


def test_scenarios_can_run_repeatedly(client: TestClient, db_url: str) -> None:
    """Member 帳號已存在時改為登入，再執行一次結果相同。"""
    members = demo.demo_members(client, BUYERS)
    assert demo.same_session(client, db_url, members).passed
    assert demo.same_session(client, db_url, members).passed


def test_reservation_without_row_lock_is_blocked_by_unique_index(
    db_url: str, test_db: psycopg.Connection[Any]
) -> None:
    """沒有 row lock 時第二人也通過狀態檢查（race condition），由 partial unique index 擋下。"""
    result = demo.control_race(db_url, lock=False)

    assert not result.second_waited
    assert result.second_outcome == "blocked_by_index"
    assert result.active_sales == 1
    assert not item_exists(test_db, result.item_id)


def test_reservation_with_row_lock_rejects_second_buyer(
    db_url: str, test_db: psycopg.Connection[Any]
) -> None:
    result = demo.control_race(db_url, lock=True)

    assert result.active_sales == 1
    assert result.second_outcome == "rejected"
    assert result.second_waited  # 第二個 transaction 在 FOR UPDATE 等到第一個 commit
    assert not item_exists(test_db, result.item_id)
