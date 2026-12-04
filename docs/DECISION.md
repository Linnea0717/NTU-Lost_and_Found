# 逾期待處理物品流程決策

> 狀態：已決定，待實作  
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