"""篩選條件 API（api.md 第 3 節）。

預期的數字與名稱都是直接數 data/db_csv/ 的 CSV 得到的；CSV 更新後要一併修改。
"""

from fastapi.testclient import TestClient

# 19_color.csv 依 color_id 排序；# fmt: skip 讓格式化工具保留一行多個值的排版
COLORS_BY_ID = [
    "黑色", "白色", "藍色", "銀色", "紅色", "綠色", "灰色", "粉紅色", "咖啡色", "紫色",
    "黃色", "透明", "金色", "橘色", "藍黑色", "米色", "條紋", "藍綠色", "格紋", "卡其色",
    "青色", "彩色", "花色", "迷彩", "膚色",
]  # fmt: skip
CLAIMING_ITEMS = 1042  # 06_item.csv 中 current_status = claiming 的件數


def test_buildings_list_every_building_with_department(client: TestClient) -> None:
    res = client.get("/api/buildings")
    assert res.status_code == 200
    data = res.json()["data"]
    # 02_building.csv 有 156 筆；test_admin_catalog.py 會新增建築物，因此不比對總數
    assert len(data) >= 156
    assert {"building_id": "BDA01", "name": "霖澤館", "department": "法律學院"} in data


def test_types_include_preserve_days_only_when_sell_rule_exists(client: TestClient) -> None:
    res = client.get("/api/types")
    assert res.status_code == 200
    types = {t["type_id"]: t for t in res.json()["data"]}
    # 04_type.csv 為 TYPE01～TYPE23；test_admin_catalog.py 會新增類別，因此不比對總數
    assert {f"TYPE{n:02d}" for n in range(1, 24)} <= types.keys()
    assert types["TYPE01"] == {
        "type_id": "TYPE01",
        "name": "現金",
        "max_claim_days": 180,
        "overdue_action": "donate",
        "max_preserve_days": None,
    }
    assert types["TYPE18"]["overdue_action"] == "sell"
    assert types["TYPE18"]["max_preserve_days"] == 180
    # 不是 sell，但有 sell_rule
    assert types["TYPE23"]["overdue_action"] == "pending"
    assert types["TYPE23"]["max_preserve_days"] == 180


def test_colors_are_names_ordered_by_color_id(client: TestClient) -> None:
    res = client.get("/api/colors")
    assert res.status_code == 200
    assert res.json()["data"] == COLORS_BY_ID


def test_building_claiming_counts_list_only_buildings_with_claiming_items(
    client: TestClient,
) -> None:
    res = client.get("/api/buildings/claiming-counts")
    assert res.status_code == 200
    counts = res.json()["data"]
    assert counts["BD014"] == 323  # 總圖書館
    assert len(counts) == 142  # 有招領中物品的建築物數
    assert all(n > 0 for n in counts.values())
    assert sum(counts.values()) == CLAIMING_ITEMS


def test_type_claiming_counts_list_only_types_with_claiming_items(client: TestClient) -> None:
    res = client.get("/api/types/claiming-counts")
    assert res.status_code == 200
    counts = res.json()["data"]
    assert counts["TYPE18"] == 44  # 雨傘
    assert all(n > 0 for n in counts.values())
    assert sum(counts.values()) == CLAIMING_ITEMS
