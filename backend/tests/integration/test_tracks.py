"""失物追蹤（api.md 第 5 節）：/api/me/tracks。

追蹤由測試註冊的 Member 以 API 建立；通知由排程 notify_tracks 產生（test_item_track_jobs.py），
這裡以 test_db 直接寫入 notification，以指定的通知時間驗證列表的排序與格式。
"""

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from .test_auth import bearer, login_seed_user, register
from .test_authority_sessions import assert_error


def new_member(client: TestClient) -> tuple[str, dict[str, str]]:
    account = register(client)
    return account["user"]["user_id"], bearer(account["token"])


@pytest.fixture
def member(client: TestClient) -> dict[str, str]:
    return new_member(client)[1]


def track_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type_ids": ["TYPE18"],
        "building_ids": ["BD014"],
        "keywords": ["雨傘", "折疊"],
        "colors": ["黑色", "藍黑色"],
        "duration_days": 30,
    }
    body.update(overrides)
    return body


def create_track(client: TestClient, headers: dict[str, str], **overrides: Any) -> Any:
    res = client.post("/api/me/tracks", headers=headers, json=track_body(**overrides))
    assert res.status_code == 201, res.json()
    return res.json()["data"]


# ---------- 建立 ----------


def test_member_creates_track_with_conditions(client: TestClient, member: dict[str, str]) -> None:
    track = create_track(client, member)

    assert track["track_id"].startswith("TRACK")
    assert track["types"] == [{"type_id": "TYPE18", "name": "雨傘"}]
    assert track["buildings"] == [{"building_id": "BD014", "name": "總圖書館"}]
    assert sorted(track["keywords"]) == ["折疊", "雨傘"]
    assert track["colors"] == ["黑色", "藍黑色"]
    assert track["status"] == "active"
    assert track["notified_count"] == 0
    assert track["recent_notifications"] == []
    created = datetime.fromisoformat(track["created_at"])
    assert created.utcoffset() == timedelta(hours=8)
    # 建立日（臺北）+ 30 + 1 天的 00:00，例如 11/24 建立 → 12/25 00:00
    expected = (created.date() + timedelta(days=31)).isoformat() + "T00:00:00+08:00"
    assert track["expires_at"] == expected


def test_empty_conditions_mean_no_restriction(client: TestClient, member: dict[str, str]) -> None:
    track = create_track(client, member, type_ids=[], building_ids=[], keywords=[], colors=[])
    assert (track["types"], track["buildings"], track["keywords"], track["colors"]) == (
        [],
        [],
        [],
        [],
    )


def test_duplicate_values_are_stored_once(client: TestClient, member: dict[str, str]) -> None:
    track = create_track(
        client,
        member,
        type_ids=["TYPE18", "TYPE18"],
        keywords=[" 雨傘 ", "雨傘"],
        colors=["黑色", "黑色"],
    )
    assert track["types"] == [{"type_id": "TYPE18", "name": "雨傘"}]
    assert track["keywords"] == ["雨傘"]
    assert track["colors"] == ["黑色"]


@pytest.mark.parametrize("days", [0, 181, "30", 1.5])
def test_duration_days_must_be_integer_from_1_to_180(
    client: TestClient, member: dict[str, str], days: Any
) -> None:
    res = client.post("/api/me/tracks", headers=member, json=track_body(duration_days=days))
    assert_error(res, 422, "VALIDATION_FAILED")
    assert "duration_days" in res.json()["errors"]


def test_unknown_references_are_all_reported(client: TestClient, member: dict[str, str]) -> None:
    res = client.post(
        "/api/me/tracks",
        headers=member,
        json=track_body(type_ids=["TYPE99"], building_ids=["BD999"], colors=["黑色", "不存在色"]),
    )
    assert_error(res, 422, "VALIDATION_FAILED")
    errors = res.json()["errors"]
    assert errors["type_ids"] == ["找不到類別：TYPE99"]
    assert errors["building_ids"] == ["找不到建築物：BD999"]
    assert errors["colors"] == ["找不到顏色：不存在色"]


def test_blank_keyword_is_rejected(client: TestClient, member: dict[str, str]) -> None:
    res = client.post("/api/me/tracks", headers=member, json=track_body(keywords=["  "]))
    assert_error(res, 422, "VALIDATION_FAILED")
    assert "keywords" in res.json()["errors"]


def test_only_members_can_use_tracks(client: TestClient, test_db: psycopg.Connection[Any]) -> None:
    assert_error(client.get("/api/me/tracks"), 401, "UNAUTHORIZED")
    authority = bearer(login_seed_user(client, test_db, "USER0049"))
    assert_error(
        client.post("/api/me/tracks", headers=authority, json=track_body()), 403, "FORBIDDEN"
    )


# ---------- 列表與詳情 ----------


def test_list_shows_only_own_tracks_newest_first(
    client: TestClient, test_db: psycopg.Connection[Any]
) -> None:
    _, headers = new_member(client)
    first = create_track(client, headers)["track_id"]
    second = create_track(client, headers)["track_id"]
    create_track(client, new_member(client)[1])  # 他人的追蹤不出現
    test_db.execute(
        "UPDATE member_track SET created_at = created_at - INTERVAL '1 day' WHERE track_id = %s",
        (second,),
    )

    res = client.get("/api/me/tracks", headers=headers)
    assert res.status_code == 200, res.json()
    assert [t["track_id"] for t in res.json()["data"]] == [first, second]
    assert res.json()["meta"]["total"] == 2


def test_list_filters_by_status(client: TestClient, test_db: psycopg.Connection[Any]) -> None:
    _, headers = new_member(client)
    active = create_track(client, headers)["track_id"]
    paused = create_track(client, headers)["track_id"]
    test_db.execute("UPDATE member_track SET status = 'paused' WHERE track_id = %s", (paused,))

    def listed(**params: Any) -> list[str]:
        res = client.get("/api/me/tracks", headers=headers, params=params)
        assert res.status_code == 200, res.json()
        return sorted(t["track_id"] for t in res.json()["data"])

    assert listed(status="active") == [active]
    assert listed(status="paused") == [paused]
    assert listed(status="all") == sorted([active, paused])
    assert_error(
        client.get("/api/me/tracks", headers=headers, params={"status": "x"}),
        422,
        "VALIDATION_FAILED",
    )


def test_get_own_track(client: TestClient, member: dict[str, str]) -> None:
    track = create_track(client, member)
    res = client.get(f"/api/me/tracks/{track['track_id']}", headers=member)
    assert res.status_code == 200, res.json()
    assert res.json()["data"] == track


def test_other_members_track_is_forbidden_and_missing_is_404(
    client: TestClient, member: dict[str, str]
) -> None:
    other = create_track(client, new_member(client)[1])["track_id"]
    for method, suffix, body in [
        ("GET", "", None),
        ("GET", "/notifications", None),
        ("PUT", "", track_body()),
        ("PUT", "/status", {"status": "paused"}),
        ("DELETE", "", None),
    ]:
        res = client.request(method, f"/api/me/tracks/{other}{suffix}", headers=member, json=body)
        assert_error(res, 403, "FORBIDDEN")
        res = client.request(method, f"/api/me/tracks/TRACK9999{suffix}", headers=member, json=body)
        assert_error(res, 404, "NOT_FOUND")


# ---------- 通知 ----------

_notification_serial = iter(range(900001, 999999))


def notify(
    test_db: psycopg.Connection[Any], track_id: str, items: list[tuple[str, str]]
) -> list[str]:
    """直接寫入通知，items 為 (item_id, 臺北時間)，回傳 notification_id。"""
    ids = []
    for item_id, at in items:
        notification_id = f"NOTI{next(_notification_serial)}"
        test_db.execute(
            "INSERT INTO notification (notification_id, track_id, item_id, notify_date)"
            " VALUES (%s, %s, %s, %s::timestamp AT TIME ZONE 'Asia/Taipei')",
            (notification_id, track_id, item_id, at),
        )
        ids.append(notification_id)
    return ids


def seed_item_ids(test_db: psycopg.Connection[Any], n: int) -> list[str]:
    rows = test_db.execute("SELECT item_id FROM item ORDER BY item_id LIMIT %s", (n,)).fetchall()
    return [str(r[0]) for r in rows]


def test_track_shows_count_and_five_most_recent_notifications(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    track_id = create_track(client, member)["track_id"]
    items = seed_item_ids(test_db, 7)
    # 第 3、4 筆同一時間：以 notification_id 新到舊排序
    times = [
        "2026-11-01 18:00",
        "2026-11-02 18:00",
        "2026-11-03 18:00",
        "2026-11-03 18:00",
        "2026-11-05 18:00",
        "2026-11-06 18:00",
        "2026-11-07 18:00",
    ]
    ids = notify(test_db, track_id, list(zip(items, times)))

    track = client.get(f"/api/me/tracks/{track_id}", headers=member).json()["data"]
    assert track["notified_count"] == 7
    recent = track["recent_notifications"]
    assert [n["notification_id"] for n in recent] == [ids[6], ids[5], ids[4], ids[3], ids[2]]
    assert recent[0]["notify_date"] == "2026-11-07T18:00:00+08:00"
    name = test_db.execute("SELECT name FROM item WHERE item_id = %s", (items[6],)).fetchone()
    assert name is not None
    assert recent[0]["item"] == {"item_id": items[6], "name": name[0]}

    listed = client.get("/api/me/tracks", headers=member).json()["data"]
    assert next(t for t in listed if t["track_id"] == track_id) == track


def test_notifications_are_paged_newest_first_with_item_summary(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    track_id = create_track(client, member)["track_id"]
    items = seed_item_ids(test_db, 3)
    ids = notify(
        test_db,
        track_id,
        list(zip(items, ["2026-11-01 18:00", "2026-11-03 18:00", "2026-11-02 18:00"])),
    )

    res = client.get(
        f"/api/me/tracks/{track_id}/notifications", headers=member, params={"page_size": 2}
    )
    assert res.status_code == 200, res.json()
    body = res.json()
    assert [n["notification_id"] for n in body["data"]] == [ids[1], ids[2]]
    assert body["meta"]["total"] == 3
    first = body["data"][0]
    assert first["notify_date"] == "2026-11-03T18:00:00+08:00"
    item = client.get(f"/api/items/{items[1]}").json()["data"]
    summary = {k: v for k, v in item.items() if k not in ("description", "location_description")}
    assert first["item"] == summary


# ---------- 修改 ----------


def set_track(test_db: psycopg.Connection[Any], track_id: str, **columns: str) -> None:
    """直接改追蹤的欄位（例如 created_at 的時間點、排程才會設定的狀態）。"""
    for column, value in columns.items():
        test_db.execute(
            sql.SQL("UPDATE member_track SET {} = %s WHERE track_id = %s").format(
                sql.Identifier(column)
            ),
            (value, track_id),
        )


def put_track(client: TestClient, headers: dict[str, str], track_id: str, **overrides: Any) -> Any:
    return client.put(f"/api/me/tracks/{track_id}", headers=headers, json=track_body(**overrides))


def test_update_replaces_conditions_and_keeps_notifications(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    track = create_track(client, member)
    notify(test_db, track["track_id"], [(seed_item_ids(test_db, 1)[0], "2026-11-01 18:00")])

    res = put_track(
        client,
        member,
        track["track_id"],
        type_ids=["TYPE01"],
        building_ids=[],
        keywords=["錢包"],
        colors=["紅色"],
        duration_days=30,
    )
    assert res.status_code == 200, res.json()
    updated = res.json()["data"]
    assert updated["types"] == [{"type_id": "TYPE01", "name": "現金"}]
    assert updated["buildings"] == []
    assert updated["keywords"] == ["錢包"]
    assert updated["colors"] == ["紅色"]
    assert updated["notified_count"] == 1
    assert updated["created_at"] == track["created_at"]
    assert updated["status"] == "active"


@pytest.mark.parametrize(
    ("created_at", "expires_at"),
    [
        # 臺北 1/1 23:30 建立、10 天 → 1/12 00:00
        ("2099-01-01T23:30:00+08:00", "2099-01-12T00:00:00+08:00"),
        # UTC 1/1 16:30 為臺北 1/2 00:30，建立日是 1/2 → 1/13 00:00
        ("2099-01-01T16:30:00+00:00", "2099-01-13T00:00:00+08:00"),
    ],
)
def test_update_computes_expiry_from_original_creation_day_in_taipei(
    client: TestClient,
    member: dict[str, str],
    test_db: psycopg.Connection[Any],
    created_at: str,
    expires_at: str,
) -> None:
    track_id = create_track(client, member)["track_id"]
    # 先把 expires_at 移到建立時間之後，否則違反 expires_at > created_at
    set_track(test_db, track_id, expires_at="2099-12-31T00:00:00+08:00", created_at=created_at)

    res = put_track(client, member, track_id, duration_days=10)
    assert res.status_code == 200, res.json()
    assert res.json()["data"]["expires_at"] == expires_at


@pytest.mark.parametrize("status", ["expired", "found"])
def test_expired_or_found_track_cannot_be_updated(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any], status: str
) -> None:
    track_id = create_track(client, member)["track_id"]
    set_track(test_db, track_id, status=status)
    assert_error(put_track(client, member, track_id), 409, "TRACK_EXPIRED")


def test_track_past_expiry_counts_as_expired_before_the_job_runs(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    track_id = create_track(client, member)["track_id"]
    set_track(
        test_db,
        track_id,
        created_at="2025-12-01T00:00:00+08:00",
        expires_at="2026-01-01T00:00:00+08:00",
    )
    assert_error(put_track(client, member, track_id, duration_days=180), 409, "TRACK_EXPIRED")


def test_update_cannot_shorten_expiry_into_the_past(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    track = create_track(client, member)
    set_track(test_db, track["track_id"], created_at="2026-01-01T12:00:00+08:00")

    res = put_track(client, member, track["track_id"], duration_days=7)
    assert_error(res, 422, "VALIDATION_FAILED")
    assert "duration_days" in res.json()["errors"]
    # 整筆 rollback：條件與到期時間不變
    after = client.get(f"/api/me/tracks/{track['track_id']}", headers=member).json()["data"]
    assert after["expires_at"] == track["expires_at"]


# ---------- 暫停與恢復 ----------


def put_status(client: TestClient, headers: dict[str, str], track_id: str, status: str) -> Any:
    return client.put(f"/api/me/tracks/{track_id}/status", headers=headers, json={"status": status})


def test_pause_and_resume(client: TestClient, member: dict[str, str]) -> None:
    track_id = create_track(client, member)["track_id"]

    res = put_status(client, member, track_id, "paused")
    assert res.status_code == 200, res.json()
    assert res.json()["data"]["status"] == "paused"

    res = put_status(client, member, track_id, "active")
    assert res.status_code == 200, res.json()
    assert res.json()["data"]["status"] == "active"


@pytest.mark.parametrize("status", ["expired", "found"])
def test_expired_or_found_track_cannot_be_resumed_or_paused(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any], status: str
) -> None:
    track_id = create_track(client, member)["track_id"]
    set_track(test_db, track_id, status=status)
    assert_error(put_status(client, member, track_id, "active"), 409, "TRACK_EXPIRED")
    assert_error(put_status(client, member, track_id, "paused"), 409, "TRACK_EXPIRED")


@pytest.mark.parametrize("status", ["expired", "found", "x"])
def test_status_can_only_be_set_to_active_or_paused(
    client: TestClient, member: dict[str, str], status: str
) -> None:
    track_id = create_track(client, member)["track_id"]
    res = put_status(client, member, track_id, status)
    assert_error(res, 422, "VALIDATION_FAILED")
    assert "status" in res.json()["errors"]


# ---------- 刪除 ----------


@pytest.mark.parametrize("status", ["active", "found"])
def test_delete_removes_track_and_its_notifications(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any], status: str
) -> None:
    track_id = create_track(client, member)["track_id"]
    set_track(test_db, track_id, status=status)
    notify(test_db, track_id, [(seed_item_ids(test_db, 1)[0], "2026-11-01 18:00")])

    res = client.delete(f"/api/me/tracks/{track_id}", headers=member)
    assert res.status_code == 200, res.json()
    assert res.json()["data"] is None
    assert_error(client.get(f"/api/me/tracks/{track_id}", headers=member), 404, "NOT_FOUND")
    remaining = test_db.execute(
        "SELECT COUNT(*) FROM notification WHERE track_id = %s", (track_id,)
    ).fetchone()
    assert remaining == (0,)


def test_notify_date_is_formatted_the_same_in_track_and_notification_list(
    client: TestClient, member: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    track_id = create_track(client, member)["track_id"]
    notify(test_db, track_id, [(seed_item_ids(test_db, 1)[0], "2026-11-07 18:00:00.12")])

    track = client.get(f"/api/me/tracks/{track_id}", headers=member).json()["data"]
    listed = client.get(f"/api/me/tracks/{track_id}/notifications", headers=member).json()["data"]
    assert track["recent_notifications"][0]["notify_date"] == listed[0]["notify_date"]
    assert listed[0]["notify_date"] == "2026-11-07T18:00:00.120000+08:00"
