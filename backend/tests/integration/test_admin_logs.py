"""Admin 系統紀錄（api.md 8.5）：GET /api/admin/logs。

其他測試也會寫入狀態歷程、交易與追蹤，因此不假設紀錄的位置，而是在列表中找出本測試建立的事件。
"""

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from .test_auth import ADMIN_ID, bearer, login_seed_user, register
from .test_authority_sales import new_buyer, post_confirm, post_pickup
from .test_authority_sessions import (
    OWNER_ID,
    OWNER_REF,
    Created,
    assert_error,
    create_item,
    insert_session,
)
from .test_sales import reserved_sale, selling_item
from .test_tracks import create_track

from backend.app.timezone import TAIPEI

OWNER = {"user_id": OWNER_ID, "user_name": OWNER_REF["user_name"]}


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def created(test_db: psycopg.Connection[Any]) -> Iterator[Created]:
    data = Created()
    yield data
    test_db.execute("DELETE FROM sales WHERE item_id = ANY(%s)", (data.items,))
    test_db.execute("DELETE FROM item_reclaimed WHERE item_id = ANY(%s)", (data.items,))
    test_db.execute("DELETE FROM selling_session WHERE session_id = ANY(%s)", (data.sessions,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (data.items,))


@pytest.fixture(scope="module")
def admin(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, ADMIN_ID))


def get_logs(client: TestClient, admin: dict[str, str], **params: Any) -> Any:
    res = client.get("/api/admin/logs", headers=admin, params=params)
    assert res.status_code == 200, res.json()
    return res.json()


def test_new_track_is_logged_as_track_created(
    client: TestClient, admin: dict[str, str]
) -> None:
    account = register(client)
    track = create_track(client, bearer(account["token"]))

    logs = get_logs(client, admin, type="track", page_size=100)["data"]
    entry = next(e for e in logs if e["event"] == "track_created" and e["track_id"] == track["track_id"])

    assert entry == {
        "time": track["created_at"],
        "type": "track",
        "event": "track_created",
        "item": None,
        "sale_id": None,
        "track_id": track["track_id"],
        "status": None,
        "claimant_name": None,
        "actor": {"user_id": account["user"]["user_id"], "user_name": account["user"]["user_name"]},
    }


def find(entries: list[Any], event: str, **fields: Any) -> Any:
    """entries 中 event 相符、且各欄位等於 fields 的唯一一筆。"""
    matched = [
        e for e in entries if e["event"] == event and all(e[k] == v for k, v in fields.items())
    ]
    assert len(matched) == 1, matched
    return matched[0]


def test_sale_is_logged_when_ordered_and_picked_up(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    created: Created,
    test_db: psycopg.Connection[Any],
) -> None:
    session_id = insert_session(test_db, created, "-1 hour", "5 hours")
    item_id = selling_item(client, owner, created, test_db, session_id)
    buyer, buyer_headers = new_buyer(client)
    sale = reserved_sale(client, buyer_headers, session_id, item_id)
    assert post_confirm(client, owner, sale["sale_id"]).status_code == 200
    picked_up = post_pickup(client, owner, sale["sale_id"]).json()["data"]

    logs = get_logs(client, admin, type="sale", page_size=100)["data"]

    common = {
        "type": "sale",
        "item": {"item_id": item_id, "name": "測試物品"},
        "sale_id": sale["sale_id"],
        "track_id": None,
        "status": None,
        "claimant_name": None,
    }
    assert find(logs, "sale_ordered", sale_id=sale["sale_id"]) == {
        **common,
        "time": sale["order_time"],
        "event": "sale_ordered",
        "actor": {"user_id": buyer["user_id"], "user_name": buyer["user_name"]},
    }
    assert find(logs, "sale_picked_up", sale_id=sale["sale_id"]) == {
        **common,
        "time": picked_up["pickup_time"],
        "event": "sale_picked_up",
        "actor": OWNER,
    }


def test_item_status_changes_and_reclaim_are_logged(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    created: Created,
) -> None:
    item_id = create_item(client, owner, created, status="claiming")
    reclaimed_time = (datetime.now(TAIPEI) - timedelta(minutes=1)).replace(microsecond=0)
    res = client.post(
        f"/api/authority/items/{item_id}/reclaim",
        headers=owner,
        json={
            "claimant_name": "林小華",
            "claimant_phone_number": "0911222333",
            "reclaimed_time": reclaimed_time.isoformat(),
        },
    )
    assert res.status_code == 200, res.json()
    detail = res.json()["data"]
    history = {h["status"]: h["last_update_time"] for h in detail["status_history"]}

    item_logs = get_logs(client, admin, type="item", page_size=100)["data"]
    reclaim_logs = get_logs(client, admin, type="reclaim", page_size=100)["data"]

    item_ref = {"item_id": item_id, "name": "測試物品"}
    common = {"item": item_ref, "sale_id": None, "track_id": None, "actor": OWNER}
    for status in ("claiming", "reclaimed"):
        assert find(item_logs, "item_status", item=item_ref, status=status) == {
            **common,
            "time": history[status],
            "type": "item",
            "event": "item_status",
            "status": status,
            "claimant_name": None,
        }
    assert find(reclaim_logs, "reclaimed", item=item_ref) == {
        **common,
        "time": detail["reclaimed"]["reclaimed_time"],
        "type": "reclaim",
        "event": "reclaimed",
        "status": None,
        "claimant_name": "林小華",
    }


def source_counts(test_db: psycopg.Connection[Any]) -> dict[str, int]:
    """各 type 的來源筆數（api.md 第 1 節「系統紀錄」的來源表）。"""
    row = test_db.execute(
        """
        SELECT (SELECT COUNT(*) FROM item_status),
               (SELECT COUNT(*) + COUNT(pickup_time) FROM sales),
               (SELECT COUNT(*) FROM item_reclaimed),
               (SELECT COUNT(*) FROM member_track) + (SELECT COUNT(*) FROM notification)
        """
    ).fetchone()
    assert row is not None
    return dict(zip(("item", "sale", "reclaim", "track"), row, strict=True))


@pytest.mark.parametrize("log_type", [None, "item", "sale", "reclaim", "track"])
def test_type_counts_ignore_type_filter_and_cap_at_1000(
    client: TestClient,
    admin: dict[str, str],
    test_db: psycopg.Connection[Any],
    log_type: str | None,
) -> None:
    params = {"type": log_type} if log_type else {}
    meta = get_logs(client, admin, **params)["meta"]
    counts = source_counts(test_db)

    assert meta["type_counts"] == {t: min(n, 1000) for t, n in counts.items()}
    counted = counts[log_type] if log_type else sum(counts.values())
    assert meta["total"] == min(counted, 1000)
    assert meta["total_capped"] == (counted > 1000)
    assert (meta["page"], meta["page_size"]) == (1, 20)


def entry_times(entries: list[Any]) -> list[datetime]:
    return [datetime.fromisoformat(e["time"]) for e in entries]


@pytest.mark.parametrize("log_type", [None, "item", "sale", "reclaim", "track"])
def test_logs_are_newest_first_and_filtered_by_type(
    client: TestClient, admin: dict[str, str], log_type: str | None
) -> None:
    params = {"type": log_type} if log_type else {}
    data = get_logs(client, admin, page_size=100, **params)["data"]

    assert data
    assert entry_times(data) == sorted(entry_times(data), reverse=True)
    if log_type:
        assert {e["type"] for e in data} == {log_type}


# 不在各來源先取前 n 筆的寫法：合併全部紀錄後才排序。用來確認逐段 LIMIT 沒有漏掉紀錄。
PLAIN_LOGS_SQL = """
SELECT l.time, l.event, l.item_id, l.sale_id, l.track_id, l.status, l.claimant_name, l.actor_id
FROM (
  SELECT st.last_update_time AS time, 'item_status' AS event, st.item_id, NULL AS sale_id,
         NULL AS track_id, st.status, NULL AS claimant_name, i.authority_id AS actor_id,
         st.item_id AS sort_key
  FROM item_status AS st JOIN item AS i ON i.item_id = st.item_id
  UNION ALL
  SELECT sa.order_time, 'sale_ordered', sa.item_id, sa.sale_id, NULL, NULL, NULL,
         sa.buyer_user_id, sa.sale_id
  FROM sales AS sa
  UNION ALL
  SELECT sa.pickup_time, 'sale_picked_up', sa.item_id, sa.sale_id, NULL, NULL, NULL,
         ss.authority_id, sa.sale_id
  FROM sales AS sa JOIN selling_session AS ss ON ss.session_id = sa.session_id
  WHERE sa.pickup_time IS NOT NULL
  UNION ALL
  SELECT r.reclaimed_time, 'reclaimed', r.item_id, NULL, NULL, NULL, r.claimant_name,
         i.authority_id, r.item_id
  FROM item_reclaimed AS r JOIN item AS i ON i.item_id = r.item_id
  UNION ALL
  SELECT mt.created_at, 'track_created', NULL, NULL, mt.track_id, NULL, NULL,
         mt.user_id, mt.track_id
  FROM member_track AS mt
  UNION ALL
  SELECT n.notify_date, 'notification_sent', n.item_id, NULL, n.track_id, NULL, NULL,
         mt.user_id, n.notification_id
  FROM notification AS n JOIN member_track AS mt ON mt.track_id = n.track_id
) AS l
WHERE l.event = ANY(%s)
ORDER BY l.time DESC, l.event, l.sort_key DESC
LIMIT %s OFFSET %s
"""

EVENTS = {
    "item": ["item_status"],
    "sale": ["sale_ordered", "sale_picked_up"],
    "reclaim": ["reclaimed"],
    "track": ["track_created", "notification_sent"],
}
ALL_EVENTS = EVENTS["item"] + EVENTS["sale"] + EVENTS["reclaim"] + EVENTS["track"]


def entry_key_fields(e: dict[str, Any]) -> tuple[Any, ...]:
    """LogEntry → 與 PLAIN_LOGS_SQL 一列相同的欄位。"""
    item_id = e["item"]["item_id"] if e["item"] else None
    return (
        datetime.fromisoformat(e["time"]),
        e["event"],
        item_id,
        e["sale_id"],
        e["track_id"],
        e["status"],
        e["claimant_name"],
        e["actor"]["user_id"],
    )


@pytest.mark.parametrize(
    ("log_type", "page", "page_size"),
    [(None, 1, 100), (None, 10, 100), (None, 50, 20), ("item", 10, 100), ("track", 10, 100)],
)
def test_pages_match_merging_all_sources_before_sorting(
    client: TestClient,
    admin: dict[str, str],
    test_db: psycopg.Connection[Any],
    log_type: str | None,
    page: int,
    page_size: int,
) -> None:
    params = {"type": log_type} if log_type else {}
    data = get_logs(client, admin, page=page, page_size=page_size, **params)["data"]
    events = EVENTS[log_type] if log_type else ALL_EVENTS
    expected = test_db.execute(
        PLAIN_LOGS_SQL, (events, page_size, (page - 1) * page_size)
    ).fetchall()

    assert len(data) == page_size
    assert [entry_key_fields(e) for e in data] == [tuple(r) for r in expected]


def test_logs_require_admin(
    client: TestClient, owner: dict[str, str], admin: dict[str, str]
) -> None:
    assert_error(client.get("/api/admin/logs"), 401, "UNAUTHORIZED")
    assert_error(client.get("/api/admin/logs", headers=owner), 403, "FORBIDDEN")
    member = bearer(register(client)["token"])
    assert_error(client.get("/api/admin/logs", headers=member), 403, "FORBIDDEN")


def test_logs_reject_bad_params(client: TestClient, admin: dict[str, str]) -> None:
    res = client.get("/api/admin/logs", headers=admin, params={"type": "session"})
    assert_error(res, 422, "VALIDATION_FAILED")
    assert list(res.json()["errors"]) == ["type"]
    res = client.get("/api/admin/logs", headers=admin, params={"page": 51, "page_size": 20})
    assert_error(res, 422, "PAGE_LIMIT_EXCEEDED")
