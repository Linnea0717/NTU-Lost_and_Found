# API 格式

## 0. 共通約定

| 項目 | 約定 |
| --- | --- |
| 風格 | REST + JSON，base path `/api` |
| 驗證 | `Authorization: Bearer <JWT>` |
| 更新語意 | 一律用 `PUT`，不用 `PATCH` |
| 欄位命名 | snake_case |
| 時間 | ISO 8601 含時區，例如 `2026-11-24T18:00:00+08:00`；request 中不含時區的時間（例如 `datetime-local` 的 `2026-11-24T18:00`）視為臺北時間 |
| 多值屬性 | 陣列，例如 `"colors": ["黑色", "灰色"]` |
| 狀態值 | 回傳 schema 的 enum 字串（`claiming`、`pending_payment`…），中文標籤由前端對照 |

前端頁面與 API 同源：後端同時提供 `frontend/` 的靜態檔案，前端以相對路徑 `/api` 呼叫，不需要 CORS。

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

下列 `POST` 成功時回 `201`：註冊、建立追蹤、預約、登錄物品、建立場次、上架物品、Admin 建立 Authority、建築物與類別。其他成功的請求（含登記領回、處置、取消預約、確認付款）回 `200`。

常用 HTTP status：`401` 未登入或 token 過期、`403` 無權限（例如非自己的物品）、`404` 不存在、`409` 狀態衝突（搶購失敗、場次已開始不能改）、`422` 參數或欄位驗證失敗、違反 business rule。

### 共通錯誤碼

下表為不屬於特定 API 的錯誤碼；各 API 的業務錯誤碼列在所屬章節。

| HTTP status | `code` | `message` | 發生情境 |
| --- | --- | --- | --- |
| `400` | `BAD_REQUEST` | 請求格式錯誤 | request 無法解析，例如損毀的 multipart 內容 |
| `401` | `UNAUTHORIZED` | 請先登入 | 未帶 token，或 token 無效、過期 |
| `403` | `FORBIDDEN` | 沒有權限 | 角色不符，或操作不屬於自己的資源 |
| `404` | `NOT_FOUND` | 找不到資源 | 路徑不存在，或指定的資源不存在 |
| `405` | `METHOD_NOT_ALLOWED` | 不支援此操作 | 路徑存在，但不支援該 HTTP method |
| `422` | `VALIDATION_FAILED` | 輸入資料有誤 | query、path 參數或 body 欄位驗證失敗（含 JSON 格式錯誤），`errors` 列出有問題的欄位 |
| `422` | `PAGE_LIMIT_EXCEEDED` | 只能瀏覽前 1000 筆，請增加篩選條件 | 請求超出前 1000 筆的頁數，見「分頁」 |
| `500` | `INTERNAL_ERROR` | 伺服器發生錯誤，請稍後再試 | 未預期的錯誤；回應不含例外內容 |
| 其他 | `HTTP_ERROR` | 請求失敗 | 上列以外的 HTTP 錯誤 |

`400`～`405` 的 `message` 為預設值；後端指定更具體的訊息時（例如「找不到此物品」），以該訊息取代。

### 分頁

`ITEM` 是百萬筆等級的大表，分頁方式會直接影響效能分析。分頁欄位放在 `meta`，可以有不同格式。

| 方式 | 適合用於 | query | `meta` | SQL |
| --- | --- | --- | --- | --- |
| Cursor（keyset） | 資料量大的列表 | `?limit=20&cursor=...` | `{ "next_cursor": "...", "has_more": true }` | `WHERE (record_time, item_id) < (?, ?) ORDER BY record_time DESC, item_id DESC LIMIT ?` |
| Offset | 資料量小或不太常翻到後面的列表 | `?page=1&page_size=20` | `{ "page": 1, "page_size": 20, "total": 135, "total_capped": false }` | `LIMIT ? OFFSET ?` 加 `COUNT(*)` |

經討論決定使用 offset，因為使用者通常會使用篩選條件，篩選後相關結果應該要在幾頁內，不會明顯變慢。

`page` 從 1 開始；`page_size` 預設 20，範圍 1～100。超出範圍時回 `422 VALIDATION_FAILED`，`errors` 標出有問題的參數。

列表最多只能翻到前 1000 筆，`total` 的上限也是 1000，避免對百萬筆資料做完整的 `COUNT(*)`：

- 符合筆數不超過 1000 時，`total` 為實際筆數，`total_capped` 為 `false`。
- 超過 1000 時，回 `"total": 1000, "total_capped": true`，前端顯示「1000+ 筆，只顯示前 1000 筆，請增加篩選條件」。
- 頁數上限為 `ceil(total / page_size)`；請求超出前 1000 筆的頁數（`(page - 1) × page_size ≥ 1000`）時回 `422 PAGE_LIMIT_EXCEEDED`。

```sql
SELECT COUNT(*) FROM (
  SELECT 1 FROM item WHERE <篩選條件> LIMIT 1001
) AS t;
```

部分列表在 `meta` 另外附上各狀態或各類型的筆數（`status_counts`、`type_counts`），供前端的分頁籤顯示數字，各項同樣以 1000 為上限。

## 1. 回傳資料格式

`data` 不直接回傳資料表的所有欄位，而是由下列格式組成，各 endpoint 標明回傳哪一種。

- `users.passwd` 一律不回傳；`users.status` 只在 Admin API（`AdminUser`）回傳。公開 API 不回傳 `ITEM_RECLAIMED`、`ITEM_STATUS` 歷程與買家資料。
- response 中的關聯物件（FK）以巢狀的 `...Ref` 物件呈現，例如 `"type": { "type_id": "TYPE17", "name": "水壺、水杯" }`；request body 只送 ID，例如 `"type_id": "TYPE17"`。
- 顏色是例外：request 與 response 都以 `color.color_name` 字串表示，例如 `"colors": ["黑色"]`，由後端與 `color_id` 互轉。
- 可為空的欄位一律出現，值為 `null`，不省略。
- 標「計算」的欄位不存在資料表中，由後端算出。

### 關聯物件

| 格式 | 欄位 |
| --- | --- |
| `BuildingRef` | `building_id`、`name` |
| `TypeRef` | `type_id`、`name` |
| `AuthorityRef` | `user_id`、`user_name`、`building`（`BuildingRef`） |
| `ItemRef` | `item_id`、`name` |
| `SessionRef` | `session_id`、`start_time`、`end_time` |
| `UserRef` | `user_id`、`user_name` |

`AuthorityRef` 不含聯絡方式；需要顯示保管單位的 `email`、`phone_number` 時，以 `GET /api/authorities/{authority_id}` 取得 `Authority`。

### 帳號與基礎資料

| 格式 | 欄位 |
| --- | --- |
| `Me` | `user_id`、`user_name`、`email`、`phone_number`、`role`（`member`、`authority`、`admin`）、`building`（`BuildingRef`，僅 Authority 有值，其他角色為 `null`） |
| `AdminUser` | `Me` 加上 `status`（`active`、`deleted`） |
| `Building` | `building_id`、`name`、`department` |
| `Type` | `type_id`、`name`、`max_claim_days`、`overdue_action`、`max_preserve_days`（來自 `SELL_RULE`；該類別沒有 `SELL_RULE` 紀錄時為 `null`） |
| `Authority` | `AuthorityRef` 加上 `email`、`phone_number` |

### 遺失物

| 格式 | 欄位 |
| --- | --- |
| `ItemSummary` | `item_id`、`name`、`type`（`TypeRef`）、`colors`、`found_time`、`record_time`、`found_building`（`BuildingRef`）、`found_floor`、`authority`（`AuthorityRef`）、`current_status`、`claim_deadline`（計算：從 `record_time` 的隔天（臺北時間）起算 `max_claim_days` 天，期滿隔日 00:00；例如 11/24 登記、30 天 → 12/25 00:00） |
| `ItemDetail` | `ItemSummary` 加上 `description`、`location_description` |
| `AuthorityItemDetail` | `ItemDetail` 加上 `status_history`（`StatusHistoryEntry[]`）、`reclaimed`（`ReclaimedInfo`，未領回為 `null`）、`listings`（`ListingRef[]`）、`preserve_deadline`（計算：`claim_deadline + max_preserve_days`，沒有 `SELL_RULE` 紀錄的類別為 `null`） |
| `StatusHistoryEntry` | `status`、`last_update_time` |
| `ReclaimedInfo` | `claimant_user_id`（以認領碼連結的會員，未連結為 `null`）、`claimant_student_id`、`claimant_name`、`claimant_phone_number`、`claimant_id_last4`、`reclaimed_time` |
| `ListingRef` | `session_id`、`start_time`、`end_time`、`selling_name`、`price` |
| `OverdueItem` | `ItemSummary` 加上 `overdue_action`（物品類別的處理方式）、`preserve_deadline`、`active_sessions`（`SessionRef[]`，此物品已上架且尚未結束的場次） |
| `DisposalItem` | `ItemSummary` 加上 `overdue_action`、`waiting_since`（轉為 `waiting_disposal` 的時間，取自 `ITEM_STATUS`） |

`status_history` 依 `last_update_time` 排序，`listings` 是該物品歷次上架的場次，依 `start_time` 排序。兩者每件物品通常只有數筆，與物品資料由同一支 API 回傳。

`AuthorityItemDetail` 範例：

```json
{
  "item_id": "ITEM1201291",
  "name": "黑色折疊傘",
  "type": { "type_id": "TYPE18", "name": "雨傘" },
  "colors": ["黑色"],
  "found_time": "2026-08-20T14:30:00+08:00",
  "record_time": "2026-08-20T16:05:00+08:00",
  "found_building": { "building_id": "BD014", "name": "總圖書館" },
  "found_floor": "3F",
  "authority": {
    "user_id": "USER0049",
    "user_name": "總圖一樓服務台",
    "building": { "building_id": "BD014", "name": "總圖書館" }
  },
  "current_status": "sold",
  "claim_deadline": "2026-09-19T16:05:00+08:00",
  "description": "握把有貼紙",
  "location_description": "自習區靠窗座位",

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
| `Track` | `track_id`、`types`（`TypeRef[]`）、`buildings`（`BuildingRef[]`）、`keywords`、`colors`、`created_at`、`expires_at`、`status`（`active`、`paused`、`expired`、`found`）、`notified_count`（計算）、`recent_notifications`（`NotificationBrief[]`，最近 5 筆，依 `notify_date` 新到舊） |
| `Notification` | `notification_id`、`notify_date`、`item`（`ItemSummary`） |
| `NotificationBrief` | `notification_id`、`notify_date`、`item`（`ItemRef`） |
| `MyReclaimed` | `item`（`ItemSummary`）、`reclaimed_time` |

`types`／`buildings`／`keywords`／`colors` 為空陣列，代表該條件不限制。

### 販售與交易

| 格式 | 欄位 |
| --- | --- |
| `SessionSummary` | `session_id`、`authority`（`AuthorityRef`）、`start_time`、`end_time`、`phase`（計算：`upcoming`、`ongoing`、`ended`）、`item_count`（計算）、`sold_count`（計算：此場次 `completed` 的交易數） |
| `SessionDetail` | `SessionSummary` 加上 `items`（`SellingItemSummary[]`） |
| `SellingItemSummary` | `item_id`、`session_id`、`selling_name`、`photo_url`、`price`、`type`（`TypeRef`）、`description`、`availability`（計算：`available`、`reserved`、`sold`） |
| `SellingItemDetail` | `SellingItemSummary` 加上 `session`（`SessionSummary`）、`colors`、`my_sale`（`Sale` 或 `null`） |
| `Sale` | `sale_id`、`item_id`、`session`（`SessionRef`）、`selling_name`、`photo_url`、`price`、`type`（`TypeRef`）、`authority`（`AuthorityRef`，付款與取貨的單位）、`order_time`、`payment_deadline`（計算：`order_time + 7 天`）、`pickup_time`、`status`（`pending_payment`、`completed`、`cancelled`、`expired`） |
| `AuthoritySale` | `Sale` 加上 `buyer`（`user_id`、`user_name`、`phone_number`、`email`） |

- 同一件物品可以同時上架在多個場次（見 7.3）。`availability` 以「此場次」的交易判斷：`reserved` 代表此場次有 `pending_payment` 交易，`sold` 代表此場次有 `completed` 交易。
- 物品在其他場次已有 `pending_payment` 或 `completed` 交易時，不出現在此場次的 `items` 中，也不計入 `item_count`。
- `my_sale`：登入的 Member 對此商品有 `pending_payment` 或 `completed` 交易時為該筆 `Sale`，否則為 `null`；未登入時一律為 `null`。前端據此顯示「預約」「待付款」或「已購買」。

### 系統紀錄

| 格式 | 欄位 |
| --- | --- |
| `LogEntry` | `time`、`type`（`item`、`sale`、`reclaim`、`track`）、`event`（見下表）、`item`（`ItemRef` 或 `null`）、`sale_id`、`track_id`、`status`、`claimant_name`、`actor`（`UserRef`） |

| `type` | `event` | 來源 | `time` | `actor` | 其他欄位 |
| --- | --- | --- | --- | --- | --- |
| `item` | `item_status` | `ITEM_STATUS` | `last_update_time` | 保管單位 | `status`：變更後的狀態 |
| `sale` | `sale_ordered` | `SALES` | `order_time` | 買家 | `sale_id` |
| `sale` | `sale_picked_up` | `SALES` | `pickup_time` | 場次的保管單位 | `sale_id` |
| `reclaim` | `reclaimed` | `ITEM_RECLAIMED` | `reclaimed_time` | 保管單位 | `claimant_name` |
| `track` | `track_created` | `MEMBER_TRACK` | `created_at` | 會員 | `track_id`，`item` 為 `null` |
| `track` | `notification_sent` | `NOTIFICATION` | `notify_date` | 會員 | `track_id` |

不適用的欄位為 `null`。`SALES` 沒有記錄付款、取消、逾期的時間，因此交易只有預約與取貨兩種事件。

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

- 註冊的新資料 `role` 固定為 `member`。Authority 帳號由 Admin 建立（8.1），Admin 帳號以 seed SQL 建立。
- `token` 有效期 7 天，過期後需要登入的 API 回 `401`。登出時前端丟棄 token 即可，`POST /api/auth/logout` 只確認 token 仍有效。
- `email` 去除前後空白並轉為小寫後儲存與比對，登入時不區分大小寫。
- 登入：帳號不存在或密碼錯誤一律回 `401 INVALID_CREDENTIALS`，不透露 email 是否已註冊；密碼正確但 `users.status = deleted` 時回 `403 ACCOUNT_DISABLED`。
- 刪除帳號為 soft delete，設 `users.status = deleted`。Authority 與 Admin 不能自行刪除帳號（`403`），Authority 帳號由 Admin 停用。帳號刪除或停用後，尚未過期的 token 也立即失效（`401`）。
- 密碼至少 8 個字元、最多 72 bytes（UTF-8）；`PUT /api/me/password` 的 `old_passwd` 不正確或 `new_passwd` 與舊密碼相同時，回 `422 VALIDATION_FAILED`。
- Authority 的 `user_name` 為處室名稱，由 Admin 修改（8.1）；Authority 以 `PUT /api/me` 送出與原本不同的 `user_name` 時回 `422 VALIDATION_FAILED`。
- `PUT /api/me`、`POST /api/auth/register` 的 `email` 或 `phone_number` 與其他帳號重複時，回 `422 VALIDATION_FAILED`，`errors` 的 key 為重複的欄位。
- `phone_number` 只能是數字（DB CHECK `^[0-9]+$`），最多 20 位。後端先移除 `-` 與空白再驗證，例如 `0912-345-678` 存為 `0912345678`；`ITEM_RECLAIMED.claimant_phone_number` 同一規則。
- `user_name` 去除前後空白後為 1～20 字；`email` 須為 `名稱@網域` 的格式且網域含 `.`（例如 `b13705034@ntu.edu.tw`），最多 254 字元。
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
| GET | `/api/colors` | 顏色選項 | — | `string[]`，依 `color_id` 排序，例如 `["黑色", "白色", "藍色"]` |
| GET | `/api/buildings/claiming-counts` | 依地點搜尋頁：各建築物招領中的物品數 | — | `{ "BD014": 12, "BD305": 3, ... }` |
| GET | `/api/types/claiming-counts` | 依類別搜尋頁：各類別招領中的物品數 | — | `{ "TYPE18": 30, ... }` |

- 顏色選項取自 `color` 資料表；寫入物品與追蹤時，顏色名稱不在表中回 `422 VALIDATION_FAILED`。
- 建築物、類別、顏色幾乎不變，前端可在啟動時抓一次快取，作為篩選選項與表單的下拉選單。
- 招領中件數隨物品登記與領回變動，與上述清單分開提供，前端不快取。只列出件數大於 0 的 `building_id`、`type_id`。
- `{authority_id}` 即 Authority 的 `user_id`，前端從物品、場次、交易中的 `authority.user_id` 取得。
- 校園地圖：地圖區塊與 `building_id` 的對照由前端以 JSON 維護，後端不提供地圖資料。點擊建築物後以 `GET /api/items?building_id=&status=claiming` 查詢該建築物的物品。

## 4. 遺失物查詢（公開）

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/items` | 首頁搜尋、遺失物列表：關鍵字搜尋與條件篩選 | query 見下表 | `ItemSummary[]`（分頁） |
| GET | `/api/items/{item_id}` | 遺失物詳情頁 | — | `ItemDetail` |
| GET | `/api/authorities/{authority_id}` | 保管單位詳情頁：名稱、所在建築物、聯絡方式 | — | `Authority` |

`GET /api/items` 的 query 參數：

| 參數 | 說明 |
| --- | --- |
| `q` | 關鍵字，比對 `item.name`、`item.description`、`item.location_description` 與類別名稱 `type.name`，不分大小寫的部分比對 |
| `type_id` | 可多選：`type_id=TYPE01&type_id=TYPE02` |
| `color` | 可多選，顏色名稱 |
| `building_id` | 可多選；地圖點建築物時帶單一值 |
| `floor` | 拾獲樓層，例如 `3F`、`B1`，不分大小寫的完全比對 |
| `status` | 可多選，任一 `current_status`；不帶或為 `all` 時不限狀態 |
| `found_from`、`found_to` | 拾獲日期區間（臺北時間的日期，含頭尾兩天） |
| `sort` | `record_time_desc`（預設）、`found_time_desc` |
| `page`、`page_size` | 分頁 |

- 不同參數之間為「且」，同一參數的多個值為「或」：`type_id=TYPE17&type_id=TYPE18&color=黑色` 為「類別是水壺或雨傘，且有黑色」。
- `q`、`floor`、`type_id`、`color`、`building_id` 的值去除前後空白後為空字串時視為未指定，例如 `?type_id=`；`q` 中的 `%`、`_` 以字面比對。
- 排序時間相同的物品依 `item_id` 由大到小排列，翻頁時順序固定。
- `status`、`sort` 不是允許的值，或 `found_from` 晚於 `found_to` 時，回 `422 VALIDATION_FAILED`。
- `GET /api/items/{item_id}` 物品不存在、`GET /api/authorities/{authority_id}` 不是 Authority 的 `user_id` 時回 `404 NOT_FOUND`。已停用的 Authority 照常回傳，停用前登錄的物品仍以它為保管單位。

### 公開可見的物品狀態

公開 API 允許查詢所有狀態，`status` 不帶時不篩選。

- 歷史資料中多數物品已是 `reclaimed`、`disposed`，前端篩選器預設為 `claiming`，由使用者自行放寬，否則列表會被舊物品佔滿。
- 公開詳情只回 `current_status`，不回 `ITEM_RECLAIMED` 的領回者資料與 `ITEM_STATUS` 歷程；這兩者只在 Authority API 中提供。

### NoSQL 行為紀錄

後端自動寫入 MongoDB `user_event`，前端不需另外呼叫：

- `search`：`GET /api/items` 帶 `q` 或任一篩選條件時寫入，含 `result_count`。
- `view_listing`：`GET /api/sessions/{session_id}/items/{item_id}`（販售商品詳情）時寫入。遺失物詳情 `GET /api/items/{id}` 不記錄。
- Authority 與 Admin 的管理 API（`/api/authority/*`、`/api/admin/*`）不記錄。

前端在 `sessionStorage` 產生 12 碼 hex 的 `session_key`，每個 request 以 `X-Session-Key` header 帶上，未登入者的行為也能串成同一個 session。`device` 由後端解析 `User-Agent` 判定。

寫入規則：

- `search` 的觸發條件為 `q`、`type_id`、`color`、`building_id`、`status`、`floor`、`found_from`、`found_to` 任一有值；`sort`、`page`、`page_size` 不算，`status=all` 與空白的值視為未指定。翻頁時每一頁各寫入一筆。
- `search.payload.filters` 沿用既有資料的格式，不記錄 `status`、`floor`。`keyword` 為去除前後空白後的 `q`。`result_count` 為 `meta.total`，超過 1000 筆時記為 1000。
- `view_listing` 只在回 `200` 時寫入。`already_reserved` 為此商品在此場次的 `availability` 不是 `available`（在其他場次已被預約時 API 回 `404`，不寫入）。`session_live`、`seconds_to_start` 以事件的 `ts` 計算。
- 已登入時記錄 `user_id`（不限角色）。`X-Session-Key` 不是 12 碼 hex 時 `session_key` 記為 `null`；大寫轉為小寫。
- `device`：`User-Agent` 含 `Mobi`、`Android`、`iPhone`、`iPad`、`iPod` 時為 `mobile`（平板也歸為 `mobile`），其餘與沒有 `User-Agent` 時為 `desktop`。
- 事件在回應送出後才寫入；MongoDB 無法連線時，API 照常回應，錯誤只寫 log。連線、選擇伺服器與讀寫的逾時皆為 2 秒。

## 5. 失物追蹤與找回紀錄（Member）

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/me/tracks` | 追蹤設定頁：列出我的追蹤 | `?status=` 可篩 | `Track[]`（分頁） |
| POST | `/api/me/tracks` | 追蹤設定頁：建立追蹤 | 見下方範例 | `Track` |
| GET | `/api/me/tracks/{track_id}` | 追蹤詳情：追蹤條件 | — | `Track` |
| GET | `/api/me/tracks/{track_id}/notifications` | 追蹤詳情：已通知的物品 | — | `Notification[]`（分頁，依 `notify_date` 新到舊） |
| PUT | `/api/me/tracks/{track_id}` | 追蹤設定頁：修改追蹤條件 | 同 `POST` | `Track` |
| PUT | `/api/me/tracks/{track_id}/status` | 追蹤設定頁：暫停或恢復追蹤 | `{ "status": "paused" }` 或 `"active"` | `Track` |
| DELETE | `/api/me/tracks/{track_id}` | 追蹤設定頁：刪除追蹤 | — | `null` |
| POST | `/api/me/claim-code` | 我的帳號頁：臨櫃認領時出示的認領碼 | — | `{ user_id, claim_code, expires_at }` |
| GET | `/api/me/reclaimed` | 我的帳號頁：找回紀錄 | — | `MyReclaimed[]`（分頁） |

- `expired`、`found` 的追蹤不可修改條件，也不可暫停或恢復，回 `409 TRACK_EXPIRED`（「已到期或已找到的追蹤不可修改」），只能刪除。`expires_at` 已過、但排程 `expire_tracks` 尚未轉為 `expired` 的追蹤同樣回 `409 TRACK_EXPIRED`。
- `PUT .../status` 只接受 `active`、`paused`，其他值回 `422 VALIDATION_FAILED`；設為目前的狀態時不變更，照常回傳 `Track`。
- `duration_days` 為 1～180 的整數；`type_ids`、`building_ids`、`colors` 中有查不到的值時回 `422 VALIDATION_FAILED`，`errors` 列出所有有問題的欄位。`keywords` 去除前後空白後須為 1～100 字，空白的關鍵字回 `422`。重複的值只記錄一次。
- 修改條件後，已通知的物品仍保留在通知列表中，可能不符合新條件；新條件只用於之後新登記的物品。
- 修改 `duration_days` 時，`expires_at` 仍以原 `created_at` 計算；計算出的 `expires_at` 已過時回 `422 VALIDATION_FAILED`（`errors.duration_days`），追蹤不變更。
- 刪除追蹤時，其通知紀錄一併刪除。任何狀態的追蹤都可刪除。
- 追蹤不存在回 `404 NOT_FOUND`；不是自己的追蹤回 `403 FORBIDDEN`。
- `GET /api/me/tracks` 依 `created_at` 新到舊排列；`status` 可多選，`all` 視為不篩選，不是允許的值時回 `422 VALIDATION_FAILED`。
- `types` 依 `type_id`、`buildings` 依 `building_id`、`keywords` 依字串、`colors` 依 `color_id` 排列。
- 追蹤列表以 `recent_notifications` 顯示最近的通知；超過 5 筆時，以 `GET /api/me/tracks/{track_id}/notifications` 取得完整列表。同一時間的通知依 `notification_id` 新到舊。

追蹤條件的比對（排程 `notify_tracks` 與登記領回時以認領碼把追蹤設為 `found`，都使用此規則）：

- 類別、建築物、關鍵字、顏色四種條件須全部符合；同一種條件內的多個值符合任一即可；空陣列代表不限制。
- 類別比對 `item.type_id`，建築物比對 `item.found_building_id`。
- 關鍵字以不分大小寫的部分比對 `item.name`、`item.description`；關鍵字中的 `%`、`_` 照字面比對。
- 顏色以 `color_id` 比對：物品的任一顏色在追蹤的顏色中即符合。

排程 `notify_tracks`（每日 18:00）另外限定：

- 只比對 `active` 且 `expires_at` 未到的追蹤；帳號已刪除的會員不通知。
- 只比對過去 24 小時內登記（`record_time`）、目前仍為 `claiming`，且在追蹤建立之後登記的物品。暫停期間登記的物品，恢復追蹤後不補通知。
- 同一追蹤與同一物品只通知一次。
- 寫入 `NOTIFICATION` 後寄信給會員，每位會員一封，列出這次符合的所有物品；寄信失敗不影響已寫入的通知。

```json
// POST /api/me/tracks
{
  "type_ids": ["TYPE18"],
  "building_ids": ["BD014", "BD305"],
  "keywords": ["雨傘", "折疊"],
  "colors": ["黑色", "藍黑色"],
  "duration_days": 30
}

// 201
{
  "track_id": "TRACK0263",
  "types": [{ "type_id": "TYPE18", "name": "雨傘" }],
  "buildings": [{ "building_id": "BD014", "name": "總圖書館" }, { "building_id": "BD305", "name": "辜振甫圖書館（社科圖）" }],
  "keywords": ["雨傘", "折疊"],
  "colors": ["黑色", "藍黑色"],
  "created_at": "2026-11-24T10:00:00+08:00",
  "expires_at": "2026-12-25T00:00:00+08:00",
  "status": "active",
  "notified_count": 0,
  "recent_notifications": []
}
```

空陣列代表該條件不限制。`expires_at` 由後端計算：建立日（臺北時間）加 `duration_days` 再加 1 天的 00:00（`+08:00`），即從建立日隔天開始計算。例如 11/24 建立、30 天，到期為 `2026-12-25T00:00:00+08:00`。

### 認領碼與找回紀錄

會員到保管單位領回物品時，可出示認領碼，讓這筆領回紀錄連結到自己的帳號：

1. 會員在「我的帳號」頁呼叫 `POST /api/me/claim-code`，畫面顯示 `user_id` 與 6 位數的 `claim_code`。
2. Authority 照常核對身分與物品特徵，登記領回時另填 `claimant_user_id` 與 `claim_code`（7.1）。
3. 驗證通過時，後端把會員寫入 `ITEM_RECLAIMED.claimant_user_id`，並把該會員符合此物品特徵的 `active`、`paused` 追蹤設為 `found`。

```json
// POST /api/me/claim-code
// 200
{ "user_id": "USER1036", "claim_code": "482913", "expires_at": "2026-12-02T15:20:00+08:00" }
```

- `claim_code` 為後端以密鑰對 `user_id` 與 10 分鐘時間區間計算的 HMAC，不儲存於資料庫。時間區間從臺北時間的整 10 分鐘開始（例如 15:10～15:20），同一區間內重複呼叫得到相同的碼。
- 認領碼在所屬區間與下一個區間內有效，`expires_at` 為下一個區間的結束時間：例如 15:13 或 15:19 取得的碼，`expires_at` 都是 15:30，從取得起算有效 10～20 分鐘。進入下一個區間後再呼叫會得到新的碼，先前的碼在其 `expires_at` 前仍有效。
- 這兩支 API 只接受 Member，其他角色回 `403 FORBIDDEN`。
- 認領碼不是領回的條件：沒有帳號或沒有出示認領碼的人照常領回，`claimant_user_id` 為 `null`。
- 設為 `found` 的追蹤依上方「追蹤條件的比對」判斷；`expires_at` 已過的追蹤視為到期，不設為 `found`。
- 找回紀錄（`GET /api/me/reclaimed`）列出 `claimant_user_id` 為自己的領回紀錄，依 `reclaimed_time` 新到舊，只回傳物品摘要與領回時間，不回傳 `ReclaimedInfo` 的領回者資料。點開單筆時以 `GET /api/items/{item_id}` 取得物品詳情。

## 6. 販售場次與預約（公開瀏覽，Member 預約）

| Method | Path | 用途 | 權限 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/sessions` | 販售場次列表頁 | 公開 | `?phase=`（可多選：`upcoming`、`ongoing`、`ended`）、`?authority_id=` 可篩 | `SessionSummary[]`（分頁） |
| GET | `/api/sessions/{session_id}` | 販售場次詳情頁：場次資訊與商品列表 | 公開 | — | `SessionDetail` |
| GET | `/api/sessions/{session_id}/items/{item_id}` | 販售商品詳情頁：商品資訊、是否已被預約、我的預約狀態 | 公開 | — | `SellingItemDetail` |
| POST | `/api/sessions/{session_id}/items/{item_id}/reserve` | 販售商品詳情頁：搶購預約 | Member | — | `Sale` |
| GET | `/api/me/sales` | 逾期拍賣頁：我的預約與交易狀態 | Member | `?status=` 可篩 | `Sale[]`（分頁，`meta.status_counts`） |
| POST | `/api/me/sales/{sale_id}/cancel` | 逾期拍賣頁：取消預約（僅 `pending_payment` 可取消） | Member | — | `Sale` |

- `phase` 依請求當下的時間計算：早於 `start_time` 為 `upcoming`，`start_time` 起（含）至 `end_time` 前為 `ongoing`，`end_time` 起（含）為 `ended`。
- `GET /api/sessions` 依 `ongoing`、`upcoming`、`ended` 的順序排列，同一階段內依 `start_time` 由早到晚，再依 `session_id`。拍賣會列表與保管單位頁帶 `phase=ongoing&phase=upcoming`；不帶 `phase` 時不限階段。`phase` 不是允許的值時回 `422 VALIDATION_FAILED`。`authority_id` 去除前後空白後為空字串時視為未指定；不是 Authority 的 `user_id` 時回空列表。
- `SessionDetail.items` 依 `item_id` 排列。
- 場次不存在時，`GET /api/sessions/{session_id}` 與商品詳情回 `404 NOT_FOUND`；物品沒有上架在此場次時，商品詳情同樣回 `404 NOT_FOUND`。
- 商品在其他場次已被預約或售出時，`GET /api/sessions/{session_id}/items/{item_id}` 回 `404 ITEM_RESERVED_ELSEWHERE`。
- 商品詳情不需登入；帶 token 時用來判斷 `my_sale`。token 無效、過期或帳號已停用時視為未登入，不回 `401`。
- `GET /api/me/sales` 依 `order_time` 新到舊排列；`status` 可多選，`all` 視為不篩選，不是允許的值時回 `422 VALIDATION_FAILED`。
- `GET /api/me/sales` 的 `meta.status_counts` 為各 `sales.status` 的筆數，例如 `{ "pending_payment": 1, "completed": 3, "cancelled": 0, "expired": 1 }`，不受 `status` 篩選影響。

```json
// GET /api/sessions/SESSION49001
{
  "session_id": "SESSION49001",
  "authority": {
    "user_id": "USER0049",
    "user_name": "總圖一樓服務台",
    "building": { "building_id": "BD014", "name": "總圖書館" }
  },
  "start_time": "2026-12-01T12:00:00+08:00",
  "end_time": "2026-12-01T18:00:00+08:00",
  "phase": "ongoing",
  "item_count": 1,
  "sold_count": 0,
  "items": [
    {
      "item_id": "ITEM1201291",
      "session_id": "SESSION49001",
      "selling_name": "黑色折疊傘",
      "photo_url": "https://pub-....r2.dev/SESSION49001/ITEM1201291.jpg",
      "price": 50,
      "type": { "type_id": "TYPE18", "name": "雨傘" },
      "description": "握把有貼紙",
      "availability": "available"
    }
  ]
}
```

```json
// POST /api/sessions/SESSION49001/items/ITEM1201291/reserve

// 201
{
  "sale_id": "SALE49002",
  "item_id": "ITEM1201291",
  "session": {
    "session_id": "SESSION49001",
    "start_time": "2026-12-01T12:00:00+08:00",
    "end_time": "2026-12-01T18:00:00+08:00"
  },
  "selling_name": "黑色折疊傘",
  "photo_url": "https://pub-....r2.dev/SESSION49001/ITEM1201291.jpg",
  "price": 50,
  "type": { "type_id": "TYPE18", "name": "雨傘" },
  "authority": {
    "user_id": "USER0049",
    "user_name": "總圖一樓服務台",
    "building": { "building_id": "BD014", "name": "總圖書館" }
  },
  "order_time": "2026-12-01T12:00:01+08:00",
  "payment_deadline": "2026-12-08T12:00:01+08:00",
  "pickup_time": null,
  "status": "pending_payment"
}

// 409
{ "success": false, "message": "此物品已被其他人預約", "code": "ITEM_ALREADY_RESERVED" }
```

其他錯誤碼：`SESSION_NOT_STARTED`、`SESSION_ENDED`（`422`）；場次不存在或物品沒有上架在此場次時回 `404 NOT_FOUND`。多人同時預約同一件物品時，只有一人成功，其餘收到 `409 ITEM_ALREADY_RESERVED`；同一件物品同時上架在多個場次時，不論從哪個場次預約，也只有一人成功。預約成功後物品的 `current_status` 為 `pending_payment`。

### 物品的販售狀態

同一件物品可以同時上架在多個場次。尚無有效交易（`pending_payment`、`completed`）時，物品的狀態由它的上架場次決定：

| 條件 | `current_status` |
| --- | --- |
| 有進行中的場次 | `selling` |
| 沒有進行中、但有尚未開始的場次 | `pending_sale` |
| 沒有未結束的場次，且未超過 `preserve_deadline` | `overdue_pending` |
| 沒有未結束的場次，且已超過 `preserve_deadline` | `waiting_disposal` |

上架、下架、刪除場次、場次開始與結束、交易取消與逾期後，後端都依此表重新判斷物品狀態；狀態有變時，在同一個 transaction 內 INSERT `ITEM_STATUS` 並 UPDATE `ITEM.current_status`。

### 交易結束與物品狀態

| 事件 | `sales.status` | 物品 `current_status` |
| --- | --- | --- |
| Authority 確認付款 | `pending_payment` → `completed` | `sold` |
| Member 取消預約（`POST /api/me/sales/{sale_id}/cancel`） | `pending_payment` → `cancelled` | 依「物品的販售狀態」重新判斷 |
| 超過 `payment_deadline` 未付款（排程 `expire_sales`） | `pending_payment` → `expired` | 依「物品的販售狀態」重新判斷 |

取消只限自己的 `pending_payment` 交易：交易不存在回 `404 NOT_FOUND`，不是自己的交易回 `403 FORBIDDEN`，其他狀態回 `409 INVALID_SALE_STATUS`。成功時回傳取消後的 `Sale`。

已超過 `payment_deadline` 的 `pending_payment` 交易不能再取消或確認付款，回 `409 PAYMENT_DEADLINE_PASSED`（「已超過付款期限」）；交易維持 `pending_payment`，由排程 `expire_sales` 轉為 `expired`。

例如交易取消時，若物品所在的場次仍在進行，物品回到 `selling` 並可再被預約；若所有場次都已結束，則依 `preserve_deadline` 轉為 `overdue_pending` 或 `waiting_disposal`。已有 `pending_payment` 交易的物品不受場次結束影響，交易依原 `payment_deadline` 繼續處理。

### concurrent control

預約在同一個 transaction 內進行：

1. `SELECT ... FROM item WHERE item_id = %s FOR UPDATE` 鎖住該物品，同一物品的其他預約在此等待。
2. 確認場次進行中、物品上架在此場次，再依「物品的販售狀態」重新判斷物品狀態，須為 `selling`；不符時回 `409 ITEM_ALREADY_RESERVED`（或場次未開始、已結束的 `422`）。先重新判斷是因為排程 `start_sessions` 每分鐘執行，場次剛開始時物品可能仍是 `pending_sale`。
3. INSERT `SALES`，物品轉為 `pending_payment`，commit 後釋放鎖。

後到的請求在步驟 1 等到鎖之後，會讀到已更新的 `pending_payment`，因此收到 `409`。`sales` 另建有 partial unique index `sales_one_active_per_item`（`item_id`，`status IN ('pending_payment', 'completed')`，`db/schema.sql`），作為 DB 層的最後防線：即使應用層漏掉 row lock，第二筆有效交易的 INSERT 也會被擋下，同樣回 `409 ITEM_ALREADY_RESERVED`。取消預約同樣先鎖住物品，再改交易狀態並重新判斷物品狀態。鎖定的單位是物品而非 `(item_id, session_id)`，所以物品同時上架在多個場次時一樣只有一人成功。`GET /api/sessions/{id}` 與商品詳情每次回傳當下的 `availability`；前端可在收到 `409` 後重新取得，或定時 polling 更新畫面。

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
| POST | `/api/authority/items/{item_id}/send-to-disposal` | 逾期待處理頁：決定不販售，`overdue_pending` → `waiting_disposal`（僅 `overdue_action = pending` 的類別） | — | `AuthorityItemDetail` |
| POST | `/api/authority/items/{item_id}/dispose` | 待處置清單：登記已完成處置，`waiting_disposal` → `disposed` | — | `AuthorityItemDetail` |

新登錄物品的 `current_status` 為 `claiming`，成功時回 `201`。`record_time` 為現在，`authority_id` 取自登入者，不由前端傳。`found_time` 不得晚於現在，否則回 `422 VALIDATION_FAILED`。

物品欄位：`name`（1～100 字）、`type_id`、`found_time`、`found_building_id` 必填；`colors` 預設為空陣列；`description`、`found_floor`（最多 20 字）、`location_description` 選填，空字串視為未填並回傳 `null`。`type_id`、`found_building_id` 或任一顏色名稱不存在時回 `422 VALIDATION_FAILED`，`errors` 列出所有有問題的欄位。

各操作允許的物品狀態，不符時回 `409 INVALID_ITEM_STATUS`：

| 操作 | 允許的 `current_status` |
| --- | --- |
| 修改物品資料（`PUT`） | `claiming` |
| 登記領回（`reclaim`） | `claiming` |
| 決定不販售（`send-to-disposal`） | `overdue_pending` |
| 登記處置（`dispose`） | `waiting_disposal` |

超過招領期限（`overdue_pending` 之後）即不可登記領回。每件物品最多一筆 `ITEM_RECLAIMED`。

`send-to-disposal` 只接受類別 `overdue_action = pending` 的物品，否則回 `422 ITEM_NOT_DISPOSABLE`；`sell` 類別的物品在保存期限到期時由排程 `overdue_items` 轉為 `waiting_disposal`。已上架（`pending_sale`、`selling`）或已有有效交易的物品不是 `overdue_pending`，須先下架才能選擇不販售。檢查順序為物品權限（`404`、`403`）、狀態（`409`）、類別（`422`）。

```json
// POST /api/authority/items
{
  "name": "黑色折疊傘",
  "type_id": "TYPE18",
  "colors": ["黑色"],
  "description": "握把有貼紙",
  "found_time": "2026-11-20T14:30:00+08:00",
  "found_building_id": "BD014",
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
  "reclaimed_time": "2026-11-24T15:00:00+08:00",
  "claimant_user_id": "USER1036",
  "claim_code": "482913"
}
```

- `claimant_name`（1～50 字）、`claimant_phone_number`、`reclaimed_time` 必填；`claimant_student_id`（最多 9 字）、`claimant_id_last4`（4 個英數字）選填，空字串視為未填。電話去除 `-` 與空白後須為純數字；`reclaimed_time` 不得晚於現在。
- `claimant_user_id` 與 `claim_code` 為選填，必須同時提供或同時省略（空字串視為省略），只提供其中一個時回 `422 VALIDATION_FAILED`，`errors` 列出缺少的欄位；認領碼的用途見第 5 節。
- 認領碼不符或已過期時回 `422 CLAIM_CODE_INVALID`，整筆領回不寫入；Authority 可請認領者重新產生，或省略這兩個欄位照常登記。`claimant_user_id` 不是使用中的 Member（例如取得認領碼後刪除帳號）時同樣回 `422 CLAIM_CODE_INVALID`。
- 檢查順序：先檢查欄位（含兩者須同時提供），再檢查物品權限與狀態（`404`、`403`、`409`），最後驗證認領碼。

### 7.2 逾期處理清單

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/authority/overdue` | 拍賣會頁：逾期物品（自己保管、狀態為 `overdue_pending`、`pending_sale`、`selling`） | `?list=sellable` | `OverdueItem[]`（分頁） |
| GET | `/api/authority/overdue` | 場次管理頁：可加入此場次的逾期物品 | `?list=sellable&session_id=` | `OverdueItem[]`（分頁） |
| GET | `/api/authority/overdue` | 逾期待處理頁：尚未安排販售、也未決定處置的物品（`overdue_pending`） | `?list=overdue_pending` | `OverdueItem[]`（分頁） |
| GET | `/api/authority/overdue` | 待處置頁：待處置的物品（`waiting_disposal`） | `?list=disposal` | `DisposalItem[]`（分頁） |

- `list` 必填，只接受 `sellable`、`overdue_pending`、`disposal`，否則回 `422 VALIDATION_FAILED`。
- `session_id` 只用於 `list=sellable`，其他清單忽略。值去除前後空白後為空字串時視為未指定；場次不存在回 `404 NOT_FOUND`，不是自己的場次回 `403 FORBIDDEN`。
- `?list=sellable` 包含類別不可販售的物品，前端以 `overdue_action` 判斷是否顯示「加入場次」；依 `preserve_deadline` 由近到遠排序，沒有 `preserve_deadline` 的排最後。
- 帶 `session_id` 時只列出可加入該場次的物品：類別 `overdue_action` 為 `sell` 或 `pending`、尚未上架在此場次，且 `preserve_deadline` 晚於該場次的 `start_time`。
- `?list=overdue_pending` 列出自己保管、狀態為 `overdue_pending` 的物品，排序同 `sellable`。前端依 `overdue_action` 提供操作：`sell` 可加入場次；`pending` 可加入場次，或以 `POST /api/authority/items/{item_id}/send-to-disposal` 決定不販售（7.1）。加入場次即依一般上架流程轉為 `pending_sale`（7.3）。
- `?list=disposal` 依 `waiting_since` 由早到晚排序。

### 7.3 販售場次與上架

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/authority/sessions` | 逾期拍賣管理頁：列出自己的場次 | `?phase=`（可多選） | `SessionSummary[]`（分頁） |
| POST | `/api/authority/sessions` | 逾期拍賣管理頁：建立場次 | `start_time`、`end_time` | `SessionDetail` |
| GET | `/api/authority/sessions/{session_id}` | 場次管理頁：場次資訊與已上架商品 | — | `SessionDetail` |
| PUT | `/api/authority/sessions/{session_id}` | 場次管理頁：修改場次時間 | `start_time`、`end_time`（僅開始前） | `SessionDetail` |
| DELETE | `/api/authority/sessions/{session_id}` | 場次管理頁：刪除場次 | —（僅開始前） | `null` |
| POST | `/api/authority/sessions/{session_id}/items` | 場次管理頁：上架物品 | `item_id`、`selling_name`、`price` | `SellingItemSummary` |
| PUT | `/api/authority/sessions/{session_id}/items/{item_id}` | 場次管理頁：修改刊登名稱與價格 | `selling_name`、`price`（僅開始前） | `SellingItemSummary` |
| PUT | `/api/authority/sessions/{session_id}/items/{item_id}/photo` | 場次管理頁：上傳或替換商品照片 | multipart，欄位 `photo`（僅開始前） | `SellingItemSummary` |
| DELETE | `/api/authority/sessions/{session_id}/items/{item_id}` | 場次管理頁：下架物品 | —（僅開始前） | `null` |

- 場次開始後的修改一律回 `409 SESSION_LOCKED`。
- 建立或修改場次時，`start_time` 須晚於現在、`end_time` 須晚於 `start_time`，否則回 `422 VALIDATION_FAILED`。
- `selling_name` 去除前後空白後為 1～100 字。`price` 須為 0～2147483647 的 JSON 整數；字串（`"50"`）或小數（`50.0`）回 `422 VALIDATION_FAILED`。
- 上架時 `photo_url` 為 `null`，照片以 `photo` endpoint 另外上傳。前端規定照片必傳，上架後接著上傳照片；後端不強制。
- 場次管理頁的 `SessionDetail.items` 列出此場次所有上架的物品，包含在其他場次已被預約者；物品狀態以 `GET /api/authority/items/{item_id}` 查詢。
- 修改場次時間時，此場次已上架物品的 `preserve_deadline` 都須晚於新的 `start_time`，否則回 `422 PRESERVE_DEADLINE_PASSED`。

上架物品的條件：

- 物品由目前登入的 Authority 保管，否則回 `403`。
- 物品的 `current_status` 為 `overdue_pending`、`pending_sale` 或 `selling`，否則回 `409 INVALID_ITEM_STATUS`。
- 物品類別的 `overdue_action` 為 `sell` 或 `pending`，否則回 `422 ITEM_NOT_SELLABLE`。
- 場次尚未開始，否則回 `409 SESSION_LOCKED`。
- 物品尚未上架在此場次，否則回 `409 ALREADY_LISTED`。
- 場次的 `start_time` 早於物品的 `preserve_deadline`，否則回 `422 PRESERVE_DEADLINE_PASSED`。

同一件物品可以同時上架在多個場次，各場次的刊登名稱、價格、照片各自獨立。上架、下架與刪除場次後，物品狀態依第 6 節「物品的販售狀態」重新判斷；任一場次成立預約後，其他場次不再顯示此物品（第 1 節）。`listings` 會列出每一次上架。

### 圖片上傳

照片由後端代傳。前端以 multipart 把檔案送到上面的 `photo` endpoint，後端依路徑規則 `<session_id>/<item_id>.<副檔名>` 上傳到 Cloudflare R2，並寫入 `SELLING_ITEM.photo_url`。R2 金鑰只存在後端。檔案類型限 jpg、png、webp，大小上限 5 MB。

- 檔案類型依檔案內容判斷，不依檔名或 `Content-Type`；副檔名由類型決定（`jpg`、`png`、`webp`）。類型不符或超過 5 MB 時回 `422 VALIDATION_FAILED`，`errors.photo` 說明原因。
- 替換照片時，新照片副檔名不同則刪除舊物件；副檔名相同則覆寫同一物件，`photo_url` 不變。前端顯示替換後的照片時，可在網址後加上查詢參數避免瀏覽器快取。
- 權限與場次限制同其他上架商品操作：非自己的場次回 `403`，場次開始後回 `409 SESSION_LOCKED`，此場次沒有該商品回 `404`。

| HTTP status | `code` | 發生情境 |
| --- | --- | --- |
| `502` | `PHOTO_UPLOAD_FAILED` | 上傳到 R2 失敗；`photo_url` 維持原值，可重新上傳 |
| `503` | `PHOTO_STORAGE_UNAVAILABLE` | 後端未設定 R2 |

### 7.4 交易

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/authority/sales` | 交易管理頁：查詢自己場次的預約與交易 | `?session_id=`、`?status=` 可篩 | `AuthoritySale[]`（分頁，`meta.status_counts`） |
| POST | `/api/authority/sales/{sale_id}/confirm-payment` | 交易管理頁：確認付款，交易轉為 `completed`、物品轉為 `sold` | — | `AuthoritySale` |
| POST | `/api/authority/sales/{sale_id}/pickup` | 交易管理頁：登記取貨時間 | — | `AuthoritySale` |

- `GET /api/authority/sales` 依 `order_time` 新到舊排列；`status` 的用法同 `GET /api/me/sales`（可多選，`all` 視為不篩選）。`session_id` 去除前後空白後為空字串時視為未指定；場次不存在時回 `404 NOT_FOUND`，不是自己的場次時回 `403 FORBIDDEN`。
- `meta.status_counts` 的格式同 `GET /api/me/sales`，受 `session_id` 篩選影響、不受 `status` 篩選影響。
- 確認付款只限 `pending_payment` 且未超過 `payment_deadline` 的交易，超過時回 `409 PAYMENT_DEADLINE_PASSED`（第 6 節「交易結束與物品狀態」）；登記取貨只限 `completed` 且尚未登記取貨（`pickup_time` 為 `null`）的交易，否則回 `409 INVALID_SALE_STATUS`。交易不存在回 `404 NOT_FOUND`，不是自己場次的交易回 `403 FORBIDDEN`。
- 確認付款時交易轉為 `completed`、物品轉為 `sold`，兩者在同一個 transaction 內變更。登記取貨的時間為請求當下，物品狀態不變。
- 確認付款與取消預約都先鎖住物品（第 6 節 concurrent control），再以 `SELECT ... FROM sales WHERE sale_id = %s FOR UPDATE` 鎖住交易列並確認狀態：兩者同時發生時只有先取得鎖的一方生效，另一方回 `409 INVALID_SALE_STATUS`。

## 8. Admin 管理

所有 `/api/admin/*` 只接受 `role = admin` 的使用者，否則回 `403`。Admin 以一般的 `POST /api/auth/login` 登入。

### 8.1 帳號

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/admin/users` | 帳號管理頁：列出所有帳號 | `?role=`、`?status=`、`?q=`（比對 `user_name`、`email`、`phone_number`） | `AdminUser[]`（分頁） |
| GET | `/api/admin/users/{user_id}` | 帳號詳情 | — | `AdminUser` |
| POST | `/api/admin/authorities` | 建立 Authority 帳號 | `user_name`、`email`、`phone_number`、`passwd`、`building_id` | `AdminUser` |
| PUT | `/api/admin/authorities/{user_id}` | 修改 Authority 基本資料與所屬建築物 | `user_name`、`email`、`phone_number`、`building_id`（全部都要送） | `AdminUser` |
| PUT | `/api/admin/users/{user_id}/status` | 停用或恢復帳號 | `{ "status": "deleted" }` 或 `"active"` | `AdminUser` |
| PUT | `/api/admin/users/{user_id}/password` | 重設密碼 | `new_passwd` | `null` |

- `GET /api/admin/users` 依 `user_id` 排序；`role`（`member`、`authority`、`admin`）與 `status`（`active`、`deleted`）各為單一值，不是允許的值時回 `422 VALIDATION_FAILED`。`q` 以部分比對搜尋，不區分大小寫，`%`、`_` 以字面比對；比對 `phone_number` 時先移除 `q` 中的 `-` 與空白。
- 建立 Authority 時，在同一個 transaction 內 INSERT `users`（`role = authority`）與 `authorities`。
- Authority 的 `user_name` 為處室名稱，不可與其他 Authority（含已停用者）重複，否則回 `422 VALIDATION_FAILED`；與 Member 同名不受限制。
- `building_id` 不存在時回 `422 VALIDATION_FAILED`。欄位格式都正確時，`user_name`、`email`、`phone_number` 重複與 `building_id` 不存在的錯誤在同一個回應的 `errors` 一次列出。
- `PUT /api/admin/authorities/{user_id}` 的 `user_id` 不存在或不是 Authority 時回 `404`。
- 不提供修改 `role` 的 API；Member 要成為 Authority 時另建帳號。
- Admin 不能停用自己或其他 Admin 帳號，回 `403`。
- 停用 Member 的效果與 Member 自行刪除帳號相同。停用 Authority 後該帳號無法登入，其保管的物品與場次維持原狀。
- `email`、`phone_number`、密碼的驗證規則與第 2 節相同。

### 8.2 建築物與類別

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| POST | `/api/admin/buildings` | 新增建築物 | `building_id`、`name`、`department` | `Building` |
| PUT | `/api/admin/buildings/{building_id}` | 修改建築物 | `name`、`department` | `Building` |
| POST | `/api/admin/types` | 新增物品類別與處理規則 | `name`、`max_claim_days`、`overdue_action`、`max_preserve_days` | `Type` |
| PUT | `/api/admin/types/{type_id}` | 修改物品類別與處理規則 | 同 `POST` | `Type` |

- 列表沿用公開的 `GET /api/buildings`、`GET /api/types`。
- `building_id` 由 Admin 指定（`BD` 加 3 位數字，或 `BDA`、`BDB` 加 2 位數字），重複時回 `422 VALIDATION_FAILED`。`type_id` 由後端依流水號產生。
- 不提供刪除：`item`、`authorities` 對 `building` 與 `type` 的 FK 為 RESTRICT，且歷史物品必須保留類別與拾獲地點。
- `max_preserve_days` 為 `null` 時刪除該類別的 `SELL_RULE` 紀錄，有值時新增或更新。`overdue_action` 為 `sell` 或 `pending` 時 `max_preserve_days` 必填，否則回 `422 VALIDATION_FAILED`。兩個欄位分屬 `type` 與 `sell_rule`，無法以 CHECK 表達，由後端在同一個 transaction 內驗證。
- `max_preserve_days` 是招領期限結束後還可保留、安排販售的天數（`preserve_deadline = claim_deadline + max_preserve_days`），不需大於或等於 `max_claim_days`。
- `type.name` 重複時回 `422 VALIDATION_FAILED`。名稱重複與缺少 `max_preserve_days` 同時發生時，`errors` 一次列出。
- `max_claim_days`、`max_preserve_days` 為 1～3650 的整數；`overdue_action` 為 `discard`、`sell`、`pending`、`donate`、`return_to_bank`、`send_to_police` 之一。`name`、`department` 去除前後空白後不可為空；建築物 `name` 最多 100 字、`department` 最多 20 字，類別 `name` 最多 50 字。
- `POST` 成功回 `201`；`PUT` 的 `building_id`、`type_id` 不存在時回 `404 NOT_FOUND`。
- 規則修改後，`claim_deadline`、`preserve_deadline` 依新規則計算，之後的排程依新規則處理尚未完成的物品；已是 `reclaimed`、`sold`、`disposed` 的物品不受影響，已轉出 `claiming` 的物品不會因期限延長而回到 `claiming`。
- 修改規則時不檢查該類別已在逾期流程中的物品，修改一律生效，影響如下：
  - `max_preserve_days` 改為 `null`：該類別的物品沒有 `preserve_deadline`，`overdue_pending` 的物品不再自動轉為 `waiting_disposal`。
  - `max_preserve_days` 縮短：已上架的物品留在原場次，即使場次的 `start_time` 晚於新的 `preserve_deadline`；新上架與修改場次時間仍依新期限檢查（7.2）。
  - `overdue_action` 由 `sell` 或 `pending` 改為其他值：已上架的物品留在場次中，仍可預約與購買；之後不能再上架此類別的物品。

### 8.3 跨單位查詢

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/admin/items` | 異常處理頁：查詢所有單位的物品 | 篩選參數同 `GET /api/items`，另加 `authority_id`（可多選） | `ItemSummary[]`（分頁） |
| GET | `/api/admin/items/{item_id}` | 物品詳情：含狀態歷程、領回紀錄、上架紀錄 | — | `AuthorityItemDetail` |
| GET | `/api/admin/sales` | 查詢所有單位的交易 | `?session_id=`、`?status=`、`?authority_id=`、`?buyer_user_id=` 可篩 | `AuthoritySale[]`（分頁，`meta.status_counts`） |

8.3 只提供查詢；物品與交易的狀態變更仍由負責的 Authority 操作。

- `GET /api/admin/items` 不帶 `authority_id` 時含所有單位。`authority_id` 重複出現時符合任一單位即可，例如 `?authority_id=USER0001&authority_id=USER0049`；值去除前後空白後為空字串時視為未指定。
- `GET /api/admin/items/{item_id}` 不限保管單位，物品不存在時回 `404 NOT_FOUND`。
- `GET /api/admin/sales` 依 `order_time` 新到舊排列。交易所屬的單位為場次的 `authority_id`（同 7.4）；`authority_id` 與 `status` 可多選，各條件之間為 AND；`session_id`、`authority_id`、`buyer_user_id` 的值為空字串時視為未指定，`status` 的規則同 7.4。指定的場次或使用者不存在時回空列表，不回 404。
- `meta.status_counts` 的格式同 `GET /api/me/sales`，受 `session_id`、`authority_id`、`buyer_user_id` 篩選影響、不受 `status` 篩選影響。

### 8.4 排程手動觸發

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| POST | `/api/admin/jobs/{job_name}/run` | 系統維護頁：立即執行一次排程 | `{ "now": "2026-12-09T00:00:00+08:00" }`（選填） | `{ "job_name": "expire_sales", "affected": 12 }` |

- `job_name` 為 `notify_tracks`、`expire_tracks`、`overdue_items`、`start_sessions`、`end_sessions`、`expire_sales`，各 job 的內容見第 9 節。
- `now` 用來假設目前時間，例如 demo「7 天未付款自動取消」而不必真的等 7 天。只在 `APP_ENV=local` 時接受，其他環境帶 `now` 回 `422 VALIDATION_FAILED`。
- 帶 `now` 時，排程寫入的物品狀態歷程（`item_status.last_update_time`）也記為 `now`；`now` 早於該物品最後一筆歷程時，改記在最後一筆之後，歷程的最後一筆一定是 `current_status`。
- `affected`：`notify_tracks` 為寫入的通知筆數，`expire_tracks` 為轉為 `expired` 的追蹤筆數，`expire_sales` 為轉為 `expired` 的交易筆數，`overdue_items`、`start_sessions`、`end_sessions` 為狀態有變的物品件數。
- 同一 job 不會同時執行：排程或另一個手動觸發正在執行同一 job 時，等它結束後再執行。
- `job_name` 不存在回 `404 NOT_FOUND`。

### 8.5 系統紀錄

| Method | Path | 用途 | Request | 回傳 `data` |
| --- | --- | --- | --- | --- |
| GET | `/api/admin/logs` | 管理總覽頁：物品狀態變更、交易、領回、追蹤與通知的紀錄 | `?type=item\|sale\|reclaim\|track`（不帶為全部） | `LogEntry[]`（分頁，`meta.type_counts`） |

- `type` 為單一值，不是允許的值時回 `422 VALIDATION_FAILED`。
- 各來源以 `UNION ALL` 合併，依 `time` 新到舊排序；分頁規則同第 0 節，最多前 1000 筆。
- `meta.type_counts` 為各 `type` 的筆數，例如 `{ "item": 1000, "sale": 12, "reclaim": 1000, "track": 1000 }`，不受 `type` 篩選影響，各項上限 1000。
- `LogEntry` 的欄位與各事件的來源見第 1 節「系統紀錄」。

## 9. 後端備註

- 排程（後端負責）：

  | `job_name` | 執行時間 | 內容 |
  | --- | --- | --- |
  | `notify_tracks` | 每日 18:00 | 比對 `active` 追蹤與新登記物品，寫入 `NOTIFICATION` 並寄信 |
  | `expire_tracks` | 每日 00:00 | 超過 `expires_at` 的 `active`、`paused` 追蹤轉 `expired` |
  | `overdue_items` | 每日 00:00 | 超過 `claim_deadline` 的 `claiming` 物品依類別轉 `overdue_pending` 或 `waiting_disposal`（見下方）；超過 `preserve_deadline` 的 `overdue_pending` 物品轉 `waiting_disposal` |
  | `start_sessions` | 每分鐘 | 到達 `start_time` 的場次內的物品，依第 6 節「物品的販售狀態」重新判斷（`pending_sale` → `selling`） |
  | `end_sessions` | 每分鐘 | 到達 `end_time` 的場次內尚無有效交易的物品，依第 6 節「物品的販售狀態」重新判斷：仍有其他未結束場次者維持 `selling` 或 `pending_sale`，否則轉 `overdue_pending` 或 `waiting_disposal` |
  | `expire_sales` | 每分鐘 | 超過 `payment_deadline` 的 `pending_payment` 交易轉 `expired`，物品依第 6 節規則處理 |

- `start_sessions`、`end_sessions`、`expire_sales` 先查出候選物品或交易，再逐件在各自的 transaction 內鎖住物品（`SELECT ... FROM item WHERE item_id = %s FOR UPDATE`）、重新確認條件後更新；狀態沒有變化時不寫入 `item_status`，重複執行不產生多餘的歷程。`expire_sales` 依「物品 → 交易」的順序取得鎖，與預約、取消、確認付款相同（第 6 節 concurrent control）；若先整批 `UPDATE sales` 再處理物品，會與確認付款或取消互相 deadlock。
- 上架時已要求場次在 `preserve_deadline` 之前開始（7.3），因此 `overdue_items` 不處理 `pending_sale`、`selling` 的物品，由 `end_sessions` 在最後一個場次結束時判斷。
- `overdue_items` 處理超過 `claim_deadline` 的 `claiming` 物品時，依類別的 `overdue_action`：

  | `overdue_action` | 轉為 |
  | --- | --- |
  | `sell`、`pending` | `overdue_pending` |
  | `discard`、`donate`、`return_to_bank`、`send_to_police` | `waiting_disposal` |

  `sell`、`pending` 的物品一律先轉 `overdue_pending`，由 Authority 在逾期待處理頁安排販售或決定不販售（7.2）。`preserve_deadline` 晚於 `claim_deadline`，正常情況下物品轉為 `overdue_pending` 時尚未超過保存期限；排程停止多日後補執行時，已超過 `preserve_deadline` 的物品在同一次執行內再轉為 `waiting_disposal`，狀態歷程依序新增兩筆。類別沒有 `SELL_RULE` 時視為沒有保存期限。`overdue_items` 與販售排程相同，逐件鎖住物品、重新確認後才更新。
- `expire_tracks` 的 `expires_at`、`overdue_items` 的 `claim_deadline` 與 `preserve_deadline`，與目前時間相同即算超過。`notify_tracks` 的比對條件見第 5 節「追蹤條件的比對」。
- 寄信：設定 `SMTP_HOST` 等環境變數時寄出，未設定時只把信件內容寫入後端 log。
- 5 個分析 SQL：資料分析師不需登入，不提供 API，於報告與 demo 中直接執行。
