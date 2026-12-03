"""Admin 跨單位查詢（api.md 8.3）：GET /api/admin/items、/api/admin/items/{item_id}、/api/admin/sales。

結果與 Authority 自己的 API（7.1、7.4）共用查詢，因此以「Admin 帶 authority_id 篩選」與
「該 Authority 自己查詢」的回應相同來驗證格式；跨單位的部分另以 USER0001 的場次與交易確認。
"""

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from .test_auth import ADMIN_ID, AUTHORITY_ID, bearer, login_seed_user
from .test_authority_items import RECLAIMED_ITEM, SELLING_ITEM
from .test_authority_sales import new_buyer, post_confirm, reserve_new_item
from .test_authority_sessions import (
    OWNER_ID,
    Created,
    assert_error,
    insert_session,
)
from .test_sales import post_cancel, reserved_sale, selling_item

from backend.app.pagination import ROW_CAP

OTHER_ID = AUTHORITY_ID  # USER0001，與 USER0049 不同建築物
FEW_CLAIMING_ID = "USER0027"  # 匯入資料中 claiming 的物品只有 2 件


@pytest.fixture(scope="module")
def admin(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, ADMIN_ID))


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def other(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OTHER_ID))


@pytest.fixture(scope="module")
def created(test_db: psycopg.Connection[Any]) -> Iterator[Created]:
    data = Created()
    yield data
    test_db.execute("DELETE FROM sales WHERE item_id = ANY(%s)", (data.items,))
    test_db.execute("DELETE FROM selling_session WHERE session_id = ANY(%s)", (data.sessions,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (data.items,))


def get(client: TestClient, headers: dict[str, str], path: str, **params: Any) -> Any:
    return client.get(f"/api{path}", headers=headers, params=params)


def ok_body(res: Any) -> Any:
    assert res.status_code == 200, res.json()
    return res.json()


def claiming_count(test_db: psycopg.Connection[Any], authority_ids: list[str]) -> int:
    row = test_db.execute(
        "SELECT COUNT(*) FROM item WHERE current_status = 'claiming' AND authority_id = ANY(%s)",
        (authority_ids,),
    ).fetchone()
    assert row is not None
    count: int = row[0]
    return count


def test_requires_admin_role(client: TestClient, owner: dict[str, str]) -> None:
    _, member = new_buyer(client)
    for path in ("/admin/items", f"/admin/items/{SELLING_ITEM}", "/admin/sales"):
        assert_error(get(client, {}, path), 401, "UNAUTHORIZED")
        assert_error(get(client, member, path), 403, "FORBIDDEN")
        assert_error(get(client, owner, path), 403, "FORBIDDEN")


# ---------- 物品列表 ----------


def test_items_filtered_by_one_authority_match_that_authoritys_own_list(
    client: TestClient, admin: dict[str, str], owner: dict[str, str]
) -> None:
    params = {"status": "selling", "page_size": 100}
    owner_view = ok_body(get(client, owner, "/authority/items", **params))
    admin_view = ok_body(get(client, admin, "/admin/items", authority_id=OWNER_ID, **params))
    assert admin_view == owner_view
    assert admin_view["meta"]["total"] > 0


def test_items_accept_several_authorities(
    client: TestClient, admin: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    body = ok_body(
        get(
            client, admin, "/admin/items",
            authority_id=[OTHER_ID, FEW_CLAIMING_ID, ""],  # 空白的值略過
            status="claiming", page_size=100,
        )
    )  # fmt: skip
    assert body["meta"]["total"] == claiming_count(test_db, [OTHER_ID, FEW_CLAIMING_ID])
    assert {i["authority"]["user_id"] for i in body["data"]} == {OTHER_ID, FEW_CLAIMING_ID}
    assert {i["current_status"] for i in body["data"]} == {"claiming"}


def test_items_without_authority_include_every_authority(
    client: TestClient, admin: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    # disposed 不在公開列表中，Admin 也查得到
    body = ok_body(get(client, admin, "/admin/items", status="disposed", page_size=100))
    # 匯入資料中 disposed 的物品超過 1000 件，total 以 ROW_CAP 為上限
    assert body["meta"]["total"] == ROW_CAP and body["meta"]["total_capped"]
    assert len({i["authority"]["user_id"] for i in body["data"]}) > 1


def test_items_reject_invalid_filter(client: TestClient, admin: dict[str, str]) -> None:
    assert_error(get(client, admin, "/admin/items", status="lost"), 422, "VALIDATION_FAILED")


# ---------- 物品詳情 ----------


@pytest.mark.parametrize("item_id", [SELLING_ITEM, RECLAIMED_ITEM])
def test_item_detail_matches_authority_detail(
    client: TestClient, admin: dict[str, str], owner: dict[str, str], item_id: str
) -> None:
    owner_view = ok_body(get(client, owner, f"/authority/items/{item_id}"))
    assert ok_body(get(client, admin, f"/admin/items/{item_id}")) == owner_view


def test_item_detail_unknown_is_404(client: TestClient, admin: dict[str, str]) -> None:
    assert_error(get(client, admin, "/admin/items/ITEM0000000"), 404, "NOT_FOUND")


# ---------- 交易 ----------


def test_sales_across_authorities_with_filters(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    other: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    ongoing = insert_session(test_db, created, "-1 hour", "5 hours")
    pending, buyer, _ = reserve_new_item(client, owner, created, test_db, ongoing)
    completed, _, _ = reserve_new_item(client, owner, created, test_db, ongoing)
    assert post_confirm(client, owner, completed["sale_id"]).status_code == 200
    cancelled, _, cancel_headers = reserve_new_item(client, owner, created, test_db, ongoing)
    assert post_cancel(client, cancel_headers, cancelled["sale_id"]).status_code == 200

    elsewhere_session = insert_session(test_db, created, "-1 hour", "5 hours", OTHER_ID)
    elsewhere_item = selling_item(client, other, created, test_db, elsewhere_session)
    _, buyer_headers = new_buyer(client)
    elsewhere = reserved_sale(client, buyer_headers, elsewhere_session, elsewhere_item)

    # 帶 session_id：與該 Authority 自己查詢的結果（含 status_counts）相同
    for status in ([], ["pending_payment", "completed"]):
        owner_view = ok_body(
            get(client, owner, "/authority/sales", session_id=ongoing, status=status)
        )
        admin_view = ok_body(get(client, admin, "/admin/sales", session_id=ongoing, status=status))
        assert admin_view == owner_view
    assert admin_view["meta"]["status_counts"] == {
        "pending_payment": 1, "completed": 1, "cancelled": 1, "expired": 0,
    }  # fmt: skip

    # 不帶篩選：含兩個單位的交易
    everything = ok_body(get(client, admin, "/admin/sales", page_size=100))
    ids = {s["sale_id"] for s in everything["data"]}
    assert {pending["sale_id"], elsewhere["sale_id"]} <= ids  # <=：集合的「包含於」

    by_authority = ok_body(get(client, admin, "/admin/sales", authority_id=OTHER_ID, page_size=100))
    assert [s["sale_id"] for s in by_authority["data"]] == [elsewhere["sale_id"]]
    assert by_authority["meta"]["status_counts"]["pending_payment"] == 1

    both = ok_body(
        get(client, admin, "/admin/sales", authority_id=[OWNER_ID, OTHER_ID], page_size=100)
    )
    assert {pending["sale_id"], elsewhere["sale_id"]} <= {s["sale_id"] for s in both["data"]}

    by_buyer = ok_body(get(client, admin, "/admin/sales", buyer_user_id=buyer["user_id"]))
    # {**pending, "buyer": buyer}：Member 看到的 Sale 加上買家欄位，即 AuthoritySale
    assert by_buyer["data"] == [{**pending, "buyer": buyer}]

    # 條件之間為 AND
    no_match = ok_body(
        get(client, admin, "/admin/sales", authority_id=OTHER_ID, buyer_user_id=buyer["user_id"])
    )
    assert no_match["data"] == [] and no_match["meta"]["total"] == 0


def test_sales_unknown_filter_values_give_empty_list(
    client: TestClient, admin: dict[str, str]
) -> None:
    for params in ({"session_id": "SESSION00000"}, {"buyer_user_id": "USER9999"}):
        body = ok_body(get(client, admin, "/admin/sales", **params))
        assert body["data"] == [] and body["meta"]["total"] == 0


def test_sales_reject_invalid_status(client: TestClient, admin: dict[str, str]) -> None:
    assert_error(get(client, admin, "/admin/sales", status="sold"), 422, "VALIDATION_FAILED")
