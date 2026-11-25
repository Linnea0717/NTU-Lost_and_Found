# API 格式

## 0. 共通約定

| 項目 | 約定 |
| --- | --- |
| 風格 | REST + JSON，base path `/api` |
| 驗證 | `Authorization: Bearer <JWT>` |
| 更新語意 | 一律用 `PUT`，不用 `PATCH` |
| 欄位命名 | snake_case |
| 時間 | ISO 8601 含時區，例如 `2026-11-24T18:00:00+08:00` |
| 多值屬性 | 陣列，例如 `"colors": ["黑", "灰"]` |
| 狀態值 | 回傳 schema 的 enum 字串（`claiming`、`pending_payment`…），中文標籤由前端對照 |

### 成功與錯誤回應

所有回應都包一層，以 `success` 區分成功與失敗；HTTP status 仍照常設定（`201`、`404`、`409`…），兩者一致。

```json
// 2xx 單筆
{ "success": true, "data": { "item_id": "ITEM1201291", ... } }

// 2xx 列表（分頁欄位見下方「分頁」）
{ "success": true, "data": [ ... ], "meta": { "page": 1, "page_size": 20, "total": 135, "total_capped": false } }

// 409
{ "success": false, "message": "此物品已被其他人預約", "code": "ITEM_ALREADY_RESERVED" }

// 422 欄位驗證失敗
{
  "success": false,
  "message": "輸入資料有誤",
  "code": "VALIDATION_FAILED",
  "errors": {
    "email": ["email 已被使用"],
    "found_time": ["拾獲時間不得晚於現在"]
  }
}
```

- `message` 可直接顯示給使用者，`code` 給程式判斷，`errors` 只在欄位驗證失敗時出現，key 為欄位名稱。
- 失敗時不帶 `data`；成功時不帶 `message`、`code`。
- `data` 的結構見第 1 節「回傳資料格式」。以下各節的範例只列出 `data` 的內容，錯誤範例只列 `message` 與 `code`。

常用 HTTP status：`400` 參數錯、`401` 未登入或 token 過期、`403` 無權限（例如非自己的物品）、`404` 不存在、`409` 狀態衝突（搶購失敗、場次已開始不能改）、`422` 欄位驗證失敗或違反 business rule。

### 分頁

`ITEM` 是百萬筆等級的大表，分頁方式會直接影響效能分析。分頁欄位放在 `meta`，可以有不同格式。

| 方式 | 適合用於 | query | `meta` | SQL |
| --- | --- | --- | --- | --- |
| Cursor（keyset） | 資料量大的列表 | `?limit=20&cursor=...` | `{ "next_cursor": "...", "has_more": true }` | `WHERE (record_time, item_id) < (?, ?) ORDER BY record_time DESC, item_id DESC LIMIT ?` |
| Offset | 資料量小或不太常翻到後面的列表 | `?page=1&page_size=20` | `{ "page": 1, "page_size": 20, "total": 135, "total_capped": false }` | `LIMIT ? OFFSET ?` 加 `COUNT(*)` |

經討論決定使用 offset，因為使用者通常會使用篩選條件，篩選後相關結果應該要在幾頁內，不會明顯變慢。

列表最多只能翻到前 1000 筆，`total` 的上限也是 1000，避免對百萬筆資料做完整的 `COUNT(*)`：

- 符合筆數不超過 1000 時，`total` 為實際筆數，`total_capped` 為 `false`。
- 超過 1000 時，回 `"total": 1000, "total_capped": true`，前端顯示「1000+ 筆，只顯示前 1000 筆，請增加篩選條件」。
- 頁數上限為 `ceil(total / page_size)`；請求超出前 1000 筆的頁數（`(page - 1) × page_size ≥ 1000`）時回 `422 PAGE_LIMIT_EXCEEDED`。

```sql
SELECT COUNT(*) FROM (
  SELECT 1 FROM item WHERE <篩選條件> LIMIT 1001
) AS t;
```

## 1. 回傳資料格式

`data` 不直接回傳資料表的所有欄位，而是由下列格式組成，各 endpoint 標明回傳哪一種。

- `USER.passwd`、`USER.status` 不回傳。公開 API 不回傳 `ITEM_RECLAIMED`、`ITEM_STATUS` 歷程與買家資料。
- response 中的關聯物件（FK）以巢狀的 `...Ref` 物件呈現，例如 `"type": { "type_id": "TYPE101", "name": "water bottle" }`；request body 只送 ID，例如 `"type_id": "TYPE101"`。
- 可為空的欄位一律出現，值為 `null`，不省略。
- 標「計算」的欄位不存在資料表中，由後端算出。

### 關聯物件

| 格式 | 欄位 |
| --- | --- |
| `BuildingRef` | `building_id`、`name` |
| `TypeRef` | `type_id`、`name` |
| `ItemRef` | `item_id`、`name` |
| `AuthorityRef` | `user_id`、`user_name`、`building`（`BuildingRef`） |

`AuthorityRef` 不含聯絡方式；需要顯示保管單位的 `email`、`phone_number` 時，以 `GET /api/authorities/{authority_id}` 取得 `Authority`。

### 帳號與基礎資料

| 格式 | 欄位 |
| --- | --- |
| `Me` | `user_id`、`user_name`、`email`、`phone_number`、`role`、`building`（`BuildingRef`，僅 Authority 有值，其他角色為 `null`） |
| `Building` | `building_id`、`name`、`address` |
| `Type` | `type_id`、`name`、`max_claim_days`、`overdue_action`、`max_preserve_days`（來自 `SELL_RULE`；`overdue_action = discard` 時為 `null`） |
| `Authority` | `AuthorityRef` 加上 `email`、`phone_number` |

### 遺失物

| 格式 | 欄位 |
| --- | --- |
| `ItemSummary` | `item_id`、`name`、`type`（`TypeRef`）、`colors`、`found_time`、`record_time`、`found_building`（`BuildingRef`）、`found_floor`、`authority`（`AuthorityRef`）、`current_status` |
| `ItemDetail` | `ItemSummary` 加上 `description`、`location_description`、`claim_deadline`（計算：`record_time + max_claim_days`） |
| `AuthorityItemDetail` | `ItemDetail` 加上 `status_history`（`StatusHistoryEntry[]`）、`reclaimed`（`ReclaimedInfo`，未領回為 `null`）、`listings`（`ListingRef[]`）、`preserve_deadline`（計算：`record_time + max_preserve_days`，不可販售的類別為 `null`） |
| `StatusHistoryEntry` | `status`、`last_update_time` |
| `ReclaimedInfo` | `claimant_student_id`、`claimant_name`、`claimant_phone_number`、`claimant_id_last4`、`reclaimed_time` |
| `ListingRef` | `session_id`、`start_time`、`end_time`、`selling_name`、`price` |

`listings` 是該物品歷次上架的場次，依 `start_time` 排序。

`AuthorityItemDetail` 範例：

```json
{
  "item_id": "ITEM1201291",
  "name": "黑色折疊傘",
  "type": { "type_id": "TYPE18", "name": "雨傘" },
  "colors": ["黑"],
  "found_time": "2026-08-20T14:30:00+08:00",
  "record_time": "2026-08-20T16:05:00+08:00",
  "found_building": { "building_id": "B001", "name": "總圖書館" },
  "found_floor": "3F",
  "authority": {
    "user_id": "USER1002",
    "user_name": "總圖書館流通櫃台",
    "building": { "building_id": "B001", "name": "總圖書館" }
  },
  "current_status": "sold",
  "description": "握把有貼紙",
  "location_description": "自習區靠窗座位",
  "claim_deadline": "2026-09-19T16:05:00+08:00",

  "status_history": [
    { "status": "claiming", "last_update_time": "2026-08-20T16:05:00+08:00" },
    { "status": "overdue_pending", "last_update_time": "2026-09-20T00:00:00+08:00" },
    { "status": "pending_sale", "last_update_time": "2026-10-01T10:30:00+08:00" },
    { "status": "selling", "last_update_time": "2026-10-15T12:00:00+08:00" },
    { "status": "pending_payment", "last_update_time": "2026-10-15T12:00:01+08:00" },
    { "status": "sold", "last_update_time": "2026-10-17T15:20:00+08:00" }
  ],
  "reclaimed": null,
  "listings": [
    {
      "session_id": "SESSION48812",
      "start_time": "2026-10-15T12:00:00+08:00",
      "end_time": "2026-10-15T18:00:00+08:00",
      "selling_name": "黑色折疊傘",
      "price": 50
    }
  ],
  "preserve_deadline": "2026-11-18T16:05:00+08:00"
}
```

### 追蹤

| 格式 | 欄位 |
| --- | --- |
| `Track` | `track_id`、`type`（`TypeRef` 或 `null`）、`buildings`（`BuildingRef[]`）、`keywords`、`colors`、`created_at`、`expires_at`、`status`、`notified_count`（計算） |
| `Notification` | `notification_id`、`notify_date`、`item`（`ItemSummary`） |
| `MyReclaimed` | `item`（`ItemRef`）、`reclaimed_time` |

`type` 為 `null`、`buildings`／`keywords`／`colors` 為空陣列，代表該條件不限制。

### 販售與交易

| 格式 | 欄位 |
| --- | --- |
| `SessionSummary` | `session_id`、`authority`（`AuthorityRef`）、`start_time`、`end_time`、`phase`（計算：`upcoming`、`ongoing`、`ended`）、`item_count`（計算） |
| `SessionDetail` | `SessionSummary` 加上 `items`（`SellingItemSummary[]`） |
| `SellingItemSummary` | `item_id`、`session_id`、`selling_name`、`photo_url`、`price`、`availability`（計算：`available`、`reserved`、`sold`） |
| `SellingItemDetail` | `SellingItemSummary` 加上 `session`（`SessionSummary`）、`type`（`TypeRef`）、`colors`、`description`、`my_sale`（`Sale` 或 `null`） |
| `Sale` | `sale_id`、`item_id`、`session_id`、`selling_name`、`photo_url`、`price`、`authority`（`AuthorityRef`，付款與取貨的單位）、`order_time`、`payment_deadline`（計算：`order_time + 7 天`）、`pickup_time`、`status` |
| `AuthoritySale` | `Sale` 加上 `buyer`（`user_id`、`user_name`、`phone_number`、`email`） |

- `availability`：`reserved` 代表有 `pending_payment` 交易，`sold` 代表有 `completed` 交易。
- `my_sale`：登入的 Member 對此商品有 `pending_payment` 或 `completed` 交易時為該筆 `Sale`，否則為 `null`；未登入時一律為 `null`。前端據此顯示「預約」「待付款」或「已購買」。

## 2. 帳號（共用）

| Method | Path | 用途 | 權限 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- | --- |
| POST | `/api/auth/register` | 註冊頁：建立 Member 帳號 | 訪客 | `user_name`、`passwd`、`phone_number`、`email` | 同 login（註冊後直接登入） |
| POST | `/api/auth/login` | 登入頁：取得 JWT 與目前使用者資料 | 訪客 | `email`、`passwd` | `{ token, expires_at, user: Me }` |
| POST | `/api/auth/logout` | 登出 | 登入 | — | `null` |
| GET | `/api/me` | 我的帳號頁：顯示基本資訊；前端重新整理後以 token 還原登入狀態 | 登入 | — | `Me` |
| PUT | `/api/me` | 我的帳號頁：修改基本資訊 | 登入 | `user_name`、`phone_number`、`email`（三者都要送） | `Me` |
| PUT | `/api/me/password` | 我的帳號頁：修改密碼 | 登入 | `old_passwd`、`new_passwd` | `null` |
| DELETE | `/api/me` | 我的帳號頁：刪除帳號 | Member | — | `null` |

- 註冊的新資料 `role` 固定為 `member`。
- 刪除帳號為 soft delete，設 `USER.status = deleted`；登入時 `USER.status = deleted` 者拒絕。
- 前端依 `user.role` 切換顯示的功能。

```json
// POST /api/auth/login
{ "email": "b13705034@ntu.edu.tw", "passwd": "..." }

// 200
{
  "token": "eyJ...",
  "expires_at": "2026-11-25T10:00:00+08:00",
  "user": {
    "user_id": "USER1036",
    "user_name": "小明",
    "email": "b13705034@ntu.edu.tw",
    "phone_number": "0912345678",
    "role": "member",
    "building": null
  }
}
```

## 3. 篩選條件（公開）

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/buildings` | 建築物選項 | — | `Building[]` |
| GET | `/api/types` | 物品類別選項 | — | `Type[]` |
| GET | `/api/colors` | 顏色選項 | — | `string[]`，例如 `["黑", "白", "紅"]` |

- 顏色清單由後端定義；寫入物品與追蹤時，後端驗證顏色必須在清單內。
- 建築物、類別、顏色幾乎不變，前端可在啟動時抓一次快取，作為篩選選項與表單的下拉選單。
- `{authority_id}` 即 Authority 的 `user_id`，前端從物品、場次、交易中的 `authority.user_id` 取得。

## 4. 遺失物查詢（公開）

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/items` | 首頁搜尋、遺失物列表：關鍵字搜尋與條件篩選 | query 見下表 | `ItemSummary[]`（分頁） |
| GET | `/api/items/{item_id}` | 遺失物詳情頁 | — | `ItemDetail` |
| GET | `/api/authorities/{authority_id}` | 保管單位詳情頁：名稱、所在建築物、聯絡方式 | — | `Authority` |

`GET /api/items` 的 query 參數：

| 參數 | 說明 |
| --- | --- |
| `q` | 關鍵字，比對 `name`、`description` |
| `type_id` | 可多選：`type_id=TYPE1&type_id=TYPE2` |
| `color` | 可多選 |
| `building_id` | 可多選；地圖點建築物時帶單一值 |
| `status` | 可多選，任一 `current_status`；不帶則不限狀態 |
| `found_from`、`found_to` | 拾獲日期區間 |
| `sort` | `record_time_desc`（預設）、`found_time_desc` |
| `page`、`page_size` | 分頁 |

### 公開可見的物品狀態

公開 API 允許查詢所有狀態，`status` 不帶時不篩選。

- 歷史資料中多數物品已是 `reclaimed`、`sold`、`discarded`，前端篩選器宜預設勾選 `claiming`，由使用者自行放寬，否則列表會被舊物品佔滿。
- 公開詳情只回 `current_status`，不回 `ITEM_RECLAIMED` 的領回者資料與 `ITEM_STATUS` 歷程；這兩者只在 Authority API 中提供。

### NoSQL 行為紀錄

後端自動寫入 MongoDB `user_event`，前端不需另外呼叫：

- `search`：`GET /api/items` 帶 `q` 或任一篩選條件時寫入，含 `result_count`。
- `view_listing`：`GET /api/sessions/{session_id}/items/{item_id}`（販售商品詳情）時寫入。遺失物詳情 `GET /api/items/{id}` 不記錄。

前端在 `sessionStorage` 產生 12 碼 hex 的 `session_key`，每個 request 以 `X-Session-Key` header 帶上，未登入者的行為也能串成同一個 session。`device` 由後端解析 `User-Agent` 判定。

## 5. 失物追蹤（Member）

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/me/tracks` | 追蹤設定頁：列出我的追蹤 | `?status=` 可篩 | `Track[]`（分頁） |
| POST | `/api/me/tracks` | 追蹤設定頁：建立追蹤 | 見下方範例 | `Track` |
| GET | `/api/me/tracks/{track_id}` | 追蹤詳情：追蹤條件 | — | `Track` |
| GET | `/api/me/tracks/{track_id}/notifications` | 追蹤詳情：已通知的物品 | — | `Notification[]`（分頁，依 `notify_date` 新到舊） |
| PUT | `/api/me/tracks/{track_id}` | 追蹤設定頁：修改追蹤條件 | 同 `POST` | `Track` |
| PUT | `/api/me/tracks/{track_id}/status` | 追蹤設定頁：暫停或恢復追蹤 | `{ "status": "paused" }` 或 `"active"` | `Track` |
| DELETE | `/api/me/tracks/{track_id}` | 追蹤設定頁：刪除追蹤 | — | `null` |
| GET | `/api/me/reclaimed` | 我的帳號頁：找回紀錄 | — | `MyReclaimed[]`（分頁） |

- `expired` 的追蹤不可修改，也不可恢復為 `active`，回 `409 TRACK_EXPIRED`。
- 修改條件後，已通知的物品仍保留在通知列表中，可能不符合新條件；新條件只用於之後新登記的物品。
- 修改 `duration_days` 時，`expires_at` 仍從原 `created_at` 的隔天起算。
- 刪除追蹤時，其通知紀錄一併刪除。
- 找回紀錄以 `USER.phone_number` 比對 `ITEM_RECLAIMED.claimant_phone_number`，只回傳物品名稱與領回時間，不回傳 `ReclaimedInfo` 的領回者資料。點開單筆時以 `GET /api/items/{item_id}` 取得物品詳情。

```json
// POST /api/me/tracks
{
  "type_id": null,
  "building_ids": ["B001", "B014"],
  "keywords": ["雨傘", "折疊"],
  "colors": ["黑", "深藍"],
  "duration_days": 30
}

// 201
{
  "track_id": "K000000088",
  "type": null,
  "buildings": [{ "building_id": "B001", "name": "總圖書館" }, ...],
  "keywords": ["雨傘", "折疊"],
  "colors": ["黑", "深藍"],
  "created_at": "2026-11-24T10:00:00+08:00",
  "expires_at": "2026-12-25T00:00:00+08:00",
  "status": "active",
  "notified_count": 0
}
```

`null` 或空陣列代表該條件不限制。`expires_at` 依 proposal「從建立日隔天開始計算」由後端算。

## 6. 販售場次與預約（公開瀏覽，Member 預約）

| Method | Path | 用途 | 權限 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/sessions` | 販售場次列表頁 | 公開 | `?phase=upcoming\|ongoing\|ended`、`?authority_id=` 可篩 | `SessionSummary[]`（分頁） |
| GET | `/api/sessions/{session_id}` | 販售場次詳情頁：場次資訊與商品列表 | 公開 | — | `SessionDetail` |
| GET | `/api/sessions/{session_id}/items/{item_id}` | 販售商品詳情頁：商品資訊、是否已被預約、我的預約狀態 | 公開 | — | `SellingItemDetail` |
| POST | `/api/sessions/{session_id}/items/{item_id}/reserve` | 販售商品詳情頁：搶購預約 | Member | — | `Sale` |
| GET | `/api/me/sales` | 逾期拍賣頁：我的預約與交易狀態 | Member | `?status=` 可篩 | `Sale[]`（分頁） |
| POST | `/api/me/sales/{sale_id}/cancel` | 逾期拍賣頁：取消預約（僅 `pending_payment` 可取消） | Member | — | `Sale` |

```json
// GET /api/sessions/SESSION49001
{
  "session_id": "SESSION49001",
  "authority": {
    "user_id": "USER1002",
    "user_name": "總圖書館流通櫃台",
    "building": { "building_id": "B001", "name": "總圖書館" }
  },
  "start_time": "2026-12-01T12:00:00+08:00",
  "end_time": "2026-12-01T18:00:00+08:00",
  "phase": "ongoing",
  "item_count": 1,
  "items": [
    {
      "item_id": "ITEM1201291",
      "session_id": "SESSION49001",
      "selling_name": "黑色折疊傘",
      "photo_url": "https://pub-....r2.dev/SESSION49001/ITEM1201291.jpg",
      "price": 50,
      "availability": "available"
    }
  ]
}
```

```json
// POST /api/sessions/SESSION49001/items/ITEM1201291/reserve

// 201
{
  "sale_id": "D000000301",
  "item_id": "ITEM1201291",
  "session_id": "SESSION49001",
  "selling_name": "黑色折疊傘",
  "photo_url": "https://pub-....r2.dev/SESSION49001/ITEM1201291.jpg",
  "price": 50,
  "authority": {
    "user_id": "USER1002",
    "user_name": "總圖書館流通櫃台",
    "building": { "building_id": "B001", "name": "總圖書館" }
  },
  "order_time": "2026-12-01T12:00:01+08:00",
  "payment_deadline": "2026-12-08T12:00:01+08:00",
  "pickup_time": null,
  "status": "pending_payment"
}

// 409
{ "success": false, "message": "此物品已被其他人預約", "code": "ITEM_ALREADY_RESERVED" }
```

其他錯誤碼：`SESSION_NOT_STARTED`、`SESSION_ENDED`（`422`）。多人同時預約同一件物品時，只有一人成功，其餘收到 `409 ITEM_ALREADY_RESERVED`。預約成功後物品的 `current_status` 為 `pending_payment`。

### concurrent control

後端保證同時預約同一件物品時，後到者收到 `409 ITEM_ALREADY_RESERVED`。`GET /api/sessions/{id}` 與商品詳情每次回傳當下的 `availability`；前端可在收到 `409` 後重新取得，或定時 polling 更新畫面。

## 7. Authority 管理

所有 `/api/authority/*` 只接受 `authority_id = 目前登入者` 的操作，否則回 `403`。

### 7.1 物品

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/authority/items` | 物品管理頁：列出自己保管的物品 | 篩選參數同 `GET /api/items` | `ItemSummary[]`（分頁） |
| POST | `/api/authority/items` | 物品登錄頁：登錄新拾獲物品 | 見下方範例 | `AuthorityItemDetail` |
| GET | `/api/authority/items/{item_id}` | 物品管理詳情頁：物品資訊、狀態歷程、領回紀錄、上架紀錄 | — | `AuthorityItemDetail` |
| PUT | `/api/authority/items/{item_id}` | 物品管理詳情頁：修改物品資料 | 同 `POST`（僅 `claiming` 時允許） | `AuthorityItemDetail` |
| POST | `/api/authority/items/{item_id}/reclaim` | 認領登記：登錄領回者資料，物品轉為 `reclaimed` | 見下方範例 | `AuthorityItemDetail` |
| POST | `/api/authority/items/{item_id}/discard` | 待丟棄清單：登記實際丟棄，`waiting_discard` → `discarded` | — | `AuthorityItemDetail` |

新登錄物品的 `current_status` 為 `claiming`。`record_time` 預設為現在，`authority_id` 取自登入者，不由前端傳。

```json
// POST /api/authority/items
{
  "name": "黑色折疊傘",
  "type_id": "TYPE18",
  "colors": ["黑"],
  "description": "握把有貼紙",
  "found_time": "2026-11-20T14:30:00+08:00",
  "found_building_id": "B001",
  "found_floor": "3F",
  "location_description": "自習區靠窗座位"
}
```

```json
// POST /api/authority/items/{item_id}/reclaim
{
  "claimant_name": "王小明",
  "claimant_phone_number": "0912345678",
  "claimant_student_id": "B13705099",
  "claimant_id_last4": "1234",
  "reclaimed_time": "2026-11-24T15:00:00+08:00"
}
```

### 7.2 逾期處理清單

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/authority/overdue` | 逾期處理頁：今日可安排上架的物品（`overdue_pending` 且類別 `overdue_action = sell`） | `?list=sellable` | `ItemSummary[]`（分頁） |
| GET | `/api/authority/overdue` | 逾期處理頁：待丟棄的物品（`waiting_discard`） | `?list=discard` | `ItemSummary[]`（分頁） |

### 7.3 販售場次與上架

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/authority/sessions` | 逾期拍賣管理頁：列出自己的場次 | `?phase=` 可篩 | `SessionSummary[]`（分頁） |
| POST | `/api/authority/sessions` | 逾期拍賣管理頁：建立場次 | `start_time`、`end_time` | `SessionDetail` |
| GET | `/api/authority/sessions/{session_id}` | 場次管理頁：場次資訊與已上架商品 | — | `SessionDetail` |
| PUT | `/api/authority/sessions/{session_id}` | 場次管理頁：修改場次時間 | `start_time`、`end_time`（僅開始前） | `SessionDetail` |
| DELETE | `/api/authority/sessions/{session_id}` | 場次管理頁：刪除場次 | —（僅開始前） | `null` |
| POST | `/api/authority/sessions/{session_id}/items` | 場次管理頁：上架物品，物品轉為 `pending_sale` | `item_id`、`selling_name`、`price` | `SellingItemSummary` |
| PUT | `/api/authority/sessions/{session_id}/items/{item_id}` | 場次管理頁：修改刊登名稱與價格 | `selling_name`、`price`（僅開始前） | `SellingItemSummary` |
| PUT | `/api/authority/sessions/{session_id}/items/{item_id}/photo` | 場次管理頁：上傳或替換商品照片 | multipart，欄位 `photo`（僅開始前） | `SellingItemSummary` |
| DELETE | `/api/authority/sessions/{session_id}/items/{item_id}` | 場次管理頁：下架物品，物品回到 `overdue_pending` | —（僅開始前） | `null` |

場次開始後的修改一律回 `409 SESSION_LOCKED`。上架時 `photo_url` 為 `null`，照片另外上傳。

### 圖片上傳

照片由後端代傳。前端以 multipart 把檔案送到上面的 `photo` endpoint，後端依路徑規則 `<session_id>/<item_id>.<副檔名>` 上傳到 Cloudflare R2，並寫入 `SELLING_ITEM.photo_url`。R2 金鑰只存在後端。檔案類型限 jpg、png、webp，大小上限 5 MB。

### 7.4 交易

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/authority/sales` | 交易管理頁：查詢自己場次的預約與交易 | `?session_id=`、`?status=` 可篩 | `AuthoritySale[]`（分頁） |
| POST | `/api/authority/sales/{sale_id}/confirm-payment` | 交易管理頁：確認付款，交易轉為 `completed`、物品轉為 `sold` | — | `AuthoritySale` |
| POST | `/api/authority/sales/{sale_id}/pickup` | 交易管理頁：登記取貨時間 | — | `AuthoritySale` |

## 8. 後端備註

- 排程（後端負責）：每日 18:00 比對追蹤並寄信、追蹤到期、物品逾期轉 `overdue_pending`／`waiting_discard`、場次開始時 `pending_sale` → `selling`、預約超過 7 天未付款轉取消。
- Demo 手動觸發：`POST /api/internal/jobs/{job_name}/run`，只在 `APP_ENV=local` 時註冊，或要求 header `X-Internal-Key`。`job_name` 為 `notify_tracks`、`expire_tracks`、`overdue_items`、`start_sessions`、`expire_sales`。body 可帶 `{ "now": "2026-12-09T00:00:00+08:00" }` 假設目前時間，用來 demo「7 天未付款自動取消」而不必真的等 7 天。回傳 `data` 為 `{ "job_name", "affected": 12 }`。
- Admin：課程規格寫明系統管理員不需登入系統，建築物、類別、Authority 帳號以 seed SQL 建立，不做 API。
- 5 個分析 SQL：資料分析師同樣不需登入，不提供 API，於報告與 demo 中直接執行。

## 9. 未定案

- 地圖：前端放一張臺大校園地圖，點擊建築物後以 `building_id` 呼叫 `GET /api/items?building_id=`。建築物與地圖圖形的對應關係由前端 / 後端維護？
- Authority 物品詳情：`AuthorityItemDetail` 目前一併回傳 `status_history` 與 `listings`，前提是兩者顯示在同一頁。如果前端放在不同頁面或分開載入，可以改成兩支 API。
- 找回紀錄：`MyReclaimed` 目前回 `ItemRef`（只有 `item_id`、`name`），點開單筆前端再以 `GET /api/items/{item_id}` 取得詳情。如果找回紀錄列表需要直接顯示類別、拾獲建築物、保管單位等資訊，可以改為 `ItemSummary`。
- 追蹤自動停止後的狀態：登記領回時，系統以領回者電話比對帳號，並自動停止該帳號中符合此物品特徵的追蹤。`MEMBER_TRACK.status` 目前只有 `active`、`paused`、`expired`，沒有對應「已找回而結束」的值。可能需要新增狀態（例如 `fulfilled`）。
