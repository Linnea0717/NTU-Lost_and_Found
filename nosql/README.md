# NoSQL：使用者行為紀錄 `user_event`

## 檔案關係

```
data/user_events.jsonl          ← 資料本體（25,879 筆，一行一筆 JSON）
        │
        │  本機 Docker：nosql/mongo-init.sh（第一次啟動時自動執行）
        │  Atlas：python nosql/import_user_events.py
        │  （清空 → 匯入 → 建 index）
        ▼
MongoDB：lost_and_found.user_event
        │
        │  docker compose exec mongo mongosh lost_and_found /repo/nosql/analysis.js
        ▼
分析結果（近 30 天搜不到的熱門關鍵字）
```

| 檔案 | 用途 |
| --- | --- |
| `data/user_events.jsonl` | 生成好的行為紀錄，是匯入 MongoDB 的來源（相當於 MongoDB 的備份檔） |
| `nosql/mongo-init.sh` | Docker 的 mongo 服務第一次啟動時，用 `mongoimport` 匯入上面的檔案並建立 index |
| `nosql/import_user_events.py` | 匯入到 Atlas 等其他 MongoDB，並建立 index；連線字串讀 repo 根目錄 `.env` 的 `MONGODB_URI` |
| `nosql/analysis.js` | NoSQL 分析查詢範例 |

`user_events.jsonl` 由 repo 外的 `LostAndFound/data/build_user_events.py` 依 PostgreSQL 的資料生成（`result_count` 依搜尋當下真實的 `claiming` 物品計算），再用 `publish_to_repo.sh` 複製進來。

## 位置

- 資料庫 `lost_and_found` → collection `user_event`（本機 Docker 的 mongo 服務，或 Atlas 叢集 `lostfound`）
- 共 25,879 筆：`search` 16,863 筆、`view_listing` 9,016 筆
- ⚠️ 叢集裡另有舊的 `ntu_lost_found.user_events`（5 筆範例），後端請連 `lost_and_found.user_event`，舊的可刪

## 共通欄位

所有事件都存在同一個 collection，以 `event_type` 區分。

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `event_type` | string | `search` 或 `view_listing` |
| `ts` | Date | 事件時間，一律 UTC |
| `user_id` | string \| null | 對應 PostgreSQL `users.user_id`（如 `USER1036`）；未登入為 `null` |
| `session_key` | string | 12 碼 hex，前端存在 `sessionStorage`，以 `X-Session-Key` header 傳給後端，讓未登入者的行為也能串起來 |
| `device` | string | `desktop`／`mobile`，後端由 `User-Agent` 判定 |
| `payload` | object | 依事件類型不同，見下方 |

## 事件類型

### `search`：搜尋遺失物

後端處理 `GET /api/items` 且帶有關鍵字或任一篩選條件時寫入。

```json
{
  "event_type": "search",
  "ts": { "$date": "2026-11-10T13:25:41Z" },
  "user_id": "USER1036",
  "session_key": "9f8e7d6c5b4a",
  "device": "desktop",
  "payload": {
    "keyword": "雨傘 ",
    "keyword_norm": "雨傘",
    "filters": {
      "type_ids": [],
      "building_ids": [],
      "colors": [],
      "found_date_from": null,
      "found_date_to": null
    },
    "result_count": 0
  }
}
```

- `keyword`：使用者原始輸入；`keyword_norm`：正規化後的關鍵字，分析用這個欄位分組
  - 規則：NFKC（全形轉半形）→ 去頭尾空白 → 英文轉小寫 → 合併連續空白
  - 沒輸入關鍵字時兩者都是 `null`
- `filters`：未使用的條件為 `null` 或空陣列；`type_ids`、`building_ids`、`colors` 都可複選（例如錢包＋證件 `["TYPE16", "TYPE03"]`）
- `result_count`：搜尋結果筆數

### `view_listing`：瀏覽販售商品詳情

後端處理販售商品詳情 `GET /api/sessions/{session_id}/items/{item_id}` 時寫入。遺失物詳情頁不記錄。

```json
{
  "event_type": "view_listing",
  "ts": { "$date": "2026-11-10T12:05:00Z" },
  "user_id": null,
  "session_key": "0a1b2c3d4e5f",
  "device": "mobile",
  "payload": {
    "item_id": "ITEM1201291",
    "sell_session_id": "SESSION49001",
    "type_id": "TYPE18",
    "type_name": "雨傘",
    "price": 50,
    "already_reserved": true,
    "session_live": true,
    "seconds_to_start": -300
  }
}
```

- `type_id`、`type_name`、`price`：寫入當下的快照，分析時不用再 join PostgreSQL
- `already_reserved`：瀏覽當下是否已有 `pending_payment`／`completed` 的交易
- `session_live`：瀏覽當下場次是否進行中
- `seconds_to_start`：距離場次開始的秒數，負數代表已開始

## Index

| Index | 用途 |
| --- | --- |
| `{ event_type: 1, ts: -1 }` | 依事件類型＋時間區間查詢（分析的主要入口） |
| `{ user_id: 1, ts: -1 }` | 查某使用者的行為紀錄 |
| `{ "payload.keyword_norm": 1 }` | 依關鍵字分組／查詢 |
| `{ "payload.item_id": 1, ts: -1 }` | 查某商品的瀏覽紀錄 |

## 待跟後端對齊

[API 文件](https://github.com/Linnea0717/NTU-Lost_and_Found/blob/backend/docs/api.md) 的搜尋參數和 `filters` 欄位名稱不同，後端寫入時要轉換，或兩邊統一：

| API query | `payload.filters` |
| --- | --- |
| `type_id`（可多選） | `type_ids` |
| `building_id`（可多選） | `building_ids` |
| `color`（可多選） | `colors` |
| `found_from`、`found_to` | `found_date_from`、`found_date_to` |
| `status` | 沒有 |
| `session_id`（路徑） | `sell_session_id` |
