"""公開遺失物查詢（api.md 第 4 節）。

預期的筆數與欄位值是直接數 data/db_csv/ 的 CSV 得到的；CSV 更新後要一併修改。
found_time、record_time 在 CSV 中皆為臺北時間 00:00（UTC 前一天 16:00）。
"""

from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

TOTAL_ITEMS = 17152

# 06_item.csv 中 record_time 最新、item_id 最大的物品
NEWEST_ITEM = {
    "item_id": "ITEM1201573",
    "name": "行動電源",
    "type": {"type_id": "TYPE12", "name": "3C相關"},
    "colors": ["黑色"],
    "found_time": "2026-11-25T00:00:00+08:00",
    "record_time": "2026-11-25T00:00:00+08:00",
    "found_building": {"building_id": "BD014", "name": "總圖書館"},
    "found_floor": "1F",
    "authority": {
        "user_id": "USER0049",
        "user_name": "總圖一樓服務台",
        "building": {"building_id": "BD014", "name": "總圖書館"},
    },
    "current_status": "claiming",
    "claim_deadline": "2027-05-25T00:00:00+08:00",  # 登記日隔天起算 180 天，期滿隔日 00:00
}


def search(client: TestClient, **params: Any) -> dict[str, Any]:
    """GET /api/items，回傳整個回應（data 與 meta）。"""
    res = client.get("/api/items", params=params)
    assert res.status_code == 200, res.json()
    body: dict[str, Any] = res.json()
    return body


def test_list_defaults_to_newest_record_time_across_all_statuses(client: TestClient) -> None:
    body = search(client)
    assert body["meta"] == {"page": 1, "page_size": 20, "total": 1000, "total_capped": True}
    assert len(body["data"]) == 20
    assert body["data"][0] == NEWEST_ITEM


def test_keyword_matches_item_text_and_type_name(client: TestClient) -> None:
    # 名稱、描述、地點含「雨傘」的 251 件，加上類別為「雨傘」但文字沒有提到的 181 件
    assert search(client, q="雨傘")["meta"]["total"] == 432


def test_keyword_is_case_insensitive(client: TestClient) -> None:
    # 描述寫作 typeC、TypeC 等，沒有全小寫的 typec
    assert search(client, q="typec")["meta"]["total"] == 5


def test_keyword_treats_like_wildcards_literally(client: TestClient) -> None:
    assert search(client, q="%")["meta"]["total"] == 0  # 沒有物品含 %
    assert search(client, q="_")["meta"]["total"] == 19  # 含底線的物品數


def test_blank_keyword_does_not_filter(client: TestClient) -> None:
    assert search(client, q="  ")["meta"]["total_capped"] is True


def test_multi_select_filters_match_any_selected_value(client: TestClient) -> None:
    # 各組合的總數都在 1000 以內，meta.total 才是實際筆數
    assert search(client, type_id=["TYPE18", "TYPE17"])["meta"]["total"] == 416 + 465
    assert search(client, building_id=["BD045", "BD047"])["meta"]["total"] == 478 + 305
    # 粉紅色 180 件、紫色 133 件，其中 5 件兩色都有，只算一次
    assert search(client, color=["粉紅色", "紫色"])["meta"]["total"] == 308


def test_different_filters_must_all_match(client: TestClient) -> None:
    body = search(client, type_id="TYPE18", color="黑色", building_id="BD014")
    assert body["meta"]["total"] == 9
    for item in body["data"]:
        assert item["type"]["type_id"] == "TYPE18"
        assert "黑色" in item["colors"]
        assert item["found_building"]["building_id"] == "BD014"


def test_status_filter_matches_any_selected_status(client: TestClient) -> None:
    body = search(client, status=["overdue_pending", "waiting_disposal"])
    assert body["meta"]["total"] == 102 + 29
    assert {item["current_status"] for item in body["data"]} <= {
        "overdue_pending",
        "waiting_disposal",
    }


def test_status_all_does_not_filter(client: TestClient) -> None:
    assert search(client, status="all")["meta"]["total_capped"] is True
    assert search(client, status=["claiming", "all"])["meta"]["total_capped"] is True


def test_unknown_status_is_rejected_with_one_message(client: TestClient) -> None:
    res = client.get("/api/items", params={"status": "lost"})
    assert res.status_code == 422
    assert res.json()["errors"] == {"status": ["不是允許的值"]}


def test_floor_is_exact_and_case_insensitive(client: TestClient) -> None:
    assert search(client, floor="b1")["meta"]["total"] == 185
    assert search(client, floor="1")["meta"]["total"] == 0  # 不做部分比對


def test_found_date_range_uses_taipei_dates_inclusive(client: TestClient) -> None:
    # 拾獲日（臺北）為 11/25 的 2 件、11/24 的 4 件；以 UTC 計算日期會錯開一天
    assert search(client, found_from="2026-11-24", found_to="2026-11-24")["meta"]["total"] == 4
    assert search(client, found_from="2026-11-24")["meta"]["total"] == 4 + 2
    body = search(client, found_from="2026-11-25", found_to="2026-11-25")
    assert {item["found_time"] for item in body["data"]} == {"2026-11-25T00:00:00+08:00"}
    assert body["meta"]["total"] == 2


def test_found_from_after_found_to_is_rejected(client: TestClient) -> None:
    res = client.get("/api/items", params={"found_from": "2026-11-25", "found_to": "2026-11-01"})
    assert res.status_code == 422
    assert "found_to" in res.json()["errors"]


def ids(body: dict[str, Any]) -> list[str]:
    return [item["item_id"] for item in body["data"]]


def test_sort_by_record_or_found_time(client: TestClient) -> None:
    # TYPE01 中 ITEM0100001 拾獲於 11/15、登錄於 11/17；ITEM0102174 拾獲與登錄皆為 11/16
    by_record = search(client, type_id="TYPE01", page_size=3)
    assert ids(by_record) == ["ITEM0102191", "ITEM0100001", "ITEM0102174"]
    by_found = search(client, type_id="TYPE01", page_size=3, sort="found_time_desc")
    assert ids(by_found) == ["ITEM0102191", "ITEM0102174", "ITEM0100001"]


def test_unknown_sort_is_rejected(client: TestClient) -> None:
    res = client.get("/api/items", params={"sort": "name"})
    assert res.status_code == 422
    assert "sort" in res.json()["errors"]


def test_item_detail_adds_text_fields_without_reclaim_or_history(client: TestClient) -> None:
    # 已領回的物品：公開詳情不含 item_reclaimed 的領回者資料與 item_status 歷程
    res = client.get("/api/items/ITEM1700368")
    assert res.status_code == 200
    assert res.json()["data"] == {
        "item_id": "ITEM1700368",
        "name": "飲料提袋",
        "type": {"type_id": "TYPE17", "name": "水壺、水杯"},
        "colors": ["粉紅色", "黃色", "米色"],  # 依 color_id 排序
        "found_time": "2025-04-29T00:00:00+08:00",
        "record_time": "2025-04-30T00:00:00+08:00",
        "found_building": {"building_id": "BD025", "name": "第二學生活動中心（二活）"},
        "found_floor": "5F",
        "authority": {
            "user_id": "USER0012",
            "user_name": "第二學生活動中心（二活）管理室",
            "building": {"building_id": "BD025", "name": "第二學生活動中心（二活）"},
        },
        "current_status": "reclaimed",
        "claim_deadline": "2025-10-28T00:00:00+08:00",
        "description": "飲料提袋（提袋米白色、水壺粉色、折傘黃色）",
        "location_description": "二活5樓女廁",
    }


def test_item_detail_of_unknown_item_is_404(client: TestClient) -> None:
    res = client.get("/api/items/ITEM9999999")
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_authority_detail_includes_contact(client: TestClient) -> None:
    res = client.get("/api/authorities/USER0012")
    assert res.status_code == 200
    assert res.json()["data"] == {
        "user_id": "USER0012",
        "user_name": "第二學生活動中心（二活）管理室",
        "building": {"building_id": "BD025", "name": "第二學生活動中心（二活）"},
        "email": "acenter.0012@ntu.edu.tw",
        "phone_number": "0233665595",
    }


@pytest.mark.parametrize("user_id", ["USER1001", "USER7777", "USER9999"])
def test_authority_detail_of_member_admin_or_unknown_user_is_404(
    client: TestClient, user_id: str
) -> None:
    res = client.get(f"/api/authorities/{user_id}")
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_disabled_authority_is_still_shown(
    client: TestClient, test_db: psycopg.Connection[tuple[object, ...]]
) -> None:
    """停用前登錄的物品仍顯示此保管單位，失主仍需要聯絡方式。"""
    test_db.execute("UPDATE users SET status = 'deleted' WHERE user_id = 'USER0002'")
    try:
        res = client.get("/api/authorities/USER0002")
    finally:
        test_db.execute("UPDATE users SET status = 'active' WHERE user_id = 'USER0002'")
    assert res.status_code == 200
    assert res.json()["data"]["user_name"] == "新生教學館管理室"


def test_blank_multi_select_values_do_not_filter(client: TestClient) -> None:
    # 前端表單未選擇時可能送出空值
    assert search(client, type_id="", color=" ", building_id="")["meta"]["total_capped"] is True
