"""Authority 交易處理（api.md 7.4）：GET /api/authority/sales、confirm-payment、pickup。

以 USER0049 為場次的保管單位，USER0009 為同建築物的另一個 Authority；場次、物品與交易由測試建立，
模組結束時刪除。預約一律經由 Member 的 API 建立，確認付款與取消的併行測試以另一條連線先鎖住物品，
讓兩個請求都在 FOR UPDATE 等待後再一起放行。
"""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.timezone import TAIPEI

from .conftest import get_test_database_url
from .test_auth import bearer, login_seed_user, register
from .test_authority_sessions import (
    OWNER_ID,
    SAME_BUILDING_ID,
    Created,
    assert_error,
    current_status,
    history,
    insert_session,
)
from .test_sales import post_cancel, reserved_sale, selling_item, wait_for_lock_waiters


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def neighbor(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, SAME_BUILDING_ID))


@pytest.fixture(scope="module")
def created(test_db: psycopg.Connection[Any]) -> Iterator[Created]:
    data = Created()
    yield data
    test_db.execute("DELETE FROM sales WHERE item_id = ANY(%s)", (data.items,))
    test_db.execute("DELETE FROM selling_session WHERE session_id = ANY(%s)", (data.sessions,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (data.items,))


@pytest.fixture
def ongoing(test_db: psycopg.Connection[Any], created: Created) -> str:
    return insert_session(test_db, created, "-1 hour", "5 hours")


def new_buyer(client: TestClient) -> tuple[dict[str, Any], dict[str, str]]:
    """新註冊的 Member：(AuthoritySale.buyer 應有的內容, Authorization header)。"""
    account = register(client)
    user = account["user"]
    buyer = {k: user[k] for k in ("user_id", "user_name", "phone_number", "email")}
    return buyer, bearer(account["token"])


def reserve_new_item(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    session_id: str,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
    """上架一件新物品並由新 Member 預約：(Sale, buyer, 買家的 header)。"""
    item_id = selling_item(client, owner, created, test_db, session_id)
    buyer, headers = new_buyer(client)
    return reserved_sale(client, headers, session_id, item_id), buyer, headers


def post_confirm(client: TestClient, headers: dict[str, str], sale_id: str) -> Any:
    return client.post(f"/api/authority/sales/{sale_id}/confirm-payment", headers=headers)


def post_pickup(client: TestClient, headers: dict[str, str], sale_id: str) -> Any:
    return client.post(f"/api/authority/sales/{sale_id}/pickup", headers=headers)


# ---------- 確認付款 ----------


def test_confirm_payment_completes_sale_and_sells_item(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    sale, buyer, _ = reserve_new_item(client, owner, created, test_db, ongoing)

    res = post_confirm(client, owner, sale["sale_id"])

    assert res.status_code == 200, res.json()
    assert res.json()["data"] == {**sale, "status": "completed", "buyer": buyer}
    assert current_status(test_db, sale["item_id"]) == "sold"
    assert history(test_db, sale["item_id"])[-2:] == ["pending_payment", "sold"]


def test_confirm_payment_only_for_own_pending_sale(
    client: TestClient,
    owner: dict[str, str],
    neighbor: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    sale, _, buyer_headers = reserve_new_item(client, owner, created, test_db, ongoing)
    sale_id = sale["sale_id"]

    assert_error(post_confirm(client, {}, sale_id), 401, "UNAUTHORIZED")
    assert_error(post_confirm(client, buyer_headers, sale_id), 403, "FORBIDDEN")
    assert_error(post_confirm(client, neighbor, sale_id), 403, "FORBIDDEN")
    assert_error(post_confirm(client, owner, "SALE00000"), 404, "NOT_FOUND")
    assert current_status(test_db, sale["item_id"]) == "pending_payment"

    assert post_confirm(client, owner, sale_id).status_code == 200
    assert_error(post_confirm(client, owner, sale_id), 409, "INVALID_SALE_STATUS")

    cancelled, _, headers = reserve_new_item(client, owner, created, test_db, ongoing)
    assert post_cancel(client, headers, cancelled["sale_id"]).status_code == 200
    assert_error(post_confirm(client, owner, cancelled["sale_id"]), 409, "INVALID_SALE_STATUS")
    assert current_status(test_db, cancelled["item_id"]) == "selling"


@pytest.mark.parametrize("repeat", range(3))
def test_concurrent_confirm_and_cancel_only_one_takes_effect(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
    repeat: int,
) -> None:
    """確認付款與 Member 取消同時送出：恰好一方成功、另一方 409，交易與物品狀態一致。"""
    sale, _, buyer_headers = reserve_new_item(client, owner, created, test_db, ongoing)
    sale_id, item_id = sale["sale_id"], sale["item_id"]

    url = get_test_database_url()
    assert url
    # blocker 先鎖住物品：兩個請求都停在 lock_item 的 FOR UPDATE，放行後才依序取得鎖
    with psycopg.connect(url) as blocker, ThreadPoolExecutor(2) as pool:
        blocker.execute("SELECT 1 FROM item WHERE item_id = %s FOR UPDATE", (item_id,))
        confirm = pool.submit(post_confirm, client, owner, sale_id)
        cancel = pool.submit(post_cancel, client, buyer_headers, sale_id)
        wait_for_lock_waiters(test_db, 2)
        blocker.commit()
        confirm_res, cancel_res = confirm.result(), cancel.result()

    codes = sorted([confirm_res.status_code, cancel_res.status_code])
    assert codes == [200, 409], [confirm_res.json(), cancel_res.json()]
    loser = confirm_res if confirm_res.status_code == 409 else cancel_res
    assert loser.json()["code"] == "INVALID_SALE_STATUS"

    row = test_db.execute("SELECT status FROM sales WHERE sale_id = %s", (sale_id,)).fetchone()
    assert row is not None
    if confirm_res.status_code == 200:
        assert (row[0], current_status(test_db, item_id)) == ("completed", "sold")
    else:
        assert (row[0], current_status(test_db, item_id)) == ("cancelled", "selling")
    assert history(test_db, item_id)[-2:] in (
        ["pending_payment", "sold"],
        ["pending_payment", "selling"],
    )


# ---------- 登記取貨 ----------


def test_pickup_records_time_once_for_completed_sale(
    client: TestClient,
    owner: dict[str, str],
    neighbor: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    sale, buyer, buyer_headers = reserve_new_item(client, owner, created, test_db, ongoing)
    sale_id = sale["sale_id"]

    assert_error(post_pickup(client, owner, sale_id), 409, "INVALID_SALE_STATUS")
    assert post_confirm(client, owner, sale_id).status_code == 200

    assert_error(post_pickup(client, {}, sale_id), 401, "UNAUTHORIZED")
    assert_error(post_pickup(client, buyer_headers, sale_id), 403, "FORBIDDEN")
    assert_error(post_pickup(client, neighbor, sale_id), 403, "FORBIDDEN")
    assert_error(post_pickup(client, owner, "SALE00000"), 404, "NOT_FOUND")

    res = post_pickup(client, owner, sale_id)
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert data["pickup_time"] is not None
    assert data == {**sale, "status": "completed", "buyer": buyer, "pickup_time": data["pickup_time"]}
    picked_up = datetime.fromisoformat(data["pickup_time"])
    assert abs(picked_up - datetime.now(TAIPEI)) < timedelta(minutes=1)
    assert current_status(test_db, sale["item_id"]) == "sold"

    assert_error(post_pickup(client, owner, sale_id), 409, "INVALID_SALE_STATUS")


# ---------- 交易列表 ----------


def list_sales(client: TestClient, headers: dict[str, str], **params: Any) -> Any:
    return client.get("/api/authority/sales", headers=headers, params=params)


def test_list_own_sales_by_session_and_status(
    client: TestClient,
    owner: dict[str, str],
    neighbor: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    other = insert_session(test_db, created, "-2 hours", "2 hours")
    pending, buyer, _ = reserve_new_item(client, owner, created, test_db, ongoing)
    completed, _, _ = reserve_new_item(client, owner, created, test_db, ongoing)
    assert post_confirm(client, owner, completed["sale_id"]).status_code == 200
    cancelled, _, headers = reserve_new_item(client, owner, created, test_db, ongoing)
    assert post_cancel(client, headers, cancelled["sale_id"]).status_code == 200
    elsewhere, _, _ = reserve_new_item(client, owner, created, test_db, other)

    counts = {"pending_payment": 1, "completed": 1, "cancelled": 1, "expired": 0}
    res = list_sales(client, owner, session_id=ongoing)
    assert res.status_code == 200, res.json()
    body = res.json()
    # 依 order_time 新到舊
    assert [s["sale_id"] for s in body["data"]] == [
        cancelled["sale_id"], completed["sale_id"], pending["sale_id"],
    ]  # fmt: skip
    assert body["data"][2] == {**pending, "buyer": buyer}
    assert body["meta"] == {
        "page": 1, "page_size": 20, "total": 3, "total_capped": False, "status_counts": counts,
    }  # fmt: skip

    filtered = list_sales(client, owner, session_id=ongoing, status="pending_payment").json()
    assert [s["sale_id"] for s in filtered["data"]] == [pending["sale_id"]]
    assert filtered["meta"]["total"] == 1
    assert filtered["meta"]["status_counts"] == counts  # 不受 status 篩選影響

    everything = list_sales(client, owner, page_size=100).json()
    ids = [s["sale_id"] for s in everything["data"]]
    for sale in (pending, completed, cancelled, elsewhere):
        assert sale["sale_id"] in ids
    assert all(s["authority"]["user_id"] == OWNER_ID for s in everything["data"])
    # 不帶 session_id 時含其他場次的交易，status_counts 也跟著擴大
    assert everything["meta"]["status_counts"]["pending_payment"] >= 2

    theirs = list_sales(client, neighbor, page_size=100).json()
    assert not {s["sale_id"] for s in theirs["data"]} & set(ids)

    # session_id 為空白時視為未指定（同 GET /api/authority/overdue）
    blank = list_sales(client, owner, session_id=" ", page_size=100)
    assert blank.status_code == 200, blank.json()
    assert blank.json()["meta"] == everything["meta"]


def test_list_sales_rejects_other_session_and_bad_params(
    client: TestClient,
    owner: dict[str, str],
    neighbor: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    _, member = new_buyer(client)
    assert_error(list_sales(client, {}), 401, "UNAUTHORIZED")
    assert_error(list_sales(client, member), 403, "FORBIDDEN")
    assert_error(list_sales(client, neighbor, session_id=ongoing), 403, "FORBIDDEN")
    assert_error(list_sales(client, owner, session_id="SESSION00000"), 404, "NOT_FOUND")
    assert_error(list_sales(client, owner, status="sold"), 422, "VALIDATION_FAILED")


def test_confirm_payment_rejected_after_payment_deadline(
    client: TestClient,
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
    ongoing: str,
) -> None:
    """超過 payment_deadline、排程 expire_sales 尚未執行：不能確認付款，交易與物品維持原狀。"""
    sale, _, _ = reserve_new_item(client, owner, created, test_db, ongoing)
    test_db.execute(
        "UPDATE sales SET order_time = now() - INTERVAL '7 days 1 minute' WHERE sale_id = %s",
        (sale["sale_id"],),
    )

    assert_error(post_confirm(client, owner, sale["sale_id"]), 409, "PAYMENT_DEADLINE_PASSED")
    row = test_db.execute("SELECT status FROM sales WHERE sale_id = %s", (sale["sale_id"],)).fetchone()
    assert row == ("pending_payment",)
    assert current_status(test_db, sale["item_id"]) == "pending_payment"
