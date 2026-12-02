"""排程手動觸發（api.md 8.4）與販售排程 start_sessions、end_sessions、expire_sales（第 9 節）。

排程處理整個資料庫，不只測試建立的資料。為了不改到匯入資料（例如付款期限已過的 SALE49001，
test_sessions.py 仍依賴它是 pending_payment），除了第一個測試，其餘都以 now 指定假設的時間 AT
（早於匯入資料的所有場次與交易），場次與交易的時間也相對 AT 設定。
"""

import itertools
import threading
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app import db
from backend.app.config import get_settings
from backend.app.item_status import change_status
from backend.app.timezone import TAIPEI

from .conftest import get_test_database_url
from .test_auth import ADMIN_ID, bearer, login_seed_user
from .test_authority_sessions import (
    DIRECT_SESSION_IDS,
    OWNER_ID,
    Created,
    assert_error,
    current_status,
    history,
    insert_session,
)
from .test_sales import new_member, selling_item, wait_for_lock_waiters

AT = datetime(2026, 11, 1, 12, 0, tzinfo=TAIPEI)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)

SALE_IDS = (f"SALE{n}" for n in itertools.count(70001))


@pytest.fixture(scope="module")
def admin(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, ADMIN_ID))


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def created(test_db: psycopg.Connection[Any]) -> Iterator[Created]:
    data = Created()
    yield data
    test_db.execute("DELETE FROM sales WHERE item_id = ANY(%s)", (data.items,))
    test_db.execute("DELETE FROM selling_session WHERE session_id = ANY(%s)", (data.sessions,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (data.items,))


def post_run(
    client: TestClient, headers: dict[str, str], job_name: str, now: datetime | None = AT
) -> Any:
    body = None if now is None else {"now": now.isoformat()}
    return client.post(f"/api/admin/jobs/{job_name}/run", headers=headers, json=body)


def run_job(client: TestClient, admin: dict[str, str], job_name: str) -> int:
    """以 AT 執行 job，回傳 affected。"""
    res = post_run(client, admin, job_name)
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert data["job_name"] == job_name
    affected: int = data["affected"]
    return affected


def session_around_at(
    test_db: psycopg.Connection[Any], created: Created, start: timedelta, end: timedelta
) -> str:
    """場次時間為 AT + start ～ AT + end。"""
    session_id = next(DIRECT_SESSION_IDS)
    test_db.execute(
        "INSERT INTO selling_session (session_id, authority_id, start_time, end_time)"
        " VALUES (%s, %s, %s, %s)",
        (session_id, OWNER_ID, AT + start, AT + end),
    )
    created.sessions.append(session_id)
    return session_id


def insert_pending_sale(
    test_db: psycopg.Connection[Any], item_id: str, session_id: str, ordered_before_at: timedelta
) -> str:
    """直接寫入 pending_payment 交易，order_time 為 AT - ordered_before_at。"""
    buyer_id = test_db.execute(
        "SELECT user_id FROM users WHERE role = 'member' AND status = 'active' LIMIT 1"
    ).fetchone()
    assert buyer_id is not None
    sale_id = next(SALE_IDS)
    test_db.execute(
        "INSERT INTO sales (sale_id, item_id, session_id, buyer_user_id, order_time, status)"
        " VALUES (%s, %s, %s, %s, %s, 'pending_payment')",
        (sale_id, item_id, session_id, buyer_id[0], AT - ordered_before_at),
    )
    return sale_id


def sale_status(test_db: psycopg.Connection[Any], sale_id: str) -> str:
    row = test_db.execute("SELECT status FROM sales WHERE sale_id = %s", (sale_id,)).fetchone()
    assert row is not None
    status: str = row[0]
    return status


def histories(test_db: psycopg.Connection[Any], *item_ids: str) -> dict[str, list[str]]:
    return {item_id: history(test_db, item_id) for item_id in item_ids}


def added_history(
    test_db: psycopg.Connection[Any], before: dict[str, list[str]], item_id: str
) -> list[str]:
    """job 執行後新增的歷程。AT 早於物品建立的時間，歷程記在既有歷程之後（change_status）。"""
    after = history(test_db, item_id)
    assert after[: len(before[item_id])] == before[item_id]
    return after[len(before[item_id]) :]


def history_count(test_db: psycopg.Connection[Any]) -> int:
    row = test_db.execute("SELECT COUNT(*) FROM item_status").fetchone()
    assert row is not None
    count: int = row[0]
    return count


def assert_idempotent(
    client: TestClient, admin: dict[str, str], test_db: psycopg.Connection[Any], job_name: str
) -> None:
    """同一時間再執行一次：沒有任何變更，也不新增 item_status。"""
    before = history_count(test_db)
    assert run_job(client, admin, job_name) == 0
    assert history_count(test_db) == before


# ---------- 手動觸發 ----------


def test_run_without_now_uses_current_time(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    """不帶 now 時以現在時間執行。須是模組的第一個測試：之後的測試留下的資料以 AT 為準。"""
    started = insert_session(test_db, created, "-1 hour", "5 hours")
    item_id = selling_item(client, owner, created, test_db, started, status="pending_sale")

    res = client.post("/api/admin/jobs/start_sessions/run", headers=admin)
    assert res.status_code == 200, res.json()
    assert res.json()["data"] == {"job_name": "start_sessions", "affected": 1}
    assert current_status(test_db, item_id) == "selling"


def test_requires_admin_and_known_job(
    client: TestClient, admin: dict[str, str], owner: dict[str, str]
) -> None:
    _, member = new_member(client)
    assert_error(post_run(client, {}, "expire_sales"), 401, "UNAUTHORIZED")
    assert_error(post_run(client, member, "expire_sales"), 403, "FORBIDDEN")
    assert_error(post_run(client, owner, "expire_sales"), 403, "FORBIDDEN")
    assert_error(post_run(client, admin, "no_such_job"), 404, "NOT_FOUND")


def test_now_is_rejected_outside_local(
    client: TestClient, admin: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "app_env", "production")
    res = post_run(client, admin, "expire_sales")
    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == ["now"]


def test_now_must_be_a_datetime(client: TestClient, admin: dict[str, str]) -> None:
    res = client.post(
        "/api/admin/jobs/expire_sales/run", headers=admin, json={"now": "next tuesday"}
    )
    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == ["now"]


# ---------- start_sessions ----------


def test_start_sessions_moves_items_of_started_sessions_to_selling(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    started = session_around_at(test_db, created, -HOUR, 5 * HOUR)
    upcoming = session_around_at(test_db, created, HOUR, 5 * HOUR)
    starting = selling_item(client, owner, created, test_db, started, status="pending_sale")
    waiting = selling_item(client, owner, created, test_db, upcoming, status="pending_sale")

    before = histories(test_db, starting, waiting)
    assert run_job(client, admin, "start_sessions") == 1
    assert current_status(test_db, starting) == "selling"
    assert added_history(test_db, before, starting) == ["selling"]
    assert current_status(test_db, waiting) == "pending_sale"
    assert added_history(test_db, before, waiting) == []

    assert_idempotent(client, admin, test_db, "start_sessions")


# ---------- end_sessions ----------


def test_end_sessions_rederives_items_without_active_sale(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    ended = session_around_at(test_db, created, -5 * HOUR, -HOUR)
    ongoing = session_around_at(test_db, created, -HOUR, 5 * HOUR)
    upcoming = session_around_at(test_db, created, DAY, DAY + 5 * HOUR)

    overdue = selling_item(client, owner, created, test_db, ended)
    expired_keep = selling_item(client, owner, created, test_db, ended)
    # 保存期限（record_time + 180 天）在 AT 之前
    test_db.execute(
        "UPDATE item SET record_time = %s, found_time = %s WHERE item_id = %s",
        (AT - 200 * DAY, AT - 201 * DAY, expired_keep),
    )
    still_selling = selling_item(client, owner, created, test_db, ended, ongoing)
    still_upcoming = selling_item(
        client, owner, created, test_db, ended, upcoming, status="pending_sale"
    )
    reserved = selling_item(client, owner, created, test_db, ended, status="pending_payment")
    sale_id = insert_pending_sale(test_db, reserved, ended, 2 * HOUR)

    before = histories(test_db, overdue, expired_keep, still_selling, still_upcoming, reserved)
    assert run_job(client, admin, "end_sessions") == 2
    assert current_status(test_db, overdue) == "overdue_pending"
    assert current_status(test_db, expired_keep) == "waiting_disposal"
    assert current_status(test_db, still_selling) == "selling"
    assert current_status(test_db, still_upcoming) == "pending_sale"
    assert current_status(test_db, reserved) == "pending_payment"
    assert sale_status(test_db, sale_id) == "pending_payment"
    assert added_history(test_db, before, overdue) == ["overdue_pending"]
    assert added_history(test_db, before, expired_keep) == ["waiting_disposal"]
    for item_id in (still_selling, still_upcoming, reserved):
        assert added_history(test_db, before, item_id) == []

    assert_idempotent(client, admin, test_db, "end_sessions")


def test_rerun_with_same_now_after_another_change(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    """以同一個 now 再次執行前，物品被其他操作改過狀態：job 再次變更時，歷程記在最後一筆之後，
    不與上一次 job 寫入的歷程撞 PK (item_id, last_update_time)。"""
    ended = session_around_at(test_db, created, -5 * HOUR, -HOUR)
    item_id = selling_item(client, owner, created, test_db, ended)

    assert run_job(client, admin, "end_sessions") == 1
    with db.transaction() as cur:
        change_status(cur, item_id, "selling")
    assert run_job(client, admin, "end_sessions") == 1

    assert history(test_db, item_id)[-3:] == ["overdue_pending", "selling", "overdue_pending"]
    assert current_status(test_db, item_id) == "overdue_pending"


# ---------- expire_sales ----------


def test_expire_sales_expires_overdue_payments_and_rederives_items(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    ongoing = session_around_at(test_db, created, -HOUR, 5 * HOUR)
    ended = session_around_at(test_db, created, -10 * DAY, -9 * DAY)

    back_on_sale = selling_item(client, owner, created, test_db, ongoing, status="pending_payment")
    back_on_sale_sale = insert_pending_sale(test_db, back_on_sale, ongoing, 7 * DAY)
    overdue = selling_item(client, owner, created, test_db, ended, status="pending_payment")
    overdue_sale = insert_pending_sale(test_db, overdue, ended, 8 * DAY)
    in_time = selling_item(client, owner, created, test_db, ongoing, status="pending_payment")
    in_time_sale = insert_pending_sale(test_db, in_time, ongoing, 7 * DAY - timedelta(minutes=1))

    before = histories(test_db, back_on_sale, overdue, in_time)
    assert run_job(client, admin, "expire_sales") == 2
    assert sale_status(test_db, back_on_sale_sale) == "expired"
    assert current_status(test_db, back_on_sale) == "selling"
    assert added_history(test_db, before, back_on_sale) == ["selling"]
    assert added_history(test_db, before, overdue) == ["overdue_pending"]
    assert added_history(test_db, before, in_time) == []
    assert sale_status(test_db, overdue_sale) == "expired"
    assert current_status(test_db, overdue) == "overdue_pending"
    assert sale_status(test_db, in_time_sale) == "pending_payment"
    assert current_status(test_db, in_time) == "pending_payment"

    assert_idempotent(client, admin, test_db, "expire_sales")


def test_expire_sales_locks_item_before_sale(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    """物品被鎖住（例如確認付款進行中）時，expire_sales 在鎖物品處等待，尚未碰交易列：
    此時另一條連線仍能立即鎖住交易列（NOWAIT 不報錯）。順序相反時兩邊會互相 deadlock。"""
    ongoing = session_around_at(test_db, created, -HOUR, 5 * HOUR)
    item_id = selling_item(client, owner, created, test_db, ongoing, status="pending_payment")
    sale_id = insert_pending_sale(test_db, item_id, ongoing, 8 * DAY)

    url = get_test_database_url()
    assert url
    result: dict[str, Any] = {}

    def run() -> None:
        result["res"] = post_run(client, admin, "expire_sales")

    with psycopg.connect(url) as blocker:
        blocker.execute("SELECT 1 FROM item WHERE item_id = %s FOR UPDATE", (item_id,))
        worker = threading.Thread(target=run)
        worker.start()
        wait_for_lock_waiters(test_db, 1)
        blocker.execute("SELECT 1 FROM sales WHERE sale_id = %s FOR UPDATE NOWAIT", (sale_id,))
        assert sale_status(test_db, sale_id) == "pending_payment"
        blocker.commit()  # 釋放物品與交易的鎖
        worker.join(timeout=10)

    assert result["res"].status_code == 200, result["res"].json()
    assert result["res"].json()["data"]["affected"] == 1
    assert sale_status(test_db, sale_id) == "expired"
    assert current_status(test_db, item_id) == "selling"
