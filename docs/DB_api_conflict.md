---
title: DB 與 API 文件對不上的地方

---

## 跟 schema／資料對不上的地方

| # | 問題 | API 文件 | schema／資料 |
|---|---|---|---|
| 1 | **物品狀態名稱不一致** | `waiting_discard`、`discarded`（7.1、7.2） | `waiting_disposal`、`disposed`|
| 2 | **`Building` 欄位不存在** | `building_id`、`name`、`address` | 沒有 `address`，只有 `department` |
| 3 | **追蹤狀態** | 第 9 節說沒有「已找回」的狀態 | schema 有 `found`，資料裡有 35 筆 |
| 4 | **`max_preserve_days` 什麼時候是 null** | 寫「`overdue_action = discard` 時為 null」 | `overdue_action` 有 6 種（還有 donate、return_to_bank、send_to_police、pending），`sell_rule` 只有 sell 類別有資料，應改成「≠ sell 時為 null」 |
| 5 | **ID 範例格式跟資料不同** | `B001`、`K000000088`、`D000000301`、`USER1036` | `BD001`、`TYPE18`、`USER1036`、`ITEM1201291`、`TRACK0001`、`SESSION49001`、`SALE49001`、`NOTI000001` |
| 6 | **CHAR(n) 會補空白** | — | ✅ 已改：長度固定的代碼用剛好長度的 CHAR（`building_id` CHAR(5)、`type_id` CHAR(6)、學號 CHAR(9)、身分證末四碼 CHAR(4)），會持續增加的流水號 ID（`user_id`、`item_id`、`track_id`…）用 VARCHAR，讀出來不會有空白 |
| 7 | **電話格式** | 範例寫 `0912345678` | ✅ 已改：資料一律存純數字（`0942828614`、`0233667777`），schema 有 CHECK 只能是數字。後端寫入前要先去掉 `-`、空白 |
| 8 | **追蹤到期時間怎麼算** | `expires_at` = 建立日隔天 00:00 起算 | ✅ 已改：追蹤與認領期限都從隔天起算，到期在 00:00（例如 11/24 建立、30 天 → 12/25 00:00） |
| 9 | **顏色清單** | 「後端驗證顏色必須在清單內」 | 現有資料很雜：`黑色`／`黑`、`粉紅色`／`粉色`／`粉紅`、`黑紅色`／`紅黑色`…要先決定清單，再決定舊資料要不要清洗 |
| 10 | **NoSQL 篩選欄位名稱** | query 用 `type_id`（可多選）、`building_id`、`found_from/to`、`color`、`status` | `user_event.payload.filters` 的種類已改成陣列 `type_ids`；其餘名稱是 `building_ids`、`colors`、`found_date_from/to`，沒有 `status`；`view_listing` 用的是 `sell_session_id`。後端寫入時要轉換欄位名稱 |
| 11 | **追蹤的種類可複選** | `Track.type` 是單一 `TypeRef` 或 `null`；`POST /api/me/tracks` 送 `"type_id": null` | ✅ DB 已改：`member_track` 拿掉 `type_id`，新增 `track_item_types(track_id, type_id)`，跟建築、關鍵字、顏色一樣，沒勾就是沒有列。API 要改成 `Track.types`（`TypeRef[]`），request 送 `"type_ids": []` |

1~4 是我們在弄資料的時候覺得怪怪的就改掉了，有改到 report
6~8 我去改 database 感覺比較合理 <- 這我改了，現在 supabase 是新的了
10、11 依討論改成種類可複選，supabase 跟 MongoDB 都已更新；API 文件（5、10、11）還要改

## 要確認清楚的狀態轉換
- **取消／逾期未付款之後**：場次還在進行就回 `selling`？已經結束就回 `overdue_pending` ？然後 `sales.status` 有 `cancelled` 和 `expired` 兩種：會員主動取消是 `cancelled`，7 天沒付是 `expired`。
- **場次結束還沒賣掉的物品**：回 `overdue_pending`，超過 `preserve_deadline` 就轉 `waiting_disposal`？
- **哪些狀態可以登記認領**：應該只有 `claiming`
- **上架的前置條件**：要 `overdue_pending`、類別是 sell、是自己保管的、場次還沒開始；同一件物品應該可以同時掛在兩個場次？
- **刪除帳號時**：還在進行的追蹤、`pending_payment` 的預約怎麼處理？
- **`DELETE /api/me` 只限 Member**，那 Authority 帳號能不能刪？
- `PUT /api/me` 改 email 或電話時，撞到 UNIQUE 要回 `422`；改了電話以後，舊的找回紀錄就比對不到了。

## 未定案

- 地圖：前端放一張臺大校園地圖，點擊建築物後以 `building_id` 呼叫 `GET /api/items?building_id=`。建築物與地圖圖形的對應關係由前端 / 後端維護？
    - 前端維護吧？地圖區塊對應到 building_id 的表放在前端 JSON
- Authority 物品詳情：`AuthorityItemDetail` 目前一併回傳 `status_history` 與 `listings`，前提是兩者顯示在同一頁。如果前端放在不同頁面或分開載入，可以改成兩支 API。
    - `status_history`, `listings` 是不是都不會太多筆？
- 找回紀錄：`MyReclaimed` 目前回 `ItemRef`（只有 `item_id`、`name`），點開單筆前端再以 `GET /api/items/{item_id}` 取得詳情。如果找回紀錄列表需要直接顯示類別、拾獲建築物、保管單位等資訊，可以改為 `ItemSummary`。
    - 每個人的找回紀錄應該很少，這樣直接 `ItemSummary` 比較單純？
- 追蹤自動停止後的狀態：登記領回時，系統以領回者電話比對帳號，並自動停止該帳號中符合此物品特徵的追蹤。`MEMBER_TRACK.status` 目前只有 `active`、`paused`、`expired`，沒有對應「已找回而結束」的值。可能需要新增狀態（例如 `fulfilled`）。
    - 有 `found`
- nosql
[API 文件](https://github.com/Linnea0717/NTU-Lost_and_Found/blob/main/docs/api.md) 的搜尋參數和 `filters` 欄位名稱不同，後端寫入時要轉換，或兩邊統一：

| API query | `payload.filters` |
| --- | --- |
| `type_id`（可多選） | `type_ids`（陣列） |
| `building_id`（可多選） | `building_ids` |
| `color`（可多選） | `colors` |
| `found_from`、`found_to` | `found_date_from`、`found_date_to` |
| `status` | 沒有 |
| `session_id`（路徑） | `sell_session_id` |
