---
title: DB 與 API 文件對不上的地方

---

2026-12-05 更新：對照 `api.md`、後端程式與目前的 schema／資料。

## 還沒解決的

| # | 問題 | 說明 |
|---|---|---|
| 14 | **保存期限的算法** | 已決定改成「認領期限 + `max_preserve_days`」（`DECISION.md`）。DB 端的 `Schema.md`、報告、seed 資料已改；後端 `PRESERVE_DEADLINE`、逾期排程、`pending` 上架與 `api.md` 待後端依 `DECISION.md` 實作 |
| 15 | **認領期限的算法** | `api.md`、後端是 `record_time + max_claim_days`；`Schema.md` 2.2、報告、資料是「登記日隔天起算，期滿隔日 00:00」，seed 資料兩者差 1 天。待統一（`DECISION.md`「需要後端決定或處理」第 1 點） |
| 16 | **`sales_one_active_per_item`** | 加進 schema 會擋下併行預約展示的對照組，待後端決定（`DECISION.md` 第 3 點） |
| 17 | **整合測試寫死 seed 資料** | 2026-12-05 資料更新後 7 個測試的預期值要改（`DECISION.md` 第 2 點） |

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
| 9 | 顏色清單 | ✅ DB 新增 `color` 表，後端 `GET /api/colors` 由此取得清單 |
| 10 | NoSQL 篩選欄位名稱 | ✅ 後端 `events.py` 寫入時已轉成 `payload.filters` 的欄位名稱（對照表見下方） |
| 11 | 追蹤的種類可複選 | ✅ DB 新增 `track_item_types`；API 改成 `Track.types`（`TypeRef[]`），request 送 `type_ids` |
| 12 | 哪些狀態可以登記領回 | ✅ 後端只允許 `claiming`，與 DB 的設定一致 |
| 13 | 領回紀錄與會員帳號 | ✅ 後端已改用認領碼，登記領回寫入 `claimant_user_id` |

## 狀態轉換與其他規則

之前列的問題，API 文件都已經寫清楚：

- 取消／逾期未付款：`sales.status` 分成 `cancelled`、`expired`；場次未結束回 `selling`，已結束依 `preserve_deadline` 回 `overdue_pending` 或轉 `waiting_disposal`（API 7.3「交易結束與物品狀態」）。
- 場次結束未售出：同上規則，由排程 `end_sessions` 處理。
- 上架條件：自己保管、`overdue_pending`、類別 `sell`（依 `DECISION.md`，`pending` 也可以由管理員選擇上架）、場次未開始、保存期限晚於場次開始。
- 刪除帳號：只有 Member 能自行刪除（soft delete）；Authority 由 Admin 停用，保管的物品與場次維持原狀。
- `PUT /api/me` 撞到 UNIQUE 回 `422 VALIDATION_FAILED`。
- 地圖對照由前端 JSON 維護；`AuthorityItemDetail` 一起回傳 `status_history`、`listings`；`MyReclaimed` 回 `ItemSummary`。

逾期與保存期限的規則改依 `DECISION.md`（上方第 14、15 點）。

## NoSQL 欄位對照

| API query | `payload.filters` |
| --- | --- |
| `type_id`（可多選） | `type_ids`（陣列） |
| `building_id`（可多選） | `building_ids` |
| `color`（可多選） | `colors` |
| `found_from`、`found_to` | `found_date_from`、`found_date_to` |
| `status` | 沒有（待 `team_discussion.md` 第 6 點） |
| `session_id`（路徑） | `sell_session_id` |
