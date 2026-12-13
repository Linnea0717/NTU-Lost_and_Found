"""認領碼與找回紀錄（api.md 第 5 節、7.1）：/api/me/claim-code、/api/me/reclaimed，
以及登記領回時以認領碼連結會員、把符合的追蹤設為 found。

物品由 USER0049（總圖一樓服務台）以 API 登錄，模組結束時刪除；會員與追蹤由測試註冊與建立。
"""

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend.app.claim_codes import issue_claim_code
from backend.app.timezone import TAIPEI

from . import test_authority_items
from .test_auth import bearer, login_seed_user
from .test_authority_sessions import assert_error
from .test_tracks import new_member, set_track

OWNER_ID = test_authority_items.OWNER_ID
# 物品：黑色折疊傘，TYPE18，BD014，顏色黑色、灰色（test_authority_items.NEW_ITEM）
DESCRIPTION = "握把有 NTU Logo 貼紙"

RECLAIM = {
    "claimant_name": "王小明",
    "claimant_phone_number": "0912345678",
    "reclaimed_time": "2026-11-24T15:00",
}

NO_CONDITIONS: dict[str, Any] = {"type_ids": [], "building_ids": [], "keywords": [], "colors": []}


@pytest.fixture(scope="module")
def owner(client: TestClient, test_db: psycopg.Connection[Any]) -> dict[str, str]:
    return bearer(login_seed_user(client, test_db, OWNER_ID))


@pytest.fixture(scope="module")
def created(test_db: psycopg.Connection[Any]) -> Iterator[list[str]]:
    """同 test_authority_items.created：模組結束時刪除登錄過的物品與領回紀錄。"""
    item_ids: list[str] = []
    yield item_ids
    test_db.execute("DELETE FROM item_reclaimed WHERE item_id = ANY(%s)", (item_ids,))
    test_db.execute("DELETE FROM item WHERE item_id = ANY(%s)", (item_ids,))


def create_item(
    client: TestClient, owner: dict[str, str], created: list[str], **overrides: Any
) -> str:
    data = test_authority_items.create_item(
        client, owner, created, **{"description": DESCRIPTION, **overrides}
    )
    item_id: str = data["item_id"]
    return item_id


def claim_code(client: TestClient, headers: dict[str, str]) -> Any:
    res = client.post("/api/me/claim-code", headers=headers)
    assert res.status_code == 200, res.json()
    return res.json()["data"]


def reclaim(client: TestClient, owner: dict[str, str], item_id: str, **extra: Any) -> Any:
    return client.post(
        f"/api/authority/items/{item_id}/reclaim", headers=owner, json={**RECLAIM, **extra}
    )


def track_with(client: TestClient, headers: dict[str, str], **conditions: Any) -> str:
    body = {**NO_CONDITIONS, **conditions, "duration_days": 30}
    res = client.post("/api/me/tracks", headers=headers, json=body)
    assert res.status_code == 201, res.json()
    track_id: str = res.json()["data"]["track_id"]
    return track_id


def track_status(client: TestClient, headers: dict[str, str], track_id: str) -> str:
    res = client.get(f"/api/me/tracks/{track_id}", headers=headers)
    assert res.status_code == 200, res.json()
    status: str = res.json()["data"]["status"]
    return status


def item_state(test_db: psycopg.Connection[Any], item_id: str) -> tuple[Any, ...]:
    """(current_status, 狀態歷程筆數, 領回紀錄筆數)。"""
    row = test_db.execute(
        """
        SELECT i.current_status,
               (SELECT COUNT(*) FROM item_status WHERE item_id = i.item_id),
               (SELECT COUNT(*) FROM item_reclaimed WHERE item_id = i.item_id)
        FROM item AS i WHERE i.item_id = %s
        """,
        (item_id,),
    ).fetchone()
    assert row is not None
    return tuple(row)


# ---------- 取得認領碼 ----------


def test_member_gets_six_digit_code_valid_for_current_window(client: TestClient) -> None:
    user_id, member = new_member(client)
    before = datetime.now(TAIPEI)
    data = claim_code(client, member)

    assert data["user_id"] == user_id
    assert len(data["claim_code"]) == 6 and data["claim_code"].isdigit()
    expires_at = datetime.fromisoformat(data["expires_at"])
    assert expires_at.utcoffset() == timedelta(hours=8)
    assert before + timedelta(minutes=10) < expires_at <= before + timedelta(minutes=20)
    assert expires_at.minute % 10 == 0 and expires_at.second == 0


def test_repeated_requests_in_window_return_same_code(client: TestClient) -> None:
    user_id, member = new_member(client)
    first = claim_code(client, member)
    second = claim_code(client, member)
    if second["expires_at"] == first["expires_at"]:  # 兩次呼叫之間剛好跨過區間邊界時不比較
        assert second == first
    assert second["claim_code"] == issue_claim_code(
        user_id, now=datetime.fromisoformat(second["expires_at"]) - timedelta(minutes=15)
    )[0]


def test_only_members_get_claim_codes(
    client: TestClient, owner: dict[str, str], test_db: psycopg.Connection[Any]
) -> None:
    admin = bearer(login_seed_user(client, test_db, "USER7777"))
    for headers in (owner, admin):
        assert_error(client.post("/api/me/claim-code", headers=headers), 403, "FORBIDDEN")
    assert_error(client.post("/api/me/claim-code"), 401, "UNAUTHORIZED")


# ---------- 登記領回時驗證認領碼 ----------


def test_valid_code_links_reclaim_to_member(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    user_id, member = new_member(client)
    item_id = create_item(client, owner, created)
    code = claim_code(client, member)["claim_code"]

    res = reclaim(client, owner, item_id, claimant_user_id=user_id, claim_code=code)
    assert res.status_code == 200, res.json()
    data = res.json()["data"]
    assert data["current_status"] == "reclaimed"
    assert data["reclaimed"]["claimant_user_id"] == user_id


def test_reclaim_without_code_has_no_claimant_user(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    item_id = create_item(client, owner, created)
    res = reclaim(client, owner, item_id, claimant_user_id="", claim_code="  ")
    assert res.status_code == 200, res.json()
    assert res.json()["data"]["reclaimed"]["claimant_user_id"] is None


@pytest.mark.parametrize("missing", ["claimant_user_id", "claim_code"])
def test_user_id_and_code_must_be_given_together(
    client: TestClient,
    owner: dict[str, str],
    created: list[str],
    test_db: psycopg.Connection[Any],
    missing: str,
) -> None:
    user_id, member = new_member(client)
    item_id = create_item(client, owner, created)
    pair = {"claimant_user_id": user_id, "claim_code": claim_code(client, member)["claim_code"]}
    del pair[missing]

    res = reclaim(client, owner, item_id, **pair)
    assert_error(res, 422, "VALIDATION_FAILED")
    assert missing in res.json()["errors"]
    assert item_state(test_db, item_id) == ("claiming", 1, 0)


def test_wrong_or_other_members_code_is_rejected_and_nothing_written(
    client: TestClient, owner: dict[str, str], created: list[str], test_db: psycopg.Connection[Any]
) -> None:
    user_id, member = new_member(client)
    other_id, other = new_member(client)
    track_id = track_with(client, member)
    item_id = create_item(client, owner, created)
    code = claim_code(client, member)["claim_code"]
    wrong = f"{(int(code) + 1) % 1_000_000:06d}"

    for pair in (
        {"claimant_user_id": user_id, "claim_code": wrong},
        {"claimant_user_id": other_id, "claim_code": code},  # 他人的碼
        {"claimant_user_id": "USER9999", "claim_code": code},  # 不存在的會員
        {"claimant_user_id": user_id, "claim_code": "abcdef"},
    ):
        assert_error(reclaim(client, owner, item_id, **pair), 422, "CLAIM_CODE_INVALID")

    assert item_state(test_db, item_id) == ("claiming", 1, 0)
    assert track_status(client, member, track_id) == "active"


def test_code_from_previous_window_is_accepted(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    user_id, _ = new_member(client)
    item_id = create_item(client, owner, created)
    code, _ = issue_claim_code(user_id, now=datetime.now(TAIPEI) - timedelta(minutes=10))

    res = reclaim(client, owner, item_id, claimant_user_id=user_id, claim_code=code)
    assert res.status_code == 200, res.json()
    assert res.json()["data"]["reclaimed"]["claimant_user_id"] == user_id


def test_expired_code_is_rejected(
    client: TestClient, owner: dict[str, str], created: list[str], test_db: psycopg.Connection[Any]
) -> None:
    user_id, _ = new_member(client)
    item_id = create_item(client, owner, created)
    # 兩個區間前取得的碼已過期（上一個區間的碼仍有效）
    old_code, _ = issue_claim_code(user_id, now=datetime.now(TAIPEI) - timedelta(minutes=20))
    current_code, _ = issue_claim_code(user_id)
    assert old_code != current_code

    res = reclaim(client, owner, item_id, claimant_user_id=user_id, claim_code=old_code)
    assert_error(res, 422, "CLAIM_CODE_INVALID")
    assert item_state(test_db, item_id) == ("claiming", 1, 0)


def test_code_of_inactive_member_is_rejected(
    client: TestClient, owner: dict[str, str], created: list[str], test_db: psycopg.Connection[Any]
) -> None:
    """取得認領碼後刪除帳號：碼本身仍符合，但不連結到已刪除的帳號。"""
    user_id, member = new_member(client)
    code = claim_code(client, member)["claim_code"]
    assert client.delete("/api/me", headers=member).status_code == 200
    item_id = create_item(client, owner, created)

    res = reclaim(client, owner, item_id, claimant_user_id=user_id, claim_code=code)
    assert_error(res, 422, "CLAIM_CODE_INVALID")
    assert item_state(test_db, item_id) == ("claiming", 1, 0)


def test_code_is_checked_after_item_permission_and_status(
    client: TestClient, owner: dict[str, str]
) -> None:
    """物品不存在、非保管單位、狀態不符時，照原本的錯誤回應，不先檢查認領碼。"""
    bad = {"claimant_user_id": "USER9999", "claim_code": "000000"}
    assert_error(reclaim(client, owner, "ITEM9999999", **bad), 404, "NOT_FOUND")
    assert_error(reclaim(client, owner, "ITEM1201291", **bad), 409, "INVALID_ITEM_STATUS")


# ---------- 把符合的追蹤設為 found ----------


def test_matching_active_and_paused_tracks_become_found(
    client: TestClient, owner: dict[str, str], created: list[str], test_db: psycopg.Connection[Any]
) -> None:
    user_id, member = new_member(client)
    _, other = new_member(client)

    found = {
        "no_conditions": track_with(client, member),
        "all_conditions": track_with(
            client,
            member,
            type_ids=["TYPE18"],
            building_ids=["BD014"],
            keywords=["logo"],  # 不分大小寫，比對 description
            colors=["灰色"],
        ),
        "keyword_in_name": track_with(client, member, keywords=["錢包", "折疊"]),
        "any_type": track_with(client, member, type_ids=["TYPE01", "TYPE18"]),
        "any_color": track_with(client, member, colors=["紅色", "黑色"]),
        "paused": track_with(client, member, type_ids=["TYPE18"]),
    }
    unchanged = {
        "type_mismatch": (track_with(client, member, type_ids=["TYPE01"]), "active"),
        "building_mismatch": (track_with(client, member, building_ids=["BD305"]), "active"),
        "keyword_mismatch": (track_with(client, member, keywords=["錢包"]), "active"),
        "color_mismatch": (track_with(client, member, colors=["紅色"]), "active"),
        "one_condition_fails": (
            track_with(client, member, type_ids=["TYPE18"], colors=["紅色"]),
            "active",
        ),
        "expired": (track_with(client, member), "expired"),
        "past_expiry": (track_with(client, member), "active"),
        "other_member": (track_with(client, other), "active"),
    }
    assert (
        client.put(
            f"/api/me/tracks/{found['paused']}/status", headers=member, json={"status": "paused"}
        ).status_code
        == 200
    )
    set_track(test_db, unchanged["expired"][0], status="expired")
    # expires_at 已過、排程尚未轉為 expired：視為到期，不設為 found
    set_track(
        test_db,
        unchanged["past_expiry"][0],
        created_at="2025-12-01T00:00:00+08:00",
        expires_at="2026-01-01T00:00:00+08:00",
    )

    item_id = create_item(client, owner, created)
    code = claim_code(client, member)["claim_code"]
    res = reclaim(client, owner, item_id, claimant_user_id=user_id, claim_code=code)
    assert res.status_code == 200, res.json()

    for name, track_id in found.items():
        assert track_status(client, member, track_id) == "found", name
    for name, (track_id, status) in unchanged.items():
        headers = other if name == "other_member" else member
        assert track_status(client, headers, track_id) == status, name


def test_item_without_description_or_colors_matches_only_unrestricted_conditions(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    user_id, member = new_member(client)
    by_name = track_with(client, member, keywords=["折疊"])
    by_description = track_with(client, member, keywords=["logo"])
    by_color = track_with(client, member, colors=["黑色"])

    item_id = create_item(client, owner, created, colors=[], description="")
    code = claim_code(client, member)["claim_code"]
    res = reclaim(client, owner, item_id, claimant_user_id=user_id, claim_code=code)
    assert res.status_code == 200, res.json()

    assert track_status(client, member, by_name) == "found"
    assert track_status(client, member, by_description) == "active"
    assert track_status(client, member, by_color) == "active"


def test_keyword_wildcards_are_matched_literally(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    user_id, member = new_member(client)
    percent = track_with(client, member, keywords=["%"])
    underscore = track_with(client, member, keywords=["黑_折"])

    item_id = create_item(client, owner, created)
    code = claim_code(client, member)["claim_code"]
    res = reclaim(client, owner, item_id, claimant_user_id=user_id, claim_code=code)
    assert res.status_code == 200, res.json()

    assert track_status(client, member, percent) == "active"
    assert track_status(client, member, underscore) == "active"


# ---------- 找回紀錄 ----------


def test_reclaimed_list_shows_only_own_records_without_claimant_data(
    client: TestClient, owner: dict[str, str], created: list[str]
) -> None:
    user_id, member = new_member(client)
    other_id, other = new_member(client)

    first = create_item(client, owner, created, name="第一件")
    second = create_item(client, owner, created, name="第二件")
    others = create_item(client, owner, created, name="他人的")
    for item_id, uid, headers, time in (
        (first, user_id, member, "2026-11-20T10:00"),
        (second, user_id, member, "2026-11-22T10:00"),
        (others, other_id, other, "2026-11-23T10:00"),
    ):
        code = claim_code(client, headers)["claim_code"]
        res = reclaim(
            client, owner, item_id, claimant_user_id=uid, claim_code=code, reclaimed_time=time
        )
        assert res.status_code == 200, res.json()

    res = client.get("/api/me/reclaimed", headers=member)
    assert res.status_code == 200, res.json()
    body = res.json()
    assert body["meta"]["total"] == 2
    assert [r["item"]["item_id"] for r in body["data"]] == [second, first]  # 新到舊
    assert body["data"][0]["reclaimed_time"] == "2026-11-22T10:00:00+08:00"
    assert set(body["data"][0]) == {"item", "reclaimed_time"}
    assert body["data"][0]["item"]["name"] == "第二件"
    assert body["data"][0]["item"]["current_status"] == "reclaimed"

    page = client.get("/api/me/reclaimed", headers=member, params={"page_size": 1}).json()
    assert page["meta"]["total"] == 2 and len(page["data"]) == 1


def test_reclaimed_list_is_for_members(client: TestClient, owner: dict[str, str]) -> None:
    _, member = new_member(client)
    res = client.get("/api/me/reclaimed", headers=member)
    assert res.status_code == 200
    assert res.json()["data"] == [] and res.json()["meta"]["total"] == 0
    assert_error(client.get("/api/me/reclaimed", headers=owner), 403, "FORBIDDEN")
