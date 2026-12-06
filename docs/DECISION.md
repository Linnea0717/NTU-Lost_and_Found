# 逾期待處理物品流程決策

> 狀態：已實作（2026-12-05）  
> 本文件記錄逾期物品處理流程及保存期限的確定修正，供後端、前端與文件同步更新。

## 背景

目前 `overdue_items` 排程在認領期限結束時，會依 `overdue_action` 及保存期限判斷狀態：

- `sell`、`pending` 且尚未超過保存期限：轉為 `overdue_pending`。
- 其他處理方式，或已超過保存期限：直接轉為 `waiting_disposal`。
- `pending` 在保存期限尚未到時會進入 `overdue_pending`，但目前上架 API 只接受 `overdue_action = sell`，Authority 無法逐件決定販售或處置。

因此目前流程無法完整實現 `pending`「由管理人員逐件決定販售或處分」的規則。

## 確定的目標流程

### 認領期限結束

- `overdue_action = sell` 或 `pending`：一律由 `claiming` 轉為 `overdue_pending`。
- 其他 `overdue_action`（`discard`、`donate`、`return_to_bank`、`send_to_police`）：轉為 `waiting_disposal`。

### 保存期限

`max_preserve_days` 定義為認領期限結束後，物品可繼續保留以安排販售的天數：

```text
CLAIM_DEADLINE = record_time + max_claim_days 天
PRESERVE_DEADLINE = CLAIM_DEADLINE + max_preserve_days 天
```

目前程式錯誤地以 `record_time + max_preserve_days` 計算 `PRESERVE_DEADLINE`，必須改為上述公式。保存期限到期時，未完成販售且沒有有效交易的物品轉為 `waiting_disposal`；既有有效交易及販售場次依販售流程處理。

### Authority 處理 `overdue_pending`

新增「逾期待處理物品」頁面及相應 API，列出目前由該 Authority 保管、狀態為 `overdue_pending` 的物品：

- `overdue_action = sell`：Authority 可將物品加入符合條件的販售場次。加入尚未開始的場次後轉為 `pending_sale`；場次開始後轉為 `selling`。
- `overdue_action = pending`：Authority 逐件選擇：
  - **安排販售**：選擇或建立販售場次，並依一般上架流程轉為 `pending_sale`。
  - **不販售、交由處置**：轉為 `waiting_disposal`。實際完成處置後再由 Authority 登記為 `disposed`。

Authority 只能處理自己保管的物品。選擇販售及選擇處置都必須檢查物品目前狀態，並透過狀態變更流程寫入 `item_status`。

## 必須同步修改的實作

1. **狀態轉換**
   - `sell`、`pending` 的 `claiming` 物品只要認領期限到期，就轉為 `overdue_pending`；這一步不得因保存期限已到而直接跳到 `waiting_disposal`。
   - 其他處理方式在認領期限到期時轉為 `waiting_disposal`。
   - 保存期限到期時，對未完成販售且沒有有效交易的物品進行處置判斷；有效交易或販售場次依既有販售流程處理。
2. **期限計算與驗證**
   - `PRESERVE_DEADLINE` 改為 `CLAIM_DEADLINE + max_preserve_days`。
   - `max_preserve_days` 是認領期之後的額外天數，不再要求它大於或等於 `max_claim_days`；仍須符合天數欄位本身的正整數範圍。
   - `pending` 類別若可選擇販售，必須能取得保存期限；類別沒有 `Sell_rule` 時的既有 `NULL` 行為須配合此定義處理。
3. **Authority 頁面與 API**
   - 新增逾期待處理清單 API，僅回傳登入 Authority 自己保管的 `overdue_pending` 物品。
   - 支援 `pending` 物品逐件選擇販售或轉為 `waiting_disposal`；選擇販售後可加入販售場次。
   - 保留既有權限、場次開始時間、保存期限及有效交易檢查，避免已預約或已完成交易的物品被處置。
4. **既有資料**
   - 新頁面納入目前已存在的 `overdue_pending` 物品，並依其類別規則提供對應操作。
   - 類別規則修改後，期限與後續逾期判斷使用新公式；已完成狀態不重新開啟，既有有效販售及交易依販售流程處理。

## 需同步更新的文件與測試

- 後端逾期排程、狀態推導、Authority 逾期清單與販售上架 API。
- `PRESERVE_DEADLINE` 公式及 Admin 類別規則對 `max_preserve_days` 的驗證。
- Authority 前端新增的逾期待處理頁面，以及 `pending` 物品的販售／處置操作。
- `api.md` 的逾期清單、販售場次與排程規格。
- `Schema.md` 的物品生命週期、狀態轉換圖及保存期限公式。
- `LostAndFound_report/main.typ` 中的逾期規則、保存期限公式與流程圖。
- 對應的單元測試與整合測試，涵蓋新期限公式與邊界、`pending` 的兩種選擇、販售場次及有效交易。

## DB 端已同步的部分（2026-12-05）

- **schema 不變**：`max_preserve_days` 欄位不動，只改定義；`Schema.md`、報告已改成「保存期限 = 認領期限 + `max_preserve_days` 天」。
- **seed 資料**（`data/db_csv/`、`data/user_events.jsonl`）已依本決策重新產生：
  - `sell` 類：`overdue_pending` 留到保存期限，由 00:00 排程轉 `waiting_disposal`，之後 1～14 天處分。
  - `pending` 類：逾期後 1～30 天由管理員決定不販售、轉 `waiting_disposal`，都在保存期限前。
  - 上架物品的保存期限都晚於上架時間。`ITEM1900447`（米白色 NTU 棒球帽）的保存期限是 2026/10/8，早於 11/1～11/5 的上架時間，已從 `SESSION49001` 移除，改為 10/8 轉 `waiting_disposal`。
  - `ITEM2302210`（衣物，粉紅小毯子）的類別登錯：原本是 TYPE23 其他，改為 TYPE19 衣物，ID 改為 `ITEM1900607`。上架照片的 `photo_url` 不變，R2 上的檔名仍是 `ITEM2302210.jpg`。
  - 通知：移除兩種後端 `notify_tracks` 不會產生的通知，`notification_id` 重新編號：
    - 追蹤到期後才發的 23 筆。
    - 物品當天 18:00 前已被領回卻仍通知的 22 筆。
  - 物品狀態的變化：

    | 狀態 | 改之前 | 改之後 |
    | --- | --- | --- |
    | `overdue_pending` | 44 | 128 |
    | `waiting_disposal` | 35 | 30 |
    | `disposed` | 7,956 | 7,878 |
    | `selling` | 8 | 7 |

    其他狀態不變。

## 需要後端決定或處理

1. **認領期限的算法不一致**
   - 本文件與 `api.md`、後端 `CLAIM_DEADLINE` 用 `record_time + max_claim_days`。
   - `Schema.md` 2.2（第十節第 1 點已定案）、報告與 seed 資料用「登記日隔天起算，期滿隔日 00:00」，例如 11/24 登記、30 天 → 12/25 00:00。
   - seed 的 `record_time` 都是 00:00，兩種算法差 1 天。
   - 請統一用哪一種。保存期限也以同一個認領期限為基準；DB 端的資料目前用後者。
2. **整合測試寫死的 seed 資料要更新**：以下 7 個測試因上述資料變動而失敗，失敗的都是寫死的數字、ID 或順序，不是程式邏輯。
   - `test_authority_items.py::test_list_only_includes_own_items_with_public_filters`
   - `test_authority_sessions.py::test_started_session_is_locked`
   - `test_authority_sessions.py::test_sellable_list`
   - `test_authority_sessions.py::test_disposal_list`
   - `test_items.py::test_status_filter_matches_any_selected_status`
   - `test_sessions.py::test_seed_session_summary`
   - `test_sessions.py::test_selling_item_detail_for_guest`

   主要的變動：`SESSION49001` 從 9 件變成 8 件，`ITEM2302210` 改為 `ITEM1900607`，`ITEM1900447` 已不在場次中，`overdue_pending`、`waiting_disposal` 的件數改變。另外 `ITEM1900607` 已是 `sell` 類，`test_sellable_list` 需要另找 `pending` 的物品。
3. **`sales_one_active_per_item`（`docs/index-proposal.md`）還沒加進 schema**
   - 加了之後，`backend/scripts/concurrency_demo.py` 的對照組（沒有 `FOR UPDATE` 時產生兩筆有效交易，報告 3.4 用）會被 index 擋下，只剩一筆。
   - 以下 2 個測試會失敗：
     - `test_concurrency_demo.py::test_reservation_without_row_lock_creates_two_active_sales`
     - `test_sales.py::test_partial_unique_index_violation_becomes_409`：測試自己建立 index，index 已存在時會出現 `DuplicateTable`。
   - 請決定做法：
     - (a) 加 index，對照組在自己的 transaction 內暫時 `DROP INDEX`，結束時 rollback；報告 3.4 一併說明 row lock 與 index 兩道防線。
     - (b) 不加 index，只靠 `FOR UPDATE`。
   - 決定後由 DB 端加進 `db/schema.sql`。

## 後端的處理（2026-12-05）

1. **認領期限**：統一採 `Schema.md` 2.2 的算法，從登記日（臺北時間）隔天起算 `max_claim_days` 天，期滿隔日 00:00 到期，與追蹤的 `expires_at` 相同。保存期限 = 此認領期限 + `max_preserve_days` 天。`api.md` 的 `claim_deadline`、`preserve_deadline` 已同步。
2. **整合測試**：7 個測試已依新的 seed 資料更新；`test_sellable_list` 改用測試建立的 `pending` 物品。
3. **`sales_one_active_per_item`**：已加入 `db/schema.sql`。併行展示的對照組不刪除 index，改為展示兩道防線：
   - 沒有 `FOR UPDATE` 時，第二人同樣讀到 `selling` 而通過應用層的檢查，INSERT 被 index 擋下。
   - 有 `FOR UPDATE` 時，第二人在讀取物品時等待，讀到 `pending_payment` 後放棄。
   - 兩種情況 DB 中都只有一筆有效交易。Supabase 上的資料庫需要另外執行此 `CREATE UNIQUE INDEX`。
4. **Authority 的操作**：
   - 逾期待處理頁使用 `GET /api/authority/overdue?list=overdue_pending`。
   - 不販售使用 `POST /api/authority/items/{item_id}/send-to-disposal`，只接受 `overdue_action = pending` 且狀態為 `overdue_pending` 的物品；`sell` 類別等保存期限到期，由排程轉 `waiting_disposal`。
   - `pending` 類別的物品可以上架，條件與 `sell` 相同。
5. **類別規則**：`overdue_action` 為 `sell` 或 `pending` 時 `max_preserve_days` 必填；不再要求 `max_preserve_days` 大於或等於 `max_claim_days`。

## 待前端處理（2026-12-06）

前端（`frontend/js/authority.js`、`admin.js`、`core.js`）在後端修改前完成，仍是舊規則。後端 API 已就緒，以下需要前端配合修改：

1. **逾期待處理頁沒有操作**（`authority.js` 的 `aPending`）
   - 說明文字寫「這類物品不能上架販售」，與本決策不符。
   - 目前取 `?list=sellable` 的全部物品後在前端篩選，可改用 `GET /api/authority/overdue?list=overdue_pending`。這支 API 直接回傳 `overdue_pending` 的物品並在後端分頁，`sell` 類也包含在內，要不要一起列出由前端決定。
   - `pending` 物品要提供兩個操作：
     - **安排販售**：沿用 `listModal` 加入場次。
     - **不販售**：呼叫 `POST /api/authority/items/{item_id}/send-to-disposal`，成功後物品轉 `waiting_disposal`。只接受 `pending` 類，`sell` 類會回 `422 ITEM_NOT_DISPOSABLE`。
2. **拍賣會頁與場次頁只讓 `sell` 上架**（`authority.js`）
   - `aSessions` 用 `overdue_action === 'sell'` 篩選，`pending` 物品不會出現。
   - `overdueCard` 對非 `sell` 的物品顯示「此類別不可上架」。場次頁的 `?list=sellable&session_id=` 已會回傳 `pending` 物品，但卡片上沒有「加入場次」按鈕。
   - 兩處都改成 `sell` 或 `pending` 可上架。
3. **管理員的保存天數設定擋掉合法的值**（`admin.js` 的 `adRules`）
   - 頁面說明寫「可販售類別自登記日起算」，應改為「從認領期限結束後起算」。
   - 輸入的天數小於招領天數時，前端會跳出「最長保存天數不應小於招領天數」並還原輸入值。後端已取消這個限制；目前衣物、水壺、圖書等類別的保存天數本來就是 60 天，小於招領的 180 天，因此管理員無法修改這些類別。
   - 第 33 行註解的「小於招領天數時 422」也要刪掉。
4. **待丟棄頁的「逾期處理」欄位**（`authority.js` 的待丟棄頁）
   - 不是 `sell` 的物品一律顯示「類別規定」加上處理方式。`pending` 物品因此顯示「類別規定待定」。
   - `pending` 物品進入待丟棄只有兩種原因：管理員選擇不販售，或超過保存期限。建議分別顯示「管理員決定不販售」與「超過保存期限」。
   - `DisposalItem` 目前沒有 `preserve_deadline`，前端無法分辨是哪一種原因。需要後端在 `DisposalItem` 加上 `preserve_deadline`：`waiting_since` 早於 `preserve_deadline` 就是管理員不販售。若後端不加，前端只能統一顯示「待定」。

## 補上近半年的販售場次與交易（2026-12-06，DB 端）

報告的「各種類物品賣掉的成效」原本只有 `SESSION49001` 一筆待付款交易，算不出結果，因此在 seed 資料補上 2026/06–10 已結束的場次（`data/build_sales_history.py`）：

- 駐警隊（`USER0024`）、二活（`USER0012`）、計中（`USER0010`）共 7 場，ID 為 `SESSION00001`～`SESSION00007`；上架 93 件，交易 `SALE00001`～`SALE00058`（completed 53、expired 4、cancelled 1）。
- 物品狀態照後端的推導規則：`overdue_pending → pending_sale → selling → pending_payment → sold`，沒賣掉的回到 `overdue_pending`。只改有上架的物品，其他資料不變。
- `SESSION49001`、`SALE49001` 與總圖一樓服務台（`USER0049`）的物品都沒動。新 ID 都小於 49001，後端新增時取最大流水號 + 1，不會衝突。
- 計中兩場（`SESSION00003`、`SESSION00007`，demo 用）的 8 件商品有照片，存在 R2，路徑和後端相同（`<場次>/<物品>.<副檔名>`）；其他歷史商品沒有照片，`photo_url` 為 `NULL`。
- `data/user_events.jsonl` 補上這些商品的 `view_listing`，原有的事件不變。

**需要後端更新的整合測試**：以下 2 個測試寫死了 seed 的件數，其餘測試都通過。

- `test_items.py::test_status_filter_matches_any_selected_status`：`128 + 30` 改為 `102 + 29`（`overdue_pending` 102 件、`waiting_disposal` 29 件）。
- `test_sessions.py::test_session_list_is_paginated`：`USER0012` 多了 2 個已結束的場次，`"total": 5` 改為 `7`。

## SESSION49001 延長到 2027/1/6（2026-12-06，DB 端）

為了 demo 時還能在這場購買，`SESSION49001` 的結束時間從 2026-12-06 23:59:59 改為 2027-01-06 23:59:59（臺北時間），其他欄位不變。

- 後端規則只在上架時檢查場次開始時間早於保存期限，所以延長不影響已上架的 8 件商品。場次結束時沒賣掉、保存期限已過的商品，照原本的規則轉 `waiting_disposal`。
- `user_events.jsonl` 不受影響：資料截止日 11/18 時這場本來就在進行中。

**需要後端更新的整合測試**：以下測試寫死了原本的結束時間，`"2026-12-06T23:59:59+08:00"` 要改成 `"2027-01-06T23:59:59+08:00"`。

- `test_sessions.py::test_seed_session_summary`
- `test_authority_items.py::test_detail_includes_history_listings_and_preserve_deadline`
- `test_authority_sessions.py::test_sellable_list`
- `test_events.py` 的 `SEED_SESSION_END` 改成 `datetime(2027, 1, 6, 15, 59, 59, tzinfo=UTC)`，註解也一起改。目前還會通過，12/7 起會失敗。
