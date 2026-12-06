// 報告 3.4「交易管理與併行控制」的草稿。main.typ 為已繳交的版本，不直接修改；
// 定稿時把下方 == 起的內容移入 main.typ 的 3.4 節。可單獨編譯預覽：typst compile draft_3.4.typ
#import "typst 模板/homework.typ": *
#import "assets/common.typ": *

#show: homework.with(
  class: "資料庫管理（115-1）",
  type: "期末專案報告",
  num: "",
  anonymous: true,
)

// 中文
#set text(lang: "zh", region: "tw", size: 10pt)
#set par(first-line-indent: (amount: 2em, all: true), spacing: 0.75em, leading: 0.65em)
#set page(margin: (x: 1.5cm, top: 1.8cm, bottom: 1.6cm))
#set heading(numbering: "1.1")
#show heading.where(level: 1): set text(size: 14pt)
#show heading.where(level: 2): set text(size: 12pt)
#show heading: set block(above: 1em, below: 0.5em)
#show figure.where(kind: table): set figure(supplement: [表])
#show figure.where(kind: image): set figure(supplement: [圖])
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.caption: set text(size: 9.5pt)
#show figure.caption.where(position: top): it => block(sticky: true, it)  // 表格標題不和表格拆到兩頁
#show figure: set par(justify: false, first-line-indent: 0em)
#show figure: set block(above: 0.6em, below: 0.7em)
#show raw.where(block: false): breakable-raw
#show raw: set text(font: ("DejaVu Sans Mono", "Noto Serif CJK TC"))
#show raw.where(block: true): set text(size: 8pt)
#codly(inset: 0.12em, display-icon: false)
#set list(indent: 0.6em)
#set enum(indent: 0.6em)


#counter(heading).update((3, 3))  // 單獨編譯時，下方標題編號為 3.4

== 交易管理與併行控制

後端以 psycopg 3 直接控制 transaction：每個寫入操作所需的檢查與寫入在同一個 transaction 內完成，正常結束時 commit，發生錯誤時整筆 rollback；排程一次處理多件物品時，每件物品各自一個 transaction，鎖只在處理該件物品期間持有。隔離等級使用 PostgreSQL 預設的 READ COMMITTED；需要「先檢查狀態、再依結果寫入」的操作，則在檢查前以 `SELECT ... FOR UPDATE` 鎖住相關的列，讓同一筆資料的變更依序執行。

=== 需要交易管理的操作

@tab:transactions 列出系統中須在同一個 transaction 內完成的寫入。其中物品狀態的變更最常見：`ITEM_STATUS` 記錄完整歷程，`ITEM.current_status` 是刻意保留的冗餘欄位，兩者一定在同一個 transaction 內寫入，歷程的最後一筆因此永遠等於 `current_status`。

#figure(
  kind: table,
  caption: [須在同一個 transaction 內完成的操作],
  rtable((
    header: ("操作", "同一 transaction 內的寫入", "先鎖住"),
    rows: (
      ([物品狀態變更], [INSERT `ITEM_STATUS`、UPDATE `ITEM.current_status`], [`ITEM`]),
      ([登記領回], [INSERT `ITEM_RECLAIMED`、物品轉 `reclaimed`、會員符合的追蹤轉 `found`], [`ITEM` → `MEMBER_TRACK`]),
      ([上架、下架], [INSERT／DELETE `SELLING_ITEM`、重新判斷物品狀態], [`SELLING_SESSION` → `ITEM`]),
      ([搶購預約], [INSERT `SALES`、物品轉 `pending_payment`], [`ITEM`]),
      ([取消、付款逾期], [`SALES` 轉 `cancelled`／`expired`、重新判斷物品狀態], [`ITEM` → `SALES`]),
      ([確認付款], [`SALES` 轉 `completed`、物品轉 `sold`], [`ITEM` → `SALES`]),
      ([修改追蹤條件], [替換 `TRACK_ITEM_*` 四張條件表], [`MEMBER_TRACK`]),
    ),
  ), mono-body: false),
) <tab:transactions>

例如登記領回時，若會員出示的認領碼驗證失敗，領回紀錄、物品狀態與追蹤狀態都不會寫入；若沒有 transaction，可能出現物品已是 `reclaimed`，卻沒有對應領回紀錄的情形。

=== 搶購預約的併行控制

逾期物品上架販售時，多位會員可能在同一時間預約同一件物品，而同一件物品在任一時刻最多只能有一筆 `pending_payment` 或 `completed` 的交易。預約的邏輯是「物品仍是 `selling` 才寫入交易」，屬於典型的 check-then-act：若兩個 transaction 先後讀到 `selling`，再各自寫入交易，就會產生兩筆有效交易，物品被賣給兩個人。

我們以兩道防線處理。第一道是 row lock：預約的 transaction（3.2 節「Member：搶購預約」）在第 1 步以 `FOR UPDATE` 鎖住該物品在 `ITEM` 中的列。後到的請求在第 1 步等待，直到前一個 transaction commit 才取得鎖。READ COMMITTED 下每個陳述式讀取最新的已 commit 資料，因此它在第 3 步看到前一筆 `pending_payment` 交易，回傳 `409 ITEM_ALREADY_RESERVED`。第 3 步依交易、上架場次與保存期限重新判斷物品狀態，而不只看 `current_status`：場次剛開始時，排程可能尚未把物品從 `pending_sale` 轉為 `selling`，此時這一步會先把物品更新為 `selling` 再繼續預約。

*鎖定單位的選擇。* 我們鎖的是物品（`ITEM` 的一列），而不是上架紀錄 `SELLING_ITEM (item_id, session_id)` 或整個場次：

- 同一件物品可以同時上架在多個場次，「最多一筆有效交易」的限制以物品為單位。若只鎖 `(item_id, session_id)`，從不同場次預約同一件物品的請求不會互相等待，仍會重複售出。
- 鎖單一物品不影響其他物品：同一場次中不同物品的預約可以同時進行，不需要鎖整個場次或整張表。
- 取消、確認付款、付款逾期與排程變更物品狀態時，也都先鎖同一列，同一件物品的所有狀態變更因此依序執行。

第二道是 `SALES` 上的 partial unique index，直接在 DB 層表達「同一件物品最多一筆有效交易」：

```sql
CREATE UNIQUE INDEX sales_one_active_per_item ON sales (item_id)
WHERE status IN ('pending_payment', 'completed');
```

index 只涵蓋有效交易，`cancelled`、`expired` 的歷史交易不受限制，同一件物品被取消後仍可再次預約。正常流程中 row lock 已讓預約依序執行，不會觸發此 index；它防範的是日後新增的程式路徑忘記先鎖物品，或有人直接以 SQL 修改資料。後端依違反的 constraint 名稱辨識此錯誤，同樣回傳 `409 ITEM_ALREADY_RESERVED`。只靠 index 也能擋下重複的交易，但 row lock 還保護了第 3 步的狀態判斷，以及同一 transaction 內對 `ITEM`、`ITEM_STATUS` 的寫入，讓同一件物品的所有狀態變更依序執行，因此兩者並用。

我們也考慮過把隔離等級提高到 SERIALIZABLE，但衝突時 PostgreSQL 會讓其中一方回傳 serialization failure，應用程式須自行重試；row lock 則讓後到的請求等待後直接讀到結果，回應也較明確。

*鎖定順序與 deadlock。* 同時鎖住多種資料時，所有程式都依固定順序取得鎖：場次 → 物品 → 交易或追蹤。例如付款逾期的排程若先整批 UPDATE `SALES`、再處理物品，它會持有交易列的鎖去等物品，而同時確認付款的請求持有物品的鎖去等交易列，兩邊互相等待形成 deadlock。因此排程改為逐筆處理，每筆都先鎖物品、再更新交易。確認付款與會員取消同時送出時，同樣只有先取得物品鎖的一方成功，另一方回傳 `409 INVALID_SALE_STATUS`。

*主鍵的產生。* `SALE49002` 這類主鍵由「目前最大流水號加一」產生。兩個 transaction 若同時預約不同物品，物品鎖不會互相阻擋，可能算出相同的 ID。因此取號前先以 `pg_advisory_xact_lock` 取得該表專用的 advisory lock（第 4 步），commit 時自動釋放，同時新增的 transaction 會依序取號。

=== 併行預約的測試

我們撰寫了測試腳本 `backend/scripts/concurrency_demo.py`，對執行中的後端同時送出多個預約請求。腳本自動建立進行中的場次與上架物品，並以 20 個會員帳號同時預約；為確保請求確實同時抵達資料庫，腳本先從另一條連線鎖住該物品，等到後端的請求都停在第 1 步的 `FOR UPDATE`（以 `pg_stat_activity` 確認）後才放行。後端的連線池有 5 條連線，因此同時在資料庫等待 row lock 的請求為 5 個，其餘請求在後端等待連線。每一輪請求結束後，腳本查詢資料庫，確認該物品恰好一筆有效交易；情境結束後刪除測試資料，因此可以重複執行。結果如 @tab:concurrency-result 所示。

#figure(
  kind: table,
  caption: [併行預約測試結果（每輪 20 個請求）],
  rtable((
    header: ("情境", "等待 row lock", "201", "409", "有效交易"),
    rows: (
      ([同一場次 20 人同時預約], "5", "1", "19", "1"),
      ([物品上架在兩個場次，各 10 人預約], "5", "1", "19", "1"),
      ([取消前：20 人同時預約], "5", "1", "19", "1"),
      ([得標者取消後，20 人再搶一次], "5", "1", "19", [1（另有 1 筆 `cancelled`）]),
    ),
  ), mono-body: false),
) <tab:concurrency-result>

作為對照，腳本另以兩條資料庫連線 A、B 依固定順序交錯預約同一件物品，比較有無 `FOR UPDATE` 的差異（@tab:concurrency-control）。為了讓交錯的順序固定，預約簡化為「讀物品狀態，若為 `selling` 就寫入交易」兩步，寫入的 SQL 與預約的第 5 步相同。沒有 row lock 時，B 依據過時的狀態通過應用層的檢查，寫入交易時才被 `sales_one_active_per_item` 擋下；在建立此 index 之前，同一情境會產生兩筆 `pending_payment` 交易。加上 `FOR UPDATE` 後，B 等到 A commit 才讀到物品狀態，在應用層就放棄預約。

#figure(
  kind: table,
  caption: [兩個 transaction 交錯預約同一件物品],
  rtable((
    header: ("步驟", "沒有 FOR UPDATE", "有 FOR UPDATE"),
    rows: (
      ([1. A 讀物品狀態], [`selling`], [`selling`，A 鎖住物品]),
      ([2. B 讀物品狀態], [`selling`], [等待 A 的鎖]),
      ([3. A 寫入交易並 commit], [成功], [成功，B 取得鎖並讀到 `pending_payment`]),
      ([4. B], [寫入交易，被 index 擋下並 rollback], [讀到已被預約，rollback]),
      ([有效交易筆數], [1（沒有 index 時為 2）], [1]),
    ),
  ), mono-body: false),
) <tab:concurrency-control>
