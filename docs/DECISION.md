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

## 搜尋與依地點、依類別查詢的效能改寫（2026-12-08，報告 3.3）

> 狀態：**後端尚未修改，請後端依下方「後端要改的 SQL」更新 `where_clause()`。** DB 端已完成（2026-12-08）：`db/schema.sql` 已加入三個索引（尚未 commit），Supabase 與本機 Docker 資料庫都已建立。**兩邊必須同時完成，只做其中一邊沒有效果**（以關鍵字搜尋為例，只有索引、後端仍是原寫法時，查詢仍約 1,150 毫秒）。

### 背景

報告 3.3 在 100 萬筆 `ITEM` 上分析遺失物搜尋（`GET /api/items`，關鍵字「保溫」、黑色、招領中，依登記時間取前 20 筆）。原寫法約 1,150 毫秒，改寫 SQL 並建立索引後約 12 毫秒：

| 索引設計 | 原寫法 | 只改關鍵字比對 | 關鍵字與狀態都改 |
|---|---:|---:|---:|
| 無索引 | 1,161.9 | 1,116.6 | 1,106.9 |
| 組合索引 `(current_status, record_time DESC, item_id DESC)` | 1,138.1 | 1,141.0 | 11.5 |
| 部分索引（招領中） | 1,154.2 | 11.9 | 11.7 |

單位為毫秒，21 次中位數；測試方法、原始數字與重現步驟見 [`analysis/`](../analysis/)。目前的資料量（約 1.7 萬筆）不論有沒有改寫都約 11 毫秒，沒有差別，這些改動是為了資料量成長後的情況。

### 後端要改的 SQL（`backend/app/item_search.py` 的 `where_clause()`）

以下為後端要做的修改，**後端尚未實作**（DB 端為了驗證曾暫時套用同樣的改寫，已還原）。`where_clause()` 由 `GET /api/items`、`GET /api/authority/items`、`GET /api/admin/items` 共用，兩項改寫都不改變回傳結果。

1. **關鍵字條件：把跨表的 `t.name ILIKE` 改成類別代碼比對**

   ```diff
   -                "(i.name ILIKE %s OR i.description ILIKE %s"
   -                " OR i.location_description ILIKE %s OR t.name ILIKE %s)"
   +                "(i.name ILIKE %s OR i.description ILIKE %s OR i.location_description ILIKE %s"
   +                " OR i.type_id = ANY(ARRAY(SELECT type_id FROM type WHERE name ILIKE %s)))"
   ```

   - `t.name` 屬於另一張表，整個 `OR` 要等 JOIN 之後才能判斷，planner 只能從黑色物品等其他條件出發，索引派不上用場。改後四個條件都在 `item` 上，可以沿索引由新到舊讀取、湊滿 20 筆就停。
   - 結果相同：`item.type_id` 是 `NOT NULL` 外鍵，`LEFT JOIN type` 必有一筆，「類別名稱符合」與「`type_id` 在名稱符合的類別中」等價。`type` 只有 23 筆，子查詢只執行一次。
   - 參數仍是四個相同的比對字串（`args += [pattern, pattern, pattern, pattern]` 不用改）。`ITEM_FROM` 的 `LEFT JOIN type` 保留（`SUMMARY_COLUMNS` 仍用 `t.name`、`t.max_claim_days`）。

2. **單一值用 `=`，多個值才用 `ANY`**（`authority_ids`、`type_ids`、`building_ids`、`statuses`）

   ```diff
   -    if filters.authority_ids:
   -        conditions.append(sql.SQL("i.authority_id = ANY(%s)"))
   -        args.append(list(filters.authority_ids))
   -    if filters.type_ids: ...（type_ids、building_ids、statuses 同樣的寫法）
   +    def in_values(column: str, values: tuple[str, ...]) -> None:
   +        # 只選一個值時用 =，讓 (欄位, 排序欄位) 的索引能依序讀取；多個值才用 ANY
   +        if len(values) == 1:
   +            conditions.append(sql.SQL(column + " = %s"))
   +            args.append(values[0])
   +        elif values:
   +            conditions.append(sql.SQL(column + " = ANY(%s)"))
   +            args.append(list(values))
   +
   +    in_values("i.authority_id", filters.authority_ids)
   +    in_values("i.type_id", filters.type_ids)
   +    in_values("i.found_building_id", filters.building_ids)
   +    in_values("i.current_status", filters.statuses)
   ```

   - 前端預設的「招領中」、依地點、依類別的頁面都只帶單一值，原本卻也寫成 `ANY('{claiming}')`。我們推測 `ANY(陣列)` 可能含多個值，planner 無法確定索引的順序就是排序結果，因此不採用索引的順序；單一值的 `=` 則明確。實測：只改關鍵字、狀態仍用 `ANY` 時，組合索引退回約 1,140 毫秒，部分索引不受影響。
   - 傳給 `column` 的都是程式內固定的欄位名稱，使用者輸入仍只以 `%s` 參數傳入，不會有 SQL 注入問題。


### 資料庫要改的（`db/schema.sql`）

1. **加入三個招領中的部分索引**，放在 `item_colors` 之後、「逾期販售」之前：

   ```sql
   -- 招領中物品的部分索引（報告 3.3）：只包含 current_status = 'claiming'（約 6%）。
   -- 搜尋、依地點、依類別的列表與招領數都靠這三個索引；
   -- 查詢的狀態條件必須是單一值 current_status = 'claiming'（見 backend/app/item_search.py）。
   CREATE INDEX idx_item_claiming_record
       ON item (record_time DESC, item_id DESC)
       WHERE current_status = 'claiming';

   CREATE INDEX idx_item_claiming_building
       ON item (found_building_id, record_time DESC, item_id DESC)
       WHERE current_status = 'claiming';

   CREATE INDEX idx_item_claiming_type
       ON item (type_id, record_time DESC, item_id DESC)
       WHERE current_status = 'claiming';
   ```

   同樣的語法也放在 [`docs/LostAndFound_report/assets/code/indexes.sql`](LostAndFound_report/assets/code/indexes.sql)。

2. **已存在的資料庫要另外執行**（`schema.sql` 只在新建資料庫時執行）：
   - Supabase：已於 2026-12-08 建立三個索引。（做法：在 SQL Editor 執行上面三個 `CREATE INDEX`，再執行 `ANALYZE item;`；資料量很大時改用 `CREATE INDEX CONCURRENTLY`，不能放在交易裡。）
   - 本機 Docker：**請大家記得補上索引。** `schema.sql` 只在建立資料庫時執行，已存在的本機資料庫不會自動多出索引；請重新初始化（`docker compose down -v && docker compose up -d --wait`，會清掉本機資料），或在 `lostfound` 與 `lostfound_seed`（整合測試的範本）執行上面三個 `CREATE INDEX`。
   - 整合測試的範本資料庫（`lostfound_seed`）由 `schema.sql` 建立，重新建立後自動包含索引。

3. **不建立**：
   - 組合索引 `(current_status, record_time DESC, item_id DESC)`：效能與部分索引相同，但大小約 24 倍（56 MB 對 2.3 MB），而且狀態寫成 `ANY` 時失效，領回時的寫入成本也較高。
   - `pg_trgm` 全文索引、覆蓋索引、不分狀態的 `record_time` 索引等：報告測過，沒有額外好處或效果不好。
   - [`index-proposal.md`](index-proposal.md)「效能：遺失物查詢」表格中 `item` 的索引建議，由本節取代。其他功能的建議已另行測試，見下方「其他索引」。

4. **索引大小與寫入成本**（100 萬筆）：三個索引約 2.3 MB、2.8 MB、2.8 MB。新登記物品的寫入約慢 1.2 倍，物品被領回（離開招領中）幾乎沒有額外成本。

### 其他索引（`index-proposal.md` 的其餘建議）
依 `index-proposal.md` 的建議逐一測試，沿用後端實際的 SQL。資料表放大到：販售場次 3,008、場次物品 300,101、訂單 150,059、追蹤 100,262、通知 300,935 筆（物品 100 萬筆）。取「查詢明顯變快（約 5 倍以上），且放大後的絕對時間仍有感」的建立；資料量小、沒有改善的不建立。

| 索引（皆已寫入 `db/schema.sql`） | 對應功能 | 執行時間（毫秒） |
| --- | --- | --- |
| `item_status(last_update_time DESC, item_id DESC)`、`item_reclaimed(reclaimed_time DESC, item_id DESC)`、`sales(order_time DESC, sale_id DESC)`、`sales(pickup_time DESC, sale_id DESC) WHERE pickup_time IS NOT NULL`、`member_track(created_at DESC, track_id DESC)`、`notification(notify_date DESC, notification_id DESC)` | 管理者系統紀錄 | 第 1 頁 585 → 1.9，第 50 頁 580 → 25 |
| `item_reclaimed(claimant_user_id, reclaimed_time DESC, item_id DESC) WHERE claimant_user_id IS NOT NULL` | 會員的領回紀錄 | 149 → 1.9 |
| `sales(buyer_user_id, order_time DESC)` | 會員的訂單 | 131 → 23 |
| `selling_item(session_id)` | 場次的物品列表 | 42 → 1.6 |
| `sales(session_id, status)` | 場次的訂單統計、逾期訂單釋放 | 管理者場次列表 769 → 427，釋放逾期訂單 41 → 4.9 |

- 管理者系統紀錄是把六個來源各取前 N 筆再合併，六個索引缺一不可；只建物品相關兩個索引只快約 2 倍，其他來源仍要全表排序。
- **不建立**：`member_track(user_id, created_at)`（8.6 → 1.7，絕對時間小）、`notification(track_id, notify_date)`（既有 `UNIQUE(track_id, item_id)` 已足夠）、`selling_session` 的時間索引（沒有改善）、`sales(order_time) WHERE pending_payment` 與 `member_track(expires_at)` 的排程用部分索引（原本就只要幾毫秒到十幾毫秒）、`item(record_time) WHERE claiming`（與 `idx_item_claiming_record` 重複）。
- **`item(authority_id, …)` 暫不建立**：管理單位的物品列表（預設狀態為「全部」）要靠 `authority_id = %s` 才用得到索引（`(authority_id, record_time DESC, item_id DESC)` 可把約 166 毫秒降到約 1 毫秒），但目前後端用 `= ANY(%s)`，索引不會被選用。後端依上面的建議把單一值改成 `=` 之後再建立。`index-proposal.md` 建議的 `(authority_id, current_status, record_time DESC)` 在我的測試環境（PostgreSQL 18）有效，但 PostgreSQL 18 才有 skip scan，專案使用的 17 可能沒有同樣效果，所以沒有採用。
- 注意：以上在本機 PostgreSQL 18、放大後的合成資料上量測，沒有在專案使用的 PostgreSQL 17 重測。
- **Supabase 與本機 Docker 需要補建**：請執行 `db/schema.sql` 中「其他索引」區塊的 10 個 `CREATE INDEX`，再對各表執行 `ANALYZE`。

### 驗證

- DB 端暫時套用上述後端改寫（已還原），經後端實際的路徑（psycopg 參數綁定）在 100 萬筆資料上量測 `search_items()`，加上三個索引後：招領中第 1 頁約 15 毫秒、熱門建築物（`BD014`）約 6 毫秒、冷門建築物（`BD612`，12 筆）約 1.6 毫秒、冷門類別（`TYPE06`）約 2.2 毫秒；關鍵字搜尋的頁面查詢約 13 毫秒。
- 整合測試（DB 端暫時套用上述後端改寫，並以新的 `schema.sql` 建立範本資料庫）：455 個通過、6 個失敗。6 個失敗都是本文件前面已記載、寫死 seed 資料的測試（`SESSION49001` 結束時間的 4 個、`overdue_pending` 與 `waiting_disposal` 件數的 1 個、場次總數的 1 個），失敗只是預期值過期（例如件數 131 正好等於記載的 `102 + 29`），與索引及 SQL 改寫無關；更新預期值後應可通過。後端正式修改後請再跑一次。
- 驗證索引有被使用：`EXPLAIN (ANALYZE, BUFFERS)` 應出現 `Index Scan using idx_item_claiming_record`（或 `_building`、`_type`）；100 萬筆的測試資料庫與測量查詢見 [`analysis/README.md`](../analysis/README.md)。

### 注意

- 部分索引只有在查詢條件恰好是單一的 `current_status = 'claiming'` 時才會被使用。狀態複選（例如 `claiming` 與 `overdue_pending`）仍走 `ANY`，不使用這些索引，速度維持原狀，不會更慢。若狀態字串日後更名，部分索引的條件也要同步修改。
- **帶關鍵字的搜尋，分頁總筆數的 `COUNT` 查詢仍然慢。** 在後端實際量測，頁面查詢約 13 毫秒，但 `COUNT` 前 10 次約 1.1 到 1.8 秒，第 11 次起降到約 0.12 到 0.18 秒。我們推測是 psycopg 自動 prepare 之後 PostgreSQL 改用了不同的執行計畫，原因未深入分析；連線池中每條連線各自累計次數，所以實際延遲會因連線與執行次數而異。報告 3.3 以 `psql` 寫死參數量到的是前者的約 1,150 毫秒。若要穩定降低，可考慮把 `COUNT` 改寫成先在招領中的物品上篩選關鍵字的寫法（報告測得約 130 到 180 毫秒），這需要另外修改 `pagination.fetch_page()`，這次先不處理。
- 目前資料量小（約 1.7 萬筆），這些改動上線後不會有可感知的差異，主要是為了資料量成長。
