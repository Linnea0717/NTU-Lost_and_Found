"""物品與追蹤排程 overdue_items、expire_tracks、notify_tracks（api.md 第 9 節），經 8.4 手動觸發。

排程處理整個資料庫。所有測試都以 now 指定假設的時間 EARLY：匯入資料在 EARLY 時沒有超過招領或
保存期限的物品、沒有到期的追蹤，active 追蹤也都在 EARLY 之後才建立，因此排程只變更測試建立的資料。
EARLY 也須早於其他測試模組直接設定的時間（例如 test_claim_codes.py 把追蹤的到期設為 2026-01-01）。
物品與追蹤的時間都相對 EARLY 設定。
"""

import threading
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app import db, jobs
from backend.app.config import get_settings
from backend.app.item_status import ItemStatus, change_status
from backend.app.mailer import Mail
from backend.app.timezone import TAIPEI

from .conftest import get_test_database_url
from .test_auth import ADMIN_ID, bearer, login_seed_user
from .test_authority_sessions import OWNER_ID, current_status, history
from .test_jobs import post_run
from .test_sales import new_member, wait_for_lock_waiters
from .test_tracks import create_track, set_track

EARLY = datetime(2025, 7, 1, 12, 0, tzinfo=TAIPEI)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)

# 測試建立的類別：招領 10 天、保存 30 天，期限較短，方便設定「逾期但仍在保存期限內」與
# 「已超過保存期限」的物品
SELL_TYPE = "TYPE90"
PENDING_TYPE = "TYPE91"
DISCARD_TYPE = "TYPE08"  # 影印卡、悠遊卡：discard，招領 180 天，沒有 sell_rule


@pytest.fixture(scope="module")
def admin(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, ADMIN_ID))


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def items(test_db: psycopg.Connection[Any]) -> Iterator[list[str]]:
    """測試建立的 item_id，模組結束時刪除（狀態歷程、顏色、通知隨 FK 一併刪除），再刪除測試類別。"""
    test_db.execute(
        """
        INSERT INTO type (type_id, name, max_claim_days, overdue_action) VALUES
            (%s, '排程測試-可販售', 10, 'sell'), (%s, '排程測試-待定', 10, 'pending')
        """,
        (SELL_TYPE, PENDING_TYPE),
    )
    test_db.execute(
        "INSERT INTO sell_rule (type_id, max_preserve_days) VALUES (%s, 30), (%s, 30)",
        (SELL_TYPE, PENDING_TYPE),
    )
    item_ids: list[str] = []
    yield item_ids
    test_db.execute("DELETE FROM item_reclaimed WHERE item_id = ANY(%s)", (item_ids,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (item_ids,))
    test_db.execute("DELETE FROM type WHERE type_id IN (%s, %s)", (SELL_TYPE, PENDING_TYPE))


def run_at_early(client: TestClient, admin: dict[str, str], job_name: str) -> int:
    """以 EARLY 手動觸發 job，回傳 affected。"""
    res = post_run(client, admin, job_name, EARLY)
    assert res.status_code == 200, res.json()
    affected: int = res.json()["data"]["affected"]
    return affected


def new_item(
    client: TestClient,
    owner: dict[str, str],
    items: list[str],
    test_db: psycopg.Connection[Any],
    recorded: timedelta,
    status: ItemStatus = "claiming",
    **fields: Any,
) -> str:
    """登錄一件物品，record_time 改為 EARLY + recorded，再把狀態改為 status。"""
    body = {
        "name": "測試物品",
        "type_id": SELL_TYPE,
        "found_time": (datetime.now(TAIPEI) - DAY).isoformat(),
        "found_building_id": "BD014",
        **fields,
    }
    res = client.post("/api/authority/items", headers=owner, json=body)
    assert res.status_code == 201, res.json()
    item_id: str = res.json()["data"]["item_id"]
    items.append(item_id)
    test_db.execute(
        "UPDATE item SET record_time = %s, found_time = %s WHERE item_id = %s",
        (EARLY + recorded, EARLY + recorded - DAY, item_id),
    )
    if status != "claiming":
        with db.transaction() as cur:
            change_status(cur, item_id, status)
    return item_id


def history_count(test_db: psycopg.Connection[Any]) -> int:
    row = test_db.execute("SELECT COUNT(*) FROM item_status").fetchone()
    assert row is not None
    count: int = row[0]
    return count


# ---------- overdue_items ----------


def test_overdue_items_moves_items_past_deadlines(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    items: list[str],
    test_db: psycopg.Connection[Any],
) -> None:
    def item(type_id: str, recorded: timedelta, status: ItemStatus = "claiming") -> str:
        return new_item(client, owner, items, test_db, recorded, status, type_id=type_id)

    # EARLY 為 2025-07-01 12:00。claim_deadline = 登記日 + 11 天的 00:00，
    # preserve_deadline = claim_deadline + 30 天
    sell_overdue = item(SELL_TYPE, -11 * DAY)  # 06-20 12:00 登記，07-01 00:00 逾期
    sell_late_same_day = item(SELL_TYPE, -11 * DAY + 11 * HOUR)  # 06-20 23:00 登記，同樣 07-01
    pending_overdue = item(PENDING_TYPE, -11 * DAY)
    discard_overdue = item(DISCARD_TYPE, -181 * DAY)
    # 排程停擺後補跑：招領與保存期限都已過（05-20 登記，保存期限 06-30 00:00）
    sell_past_preserve = item(SELL_TYPE, -42 * DAY)
    pending_past_preserve = item(PENDING_TYPE, -42 * DAY)
    overdue_past_preserve = item(SELL_TYPE, -42 * DAY, "overdue_pending")
    # 06-21 01:00 登記，07-02 00:00 才逾期
    sell_in_time = item(SELL_TYPE, -10 * DAY - 11 * HOUR)
    discard_in_time = item(DISCARD_TYPE, -11 * DAY)
    overdue_in_time = item(SELL_TYPE, -11 * DAY, "overdue_pending")
    # 販售中、已領回的物品不處理，即使已超過期限
    selling = item(SELL_TYPE, -42 * DAY, "selling")
    pending_sale = item(SELL_TYPE, -42 * DAY, "pending_sale")
    reclaimed = item(SELL_TYPE, -42 * DAY, "reclaimed")

    before = {i: history(test_db, i) for i in items}
    assert run_at_early(client, admin, "overdue_items") == 7

    added: dict[str, list[str]] = {
        sell_overdue: ["overdue_pending"],
        sell_late_same_day: ["overdue_pending"],
        pending_overdue: ["overdue_pending"],
        discard_overdue: ["waiting_disposal"],
        # sell、pending 不直接跳到 waiting_disposal：先轉 overdue_pending，歷程兩筆
        sell_past_preserve: ["overdue_pending", "waiting_disposal"],
        pending_past_preserve: ["overdue_pending", "waiting_disposal"],
        overdue_past_preserve: ["waiting_disposal"],
    }
    for item_id, statuses in added.items():
        assert current_status(test_db, item_id) == statuses[-1], item_id
        assert history(test_db, item_id) == before[item_id] + statuses, item_id
    for item_id in (
        sell_in_time, discard_in_time, overdue_in_time, selling, pending_sale, reclaimed,
    ):  # fmt: skip
        assert history(test_db, item_id) == before[item_id], item_id

    # 重複執行沒有變更，也不新增歷程
    count = history_count(test_db)
    assert run_at_early(client, admin, "overdue_items") == 0
    assert history_count(test_db) == count


def test_overdue_items_rechecks_status_after_locking_item(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    items: list[str],
    test_db: psycopg.Connection[Any],
) -> None:
    """排程查出候選後，物品在鎖住期間被登記領回：排程等鎖，鎖到後看到 reclaimed，不轉為逾期。"""
    item_id = new_item(client, owner, items, test_db, -11 * DAY)
    url = get_test_database_url()
    assert url
    result: dict[str, Any] = {}

    def run() -> None:
        result["res"] = post_run(client, admin, "overdue_items", EARLY)

    with psycopg.connect(url) as blocker:
        blocker.execute("SELECT 1 FROM item WHERE item_id = %s FOR UPDATE", (item_id,))
        worker = threading.Thread(target=run)
        worker.start()
        wait_for_lock_waiters(test_db, 1)
        blocker.execute(
            "INSERT INTO item_status (item_id, last_update_time, status)"
            " VALUES (%s, clock_timestamp(), 'reclaimed')",
            (item_id,),
        )
        blocker.execute(
            "UPDATE item SET current_status = 'reclaimed' WHERE item_id = %s", (item_id,)
        )
        blocker.commit()
        worker.join(timeout=10)

    assert result["res"].status_code == 200, result["res"].json()
    assert result["res"].json()["data"]["affected"] == 0
    assert current_status(test_db, item_id) == "reclaimed"
    assert history(test_db, item_id)[-1] == "reclaimed"


# ---------- expire_tracks ----------


def track_status(test_db: psycopg.Connection[Any], track_id: str) -> str:
    row = test_db.execute(
        "SELECT status FROM member_track WHERE track_id = %s", (track_id,)
    ).fetchone()
    assert row is not None
    status: str = row[0]
    return status


def track(
    client: TestClient,
    test_db: psycopg.Connection[Any],
    member: dict[str, str],
    created: timedelta = -10 * DAY,
    expires: timedelta = 10 * DAY,
    status: str = "active",
    **conditions: Any,
) -> str:
    """建立追蹤，created_at、expires_at 改為 EARLY + created、EARLY + expires。

    conditions 未指定的條件為空陣列（不限制）。
    """
    body: dict[str, Any] = {"type_ids": [], "building_ids": [], "keywords": [], "colors": []}
    track_id: str = create_track(client, member, **{**body, **conditions})["track_id"]
    set_track(
        test_db,
        track_id,
        created_at=(EARLY + created).isoformat(),
        expires_at=(EARLY + expires).isoformat(),
        status=status,
    )
    return track_id


def test_expire_tracks_expires_active_and_paused_tracks_past_expiry(
    client: TestClient, admin: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    _, member = new_member(client)

    def expiring(expires: timedelta, status: str = "active") -> str:
        # 不會符合任何物品的關鍵字：之後的 notify_tracks 測試不受這些追蹤影響
        return track(client, test_db, member, expires=expires, status=status, keywords=["到期測試"])

    active_past = expiring(-HOUR)
    paused_past = expiring(-HOUR, "paused")
    at_expiry = expiring(timedelta(0))  # 到期時間與 now 相同即到期
    found_past = expiring(-HOUR, "found")
    active_future = expiring(HOUR)
    paused_future = expiring(HOUR, "paused")

    assert run_at_early(client, admin, "expire_tracks") == 3
    for track_id in (active_past, paused_past, at_expiry):
        assert track_status(test_db, track_id) == "expired"
    assert track_status(test_db, found_past) == "found"
    assert track_status(test_db, active_future) == "active"
    assert track_status(test_db, paused_future) == "paused"

    assert run_at_early(client, admin, "expire_tracks") == 0


# ---------- notify_tracks ----------


@pytest.fixture
def sent_mails(monkeypatch: pytest.MonkeyPatch) -> list[Mail]:
    """攔截 notify_tracks 要寄出的信。"""
    mails: list[Mail] = []

    def capture(batch: list[Mail]) -> int:
        mails.extend(batch)
        return len(batch)

    monkeypatch.setattr(jobs, "send_mails", capture)
    return mails


def notifications(test_db: psycopg.Connection[Any], *track_ids: str) -> set[tuple[str, str]]:
    rows = test_db.execute(
        "SELECT track_id, item_id FROM notification WHERE track_id = ANY(%s)", (list(track_ids),)
    ).fetchall()
    return {(r[0], r[1]) for r in rows}


def test_notify_tracks_matches_new_items_against_active_tracks(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    items: list[str],
    test_db: psycopg.Connection[Any],
    sent_mails: list[Mail],
) -> None:
    member_id, member = new_member(client)
    _, deleted_member = new_member(client)

    def item(recorded: timedelta = -HOUR, status: ItemStatus = "claiming", **fields: Any) -> str:
        return new_item(client, owner, items, test_db, recorded, status, **fields)

    umbrella = item(
        name="雨傘",
        type_id="TYPE18",
        description="黑色 FOLDING 傘",
        colors=["白色", "黑色"],
        found_building_id="BD014",
    )
    bottle = item(name="水壺", type_id="TYPE17", found_building_id="BD014")
    too_old = item(recorded=-25 * HOUR)  # 超過 24 小時，屬於之前的排程
    before_track = item(recorded=-3 * HOUR)  # 在 any_item 建立之前登記
    reclaimed = item(status="reclaimed")  # 已不是 claiming
    future = item(recorded=HOUR)  # 晚於 now

    # 四種條件全部符合；關鍵字不分大小寫比對 description；物品的任一顏色符合即可
    exact = track(
        client,
        test_db,
        member,
        type_ids=["TYPE18", "TYPE17"],
        building_ids=["BD014"],
        keywords=["folding"],
        colors=["黑色"],
    )
    any_item = track(client, test_db, member, created=-2 * HOUR)  # 空條件：不限制
    wrong_type = track(client, test_db, member, type_ids=["TYPE16"])
    wrong_color = track(client, test_db, member, type_ids=["TYPE18"], colors=["紅色"])
    wrong_keyword = track(client, test_db, member, keywords=["折疊"])
    paused = track(client, test_db, member, status="paused")
    past_expiry = track(client, test_db, member, expires=-HOUR)  # 尚未被 expire_tracks 處理
    of_deleted = track(client, test_db, deleted_member)
    test_db.execute(
        "UPDATE users SET status = 'deleted' WHERE user_id = ("
        " SELECT user_id FROM member_track WHERE track_id = %s)",
        (of_deleted,),
    )
    all_tracks = (
        exact, any_item, wrong_type, wrong_color, wrong_keyword, paused, past_expiry, of_deleted,
    )  # fmt: skip

    assert run_at_early(client, admin, "notify_tracks") == 3
    assert notifications(test_db, *all_tracks) == {
        (exact, umbrella),
        (any_item, umbrella),
        (any_item, bottle),
    }
    for item_id in (too_old, before_track, reclaimed, future):
        assert (any_item, item_id) not in notifications(test_db, any_item)

    row = test_db.execute(
        "SELECT DISTINCT notify_date FROM notification WHERE track_id = ANY(%s)",
        ([exact, any_item],),
    ).fetchall()
    assert row == [(EARLY,)]

    # 每位會員一封信，列出這次所有符合的物品
    email = test_db.execute("SELECT email FROM users WHERE user_id = %s", (member_id,)).fetchone()
    assert email is not None
    [mail] = sent_mails
    assert mail.to == email[0]
    assert "3 件" in mail.subject
    assert umbrella in mail.body and bottle in mail.body

    # 會員在追蹤詳情看到通知
    res = client.get(f"/api/me/tracks/{any_item}/notifications", headers=member)
    assert {n["item"]["item_id"] for n in res.json()["data"]} == {umbrella, bottle}

    # 同一追蹤與物品不重複通知，也不再寄信
    assert run_at_early(client, admin, "notify_tracks") == 0
    assert len(sent_mails) == 1

    # 不限制條件的追蹤會符合之後測試登記的所有物品，結束前暫停
    set_track(test_db, any_item, status="paused")


def test_notification_is_kept_when_mail_fails(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    items: list[str],
    test_db: psycopg.Connection[Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 本機的 port 1 沒有服務，SMTP 連線被拒
    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_host", "127.0.0.1")
    monkeypatch.setattr(settings, "smtp_port", 1)
    monkeypatch.setattr(settings, "smtp_starttls", False)

    _, member = new_member(client)
    item_id = new_item(client, owner, items, test_db, -HOUR, name="寄信失敗測試")
    track_id = track(client, test_db, member, keywords=["寄信失敗測試"])

    assert run_at_early(client, admin, "notify_tracks") == 1
    assert notifications(test_db, track_id) == {(track_id, item_id)}


def test_notify_tracks_locks_items_before_tracks(
    client: TestClient,
    admin: dict[str, str],
    owner: dict[str, str],
    items: list[str],
    test_db: psycopg.Connection[Any],
    sent_mails: list[Mail],
) -> None:
    """登記領回先鎖物品、再於 mark_found 鎖會員的追蹤。物品被鎖住時，notify_tracks 在鎖物品處
    等待、尚未碰追蹤：此時另一條連線仍能立即鎖住追蹤（NOWAIT 不報錯）。順序相反時兩邊會互相 deadlock。"""
    _, member = new_member(client)
    first = new_item(client, owner, items, test_db, -HOUR, name="鎖定順序測試一")
    second = new_item(client, owner, items, test_db, -HOUR, name="鎖定順序測試二")
    track_id = track(client, test_db, member, keywords=["鎖定順序測試"])

    url = get_test_database_url()
    assert url
    result: dict[str, Any] = {}

    def run() -> None:
        result["res"] = post_run(client, admin, "notify_tracks", EARLY)

    with psycopg.connect(url) as blocker:
        # 鎖住編號較大的物品：排程依 item_id 順序鎖定時，會先鎖到 first 再在 second 等待
        blocker.execute("SELECT 1 FROM item WHERE item_id = %s FOR UPDATE", (second,))
        worker = threading.Thread(target=run)
        worker.start()
        wait_for_lock_waiters(test_db, 1)
        blocker.execute(
            "SELECT 1 FROM member_track WHERE track_id = %s FOR UPDATE NOWAIT", (track_id,)
        )
        blocker.commit()
        worker.join(timeout=10)

    assert result["res"].status_code == 200, result["res"].json()
    assert result["res"].json()["data"]["affected"] == 2
    assert notifications(test_db, track_id) == {(track_id, first), (track_id, second)}
