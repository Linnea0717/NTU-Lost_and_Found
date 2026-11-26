---
title: DB 與 API 文件對不上的地方

---

2026-11-26 更新：對照 `api.md`（36b2152）與目前的 schema／資料。

## 還沒解決的

| # | 問題 | API 文件 | schema／資料 |
|---|---|---|---|
| 12 | **哪些狀態可以登記領回** | 7.1：`reclaim` 允許 `claiming`、`overdue_pending` | 我們的設定是逾期後就不能領回：資料裡 `overdue_pending` 之後只會轉 `pending_sale` 或 `waiting_disposal`，沒有任何一筆是從 `overdue_pending` 轉 `reclaimed`。要嘛 API 改成只允許 `claiming`，要嘛 DB 這邊改生命週期規則（報告、Schema.md 第 4 節、資料都要跟著改） |
| 13 | **領回紀錄與會員帳號（team_discussion 第 2 點採作法 B）** | `GET /api/me/reclaimed` 與登記領回自動設 `found` 都以電話比對 | ✅ DB 已改：`item_reclaimed` 新增 `claimant_user_id`（FK `users`，可 null，ON DELETE SET NULL），既有 35 筆會員領回已補上。API 要改成以 `claimant_user_id` 查詢找回紀錄、登記領回時驗證認領碼後寫入 `claimant_user_id`，並新增產生認領碼的 API；不要再以電話比對 |
| 9 | **顏色清單** | 「後端驗證顏色必須在清單內」 | 待 `team_discussion.md` 第 1 點決定 |
| 10 | **NoSQL 篩選欄位名稱** | query 用 `type_id`、`building_id`、`color`、`found_from/to`、`status` | `payload.filters` 是 `type_ids`、`building_ids`、`colors`、`found_date_from/to`；`view_listing` 用 `sell_session_id`。後端寫入 MongoDB 時要轉換欄位名稱（對照表見下方）。`status` 是否記錄待 `team_discussion.md` 第 6 點決定 |

## 已解決的

| # | 問題 | 結果 |
|---|---|---|
| 1 | 物品狀態名稱 | ✅ API 已改成 `waiting_disposal`、`disposed` |
| 2 | `Building` 欄位 | ✅ API 已改成 `department` |
| 3 | 追蹤「已找回」的狀態 | ✅ API 已採用 schema 的 `found` |
| 4 | `max_preserve_days` 什麼時候是 null | ✅ API 已改成「沒有 `SELL_RULE` 紀錄時為 null」 |
| 5 | ID 範例格式 | ✅ API 範例已改成實際格式（`BD014`、`TYPE18`、`USER0049`、`TRACK0263`、`SESSION48812`、`SALE49002`） |
| 6 | CHAR(n) 會補空白 | ✅ DB：固定長度代碼用剛好長度的 CHAR，流水號 ID 用 VARCHAR |
| 7 | 電話格式 | ✅ DB 有 CHECK 只能是數字；API 寫明後端先移除 `-`、空白 |
| 8 | 追蹤到期時間 | ✅ 兩邊一致：建立日隔天起算，到期在 00:00 |
| 11 | 追蹤的種類可複選 | ✅ DB 新增 `track_item_types`；API 改成 `Track.types`（`TypeRef[]`），request 送 `type_ids` |

## 狀態轉換與其他規則

之前列的問題，API 文件都已經寫清楚：

- 取消／逾期未付款：`sales.status` 分成 `cancelled`、`expired`；場次未結束回 `selling`，已結束依 `preserve_deadline` 回 `overdue_pending` 或轉 `waiting_disposal`（API 7.3「交易結束與物品狀態」）。
- 場次結束未售出：同上規則，由排程 `end_sessions` 處理。
- 上架條件：自己保管、`overdue_pending`、類別 `sell`、場次未開始；上架後轉 `pending_sale`，所以同一件物品同時只會在一個場次。
- 刪除帳號：只有 Member 能自行刪除（soft delete）；Authority 由 Admin 停用，保管的物品與場次維持原狀。
- `PUT /api/me` 撞到 UNIQUE 回 `422 VALIDATION_FAILED`。
- 地圖對照由前端 JSON 維護；`AuthorityItemDetail` 一起回傳 `status_history`、`listings`；`MyReclaimed` 回 `ItemSummary`。

還沒定案的：

- 會員改電話後找回紀錄與自動結束追蹤的漏洞 → `team_discussion.md` 第 2 點。
- 登記領回允許的狀態 → 上方第 12 點。

## NoSQL 欄位對照

| API query | `payload.filters` |
| --- | --- |
| `type_id`（可多選） | `type_ids`（陣列） |
| `building_id`（可多選） | `building_ids` |
| `color`（可多選） | `colors` |
| `found_from`、`found_to` | `found_date_from`、`found_date_to` |
| `status` | 沒有（待 `team_discussion.md` 第 6 點） |
| `session_id`（路徑） | `sell_session_id` |
