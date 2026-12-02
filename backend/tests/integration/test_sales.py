"""搶購預約與取消（api.md 第 6 節）：POST .../reserve、GET /api/me/sales、POST /api/me/sales/{id}/cancel。

場次與物品由測試建立（保管單位 USER0049），模組結束時刪除；買家為測試註冊的 Member。
併行測試以另一條連線先鎖住物品，讓所有預約請求都在 FOR UPDATE 等待後再一起放行，
確保每次執行都真的發生搶購，而不是碰巧依序執行。
"""

import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.errors import ApiError
from backend.app.sales import active_sale_guard

from .conftest import get_test_database_url
from .test_auth import bearer, login_seed_user, register
from .test_authority_sessions import (
    OWNER_ID,
    OWNER_REF,
    Created,
    assert_error,
    create_item,
    current_status,
    history,
    insert_session,
)


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def created(test_db: psycopg.Connection[Any]) -> Iterator[Created]:
    """交易由 API 建立，清理時依物品刪除（交易 → 場次 → 物品，依 FK 順序）。"""
    data = Created()
    yield data
    test_db.execute("DELETE FROM sales WHERE item_id = ANY(%s)", (data.items,))
    test_db.execute("DELETE FROM selling_session WHERE session_id = ANY(%s)", (data.sessions,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (data.items,))


@pytest.fixture
def ongoing(test_db: psycopg.Connection[Any], created: Created) -> str:
    return insert_session(test_db, created, "-1 hour", "5 hours")


def new_member(client: TestClient) -> tuple[str, dict[str, str]]:
    """新註冊的 Member：(user_id, Authorization header)。"""
    account = register(client)
    return account["user"]["user_id"], bearer(account["token"])


def selling_item(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    *sessions: str,
    status: str = "selling",
) -> str:
    """建立一件物品並直接上架到 sessions（API 只能上架到未開始的場次），回傳 item_id。"""
    item_id = create_item(client, owner, created, status=status)
    for session_id in sessions:
        test_db.execute(
            "INSERT INTO selling_item (item_id, session_id, selling_name, price)"
            " VALUES (%s, %s, '搶購商品', 50)",
            (item_id, session_id),
        )
    return item_id


def post_reserve(client: TestClient, headers: dict[str, str], session_id: str, item_id: str) -> Any:
    return client.post(f"/api/sessions/{session_id}/items/{item_id}/reserve", headers=headers)


def post_cancel(client: TestClient, headers: dict[str, str], sale_id: str) -> Any:
    return client.post(f"/api/me/sales/{sale_id}/cancel", headers=headers)


def active_sales(test_db: psycopg.Connection[Any], item_id: str) -> list[str]:
    rows = test_db.execute(
        "SELECT sale_id FROM sales"
        " WHERE item_id = %s AND status IN ('pending_payment', 'completed')",
        (item_id,),
    ).fetchall()
    return [r[0] for r in rows]


def reserved_sale(
    client: TestClient, headers: dict[str, str], session_id: str, item_id: str
) -> dict[str, Any]:
    res = post_reserve(client, headers, session_id, item_id)
    assert res.status_code == 201, res.json()
    sale: dict[str, Any] = res.json()["data"]
    return sale


# ---------- 預約 ----------


def test_reserve_creates_pending_sale(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    item_id = selling_item(client, owner, created, test_db, ongoing)
    _, buyer = new_member(client)

    sale = reserved_sale(client, buyer, ongoing, item_id)

    session = test_db.execute(
        "SELECT start_time, end_time FROM selling_session WHERE session_id = %s", (ongoing,)
    ).fetchone()
    assert session is not None
    assert sale["sale_id"].startswith("SALE")
    assert sale == {
        "sale_id": sale["sale_id"],
        "item_id": item_id,
        "session": {
            "session_id": ongoing,
            "start_time": sale["session"]["start_time"],
            "end_time": sale["session"]["end_time"],
        },
        "selling_name": "搶購商品",
        "photo_url": None,
        "price": 50,
        "type": {"type_id": "TYPE18", "name": "雨傘"},
        "authority": OWNER_REF,
        "order_time": sale["order_time"],
        "payment_deadline": sale["payment_deadline"],
        "pickup_time": None,
        "status": "pending_payment",
    }
    # API 回傳臺北時間，test_db 連線的時區是 UTC：比較解析後的時間點
    assert sale["session"]["start_time"].endswith("+08:00")
    assert datetime.fromisoformat(sale["session"]["start_time"]) == session[0]
    assert datetime.fromisoformat(sale["session"]["end_time"]) == session[1]
    order_time = datetime.fromisoformat(sale["order_time"])
    assert datetime.fromisoformat(sale["payment_deadline"]) - order_time == timedelta(days=7)
    assert current_status(test_db, item_id) == "pending_payment"
    assert history(test_db, item_id)[-2:] == ["selling", "pending_payment"]
    assert active_sales(test_db, item_id) == [sale["sale_id"]]

    detail = client.get(f"/api/sessions/{ongoing}/items/{item_id}", headers=buyer).json()["data"]
    assert detail["availability"] == "reserved"
    assert detail["my_sale"] == sale


def test_reserve_after_session_started_before_status_job_ran(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    """場次已開始但排程 start_sessions 尚未把物品轉為 selling：預約時先重新推導狀態。"""
    item_id = selling_item(client, owner, created, test_db, ongoing, status="pending_sale")
    _, buyer = new_member(client)

    reserved_sale(client, buyer, ongoing, item_id)
    assert history(test_db, item_id)[-3:] == ["pending_sale", "selling", "pending_payment"]


def test_second_reservation_is_rejected_in_any_session(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    other = insert_session(test_db, created, "-2 hours", "2 hours")
    item_id = selling_item(client, owner, created, test_db, ongoing, other)
    _, first = new_member(client)
    _, second = new_member(client)

    sale = reserved_sale(client, first, ongoing, item_id)
    for headers in (first, second):
        for session_id in (ongoing, other):
            assert_error(post_reserve(client, headers, session_id, item_id), 409, "ITEM_ALREADY_RESERVED")
    assert active_sales(test_db, item_id) == [sale["sale_id"]]


def test_reserve_outside_session_time(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    upcoming = insert_session(test_db, created, "1 hour", "5 hours")
    ended = insert_session(test_db, created, "-5 hours", "-1 hour")
    item_id = selling_item(client, owner, created, test_db, upcoming, ended, status="pending_sale")
    _, buyer = new_member(client)

    assert_error(post_reserve(client, buyer, upcoming, item_id), 422, "SESSION_NOT_STARTED")
    assert_error(post_reserve(client, buyer, ended, item_id), 422, "SESSION_ENDED")
    assert active_sales(test_db, item_id) == []
    assert current_status(test_db, item_id) == "pending_sale"


def test_reserve_requires_member(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    item_id = selling_item(client, owner, created, test_db, ongoing)
    assert_error(post_reserve(client, {}, ongoing, item_id), 401, "UNAUTHORIZED")
    assert_error(post_reserve(client, owner, ongoing, item_id), 403, "FORBIDDEN")
    assert current_status(test_db, item_id) == "selling"


def test_reserve_unknown_session_or_unlisted_item(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    item_id = selling_item(client, owner, created, test_db, ongoing)
    other = insert_session(test_db, created, "-1 hour", "1 hour")
    _, buyer = new_member(client)

    assert_error(post_reserve(client, buyer, "SESSION00000", item_id), 404, "NOT_FOUND")
    assert_error(post_reserve(client, buyer, other, item_id), 404, "NOT_FOUND")
    assert_error(post_reserve(client, buyer, ongoing, "ITEM9999999"), 404, "NOT_FOUND")


# ---------- 併行控制 ----------


def wait_for_lock_waiters(test_db: psycopg.Connection[Any], count: int) -> None:
    """等到 count 個連線在等 row lock（預約的 FOR UPDATE），最多 10 秒。"""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        row = test_db.execute(
            """
            SELECT COUNT(*) FROM pg_stat_activity
            WHERE datname = current_database() AND wait_event_type = 'Lock'
            """
        ).fetchone()
        if row is not None and row[0] >= count:
            return
        time.sleep(0.05)
    pytest.fail(f"預約請求沒有在 10 秒內全部等待鎖（預期 {count} 個）")


def test_concurrent_reservations_across_sessions_only_one_succeeds(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    """4 個 Member 同時從兩個場次搶同一件物品：恰好 1 人成功，其餘 409，只有一筆 pending_payment。"""
    other = insert_session(test_db, created, "-2 hours", "2 hours")
    item_id = selling_item(client, owner, created, test_db, ongoing, other)
    buyers = [new_member(client)[1] for _ in range(4)]
    targets = [ongoing, other, ongoing, other]

    url = get_test_database_url()
    assert url
    # blocker 先鎖住物品：4 個請求都會停在 lock_item 的 FOR UPDATE，放行後才依序取得鎖
    with psycopg.connect(url) as blocker, ThreadPoolExecutor(len(buyers)) as pool:
        blocker.execute("SELECT 1 FROM item WHERE item_id = %s FOR UPDATE", (item_id,))
        futures = [
            pool.submit(post_reserve, client, headers, session_id, item_id)
            for headers, session_id in zip(buyers, targets)
        ]
        wait_for_lock_waiters(test_db, len(buyers))
        blocker.commit()  # 釋放鎖
        responses = [f.result() for f in futures]

    statuses = sorted(r.status_code for r in responses)
    assert statuses == [201, 409, 409, 409], [r.json() for r in responses]
    for res in responses:
        if res.status_code == 409:
            assert res.json()["code"] == "ITEM_ALREADY_RESERVED"
    winner = next(r.json()["data"] for r in responses if r.status_code == 201)
    assert active_sales(test_db, item_id) == [winner["sale_id"]]
    assert current_status(test_db, item_id) == "pending_payment"
    assert history(test_db, item_id).count("pending_payment") == 1


def test_partial_unique_index_violation_becomes_409(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    """DB 組建立 partial unique index 後，撞 index 的 UniqueViolation 同樣回 409。

    row lock 已讓第二筆有效交易無法寫入，因此在 rollback 的 transaction 內暫時建立 index，
    直接寫入兩筆交易，驗證 active_sale_guard 的轉換。
    """
    item_id = selling_item(client, owner, created, test_db, ongoing)
    buyer_id, _ = new_member(client)
    insert = (
        "INSERT INTO sales (sale_id, item_id, session_id, buyer_user_id, status)"
        " VALUES (%s, %s, %s, %s, 'pending_payment')"
    )
    with test_db.transaction(force_rollback=True):
        test_db.execute(
            "CREATE UNIQUE INDEX sales_one_active_per_item ON sales (item_id)"
            " WHERE status IN ('pending_payment', 'completed')"
        )
        test_db.execute(insert, ("SALE99991", item_id, ongoing, buyer_id))
        with pytest.raises(ApiError) as exc_info:
            with active_sale_guard():
                test_db.execute(insert, ("SALE99992", item_id, ongoing, buyer_id))
    assert (exc_info.value.status, exc_info.value.code) == (409, "ITEM_ALREADY_RESERVED")


# ---------- 我的交易 ----------


def test_my_sales_lists_own_sales_with_status_counts(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    buyer_id, buyer = new_member(client)
    _, someone_else = new_member(client)
    pending, cancelled, completed, expired, others = (
        selling_item(client, owner, created, test_db, ongoing) for _ in range(5)
    )
    pending_sale = reserved_sale(client, buyer, ongoing, pending)
    cancelled_sale = reserved_sale(client, buyer, ongoing, cancelled)
    assert post_cancel(client, buyer, cancelled_sale["sale_id"]).status_code == 200
    reserved_sale(client, someone_else, ongoing, others)
    # completed 與 expired 由後續 ticket 的 API 產生，這裡直接寫入；order_time 較早，排在最後
    for sale_id, item_id, status, order_time in (
        ("SALE99981", completed, "completed", "2026-11-01 10:00:00+08"),
        ("SALE99982", expired, "expired", "2026-10-01 10:00:00+08"),
    ):
        test_db.execute(
            "INSERT INTO sales (sale_id, item_id, session_id, buyer_user_id, order_time, status)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            (sale_id, item_id, ongoing, buyer_id, order_time, status),
        )

    counts = {"pending_payment": 1, "completed": 1, "cancelled": 1, "expired": 1}
    res = client.get("/api/me/sales", headers=buyer)
    assert res.status_code == 200, res.json()
    body = res.json()
    # 依 order_time 新到舊：取消的那筆較晚預約
    assert [s["sale_id"] for s in body["data"]] == [
        cancelled_sale["sale_id"], pending_sale["sale_id"], "SALE99981", "SALE99982",
    ]  # fmt: skip
    assert body["data"][1] == pending_sale
    assert body["data"][0]["status"] == "cancelled"
    assert body["meta"] == {
        "page": 1, "page_size": 20, "total": 4, "total_capped": False, "status_counts": counts,
    }  # fmt: skip

    filtered = client.get(
        "/api/me/sales", headers=buyer, params={"status": ["completed", "expired"]}
    ).json()
    assert [s["sale_id"] for s in filtered["data"]] == ["SALE99981", "SALE99982"]
    assert filtered["meta"]["total"] == 2
    assert filtered["meta"]["status_counts"] == counts  # 不受 status 篩選影響

    everything = client.get("/api/me/sales", headers=buyer, params={"status": "all"}).json()
    assert everything["meta"]["total"] == 4

    paged = client.get("/api/me/sales", headers=buyer, params={"page_size": 1, "page": 2}).json()
    assert [s["sale_id"] for s in paged["data"]] == [pending_sale["sale_id"]]


def test_my_sales_requires_member(client: TestClient, owner: dict[str, str]) -> None:
    assert_error(client.get("/api/me/sales"), 401, "UNAUTHORIZED")
    assert_error(client.get("/api/me/sales", headers=owner), 403, "FORBIDDEN")
    _, buyer = new_member(client)
    assert_error(
        client.get("/api/me/sales", headers=buyer, params={"status": "sold"}),
        422,
        "VALIDATION_FAILED",
    )


def test_my_sales_empty(client: TestClient) -> None:
    _, buyer = new_member(client)
    body = client.get("/api/me/sales", headers=buyer).json()
    assert body["data"] == []
    assert body["meta"]["status_counts"] == {
        "pending_payment": 0, "completed": 0, "cancelled": 0, "expired": 0,
    }  # fmt: skip


# ---------- 取消 ----------


def test_cancel_returns_item_to_selling_and_allows_new_reservation(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    item_id = selling_item(client, owner, created, test_db, ongoing)
    _, buyer = new_member(client)
    _, next_buyer = new_member(client)
    sale = reserved_sale(client, buyer, ongoing, item_id)

    res = post_cancel(client, buyer, sale["sale_id"])
    assert res.status_code == 200, res.json()
    assert res.json()["data"] == {**sale, "status": "cancelled"}
    assert current_status(test_db, item_id) == "selling"
    assert history(test_db, item_id)[-3:] == ["selling", "pending_payment", "selling"]

    assert_error(post_cancel(client, buyer, sale["sale_id"]), 409, "INVALID_SALE_STATUS")
    reserved_sale(client, next_buyer, ongoing, item_id)


def test_cancel_after_sessions_ended_moves_item_out_of_sale(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    """場次結束後才取消：沒有未結束的場次，依 preserve_deadline 轉 overdue_pending。"""
    session_id = insert_session(test_db, created, "-1 hour", "1 hour")
    item_id = selling_item(client, owner, created, test_db, session_id)
    _, buyer = new_member(client)
    sale = reserved_sale(client, buyer, session_id, item_id)
    test_db.execute(
        "UPDATE selling_session SET end_time = now() - INTERVAL '1 minute' WHERE session_id = %s",
        (session_id,),
    )

    assert post_cancel(client, buyer, sale["sale_id"]).status_code == 200
    assert current_status(test_db, item_id) == "overdue_pending"


def test_cancel_only_own_pending_sale(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    item_id = selling_item(client, owner, created, test_db, ongoing)
    _, buyer = new_member(client)
    _, stranger = new_member(client)
    sale = reserved_sale(client, buyer, ongoing, item_id)

    assert_error(post_cancel(client, stranger, sale["sale_id"]), 403, "FORBIDDEN")
    assert_error(post_cancel(client, owner, sale["sale_id"]), 403, "FORBIDDEN")
    assert_error(post_cancel(client, buyer, "SALE00000"), 404, "NOT_FOUND")
    assert current_status(test_db, item_id) == "pending_payment"

    test_db.execute("UPDATE sales SET status = 'completed' WHERE sale_id = %s", (sale["sale_id"],))
    assert_error(post_cancel(client, buyer, sale["sale_id"]), 409, "INVALID_SALE_STATUS")


def test_cancel_rejected_after_payment_deadline(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    """超過 payment_deadline 的交易由排程 expire_sales 轉為 expired，不能再取消。"""
    item_id = selling_item(client, owner, created, test_db, ongoing)
    _, buyer = new_member(client)
    sale = reserved_sale(client, buyer, ongoing, item_id)
    test_db.execute(
        "UPDATE sales SET order_time = now() - INTERVAL '7 days 1 minute' WHERE sale_id = %s",
        (sale["sale_id"],),
    )

    assert_error(post_cancel(client, buyer, sale["sale_id"]), 409, "PAYMENT_DEADLINE_PASSED")
    assert active_sales(test_db, item_id) == [sale["sale_id"]]
    assert current_status(test_db, item_id) == "pending_payment"
