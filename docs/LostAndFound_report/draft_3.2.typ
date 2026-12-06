// 報告 3.2「重要功能的 SQL／NoSQL 指令」前半（Member、Authority 常用的五個功能）的草稿。
// main.typ 為已繳交的版本，不直接修改；定稿時把下方 == 之後的引言取代 main.typ 3.2 的 TODO，
// 五個 === 小節放在「分析：各種類物品的旺季」之前。可單獨編譯預覽：typst compile draft_3.2.typ
// 範例的 SQL 皆在本機資料庫實際執行（寫入的部分以 ROLLBACK 收尾），結果即下文所述。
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


#counter(heading).update((3, 1))  // 單獨編譯時，下方標題編號為 3.2

== 重要功能的 SQL／NoSQL 指令

本節列出十個重要功能的指令。前五個是 Member 與 Authority 最常使用的功能，以一件物品的流程串起：會員搜尋不到遺失的水壺而建立追蹤，總圖一樓服務台（`USER0049`）登錄拾獲的保溫瓶後，系統通知該會員，會員再到服務台以認領碼領回；最後一個功能為逾期物品販售時的搶購預約。後端以 psycopg 3 執行參數化 SQL，以下的指令為了閱讀方便把參數值直接代入；寫入操作都在單一 transaction 內完成。其餘五個為具決策價值的分析功能。

=== Member：搜尋遺失物

搜尋是訪客與會員最常使用的功能。篩選列可組合關鍵字、類別、顏色、拾獲建築物、樓層、拾獲日期區間與物品狀態，各條件都可以省略，類別、顏色、建築物與狀態可以複選。後端以 `psycopg.sql` 只組合有填寫的條件：每個條件是固定的 SQL 片段，使用者的輸入一律以參數傳入，不拼接進 SQL，關鍵字中的 `%` 與 `_` 也先跳脫。複選以 `= ANY(陣列)` 表示；顏色以 `EXISTS` 子查詢比對 `ITEM_COLORS`，有多個符合顏色的物品不會因 JOIN 而重複出現。日期條件轉成臺北時間 00:00 的時間點再與 `found_time` 比較，欄位不套函式，因此可以使用 index。以下是以關鍵字「保溫」、顏色「黑色」搜尋招領中物品時執行的指令（欄位清單有節錄）：

#code("search_items.sql")

分頁時另以 `SELECT COUNT(*) FROM (SELECT 1 FROM ... WHERE ... LIMIT 1001)` 計算總筆數，最多數到 1,001 筆，不對整張表完整計數。執行結果如 @tab:search-result，`ITEM1700318` 同時有黑色與銀色，仍只出現一次。

#figure(
  kind: table,
  caption: [搜尋「保溫」、黑色、招領中的結果（時間為臺北時間）],
  rtable((
    header: ("item_id", "name", "colors", "拾獲日期", "拾獲建築物", "招領期限"),
    rows: (
      ("ITEM1700291", [保溫瓶], [黑色], "2026-11-09", [總圖書館], "2027-05-09"),
      ("ITEM1700442", [保溫瓶], [黑色], "2026-10-30", [普通教學館], "2027-04-29"),
      ("ITEM1700318", [保溫瓶], [黑色、銀色], "2026-07-27", [總圖書館], "2027-01-24"),
      ("ITEM1700321", [保溫瓶], [黑色], "2026-06-26", [總圖書館], "2026-12-24"),
      ("ITEM1700453", [保溫瓶], [黑色], "2026-06-21", [工學院綜合大樓], "2026-12-19"),
    ),
  )),
) <tab:search-result>

=== Member：建立失物追蹤

遺失的物品還沒被登錄時，會員可以建立追蹤，設定物品類別、拾獲建築物、關鍵字與顏色四種條件，以及追蹤天數。每種條件一張子表，可以複選；子表沒有列代表該條件不限制，因此「不限」不需要特殊值。追蹤與四張子表在同一個 transaction 內寫入，任一條件驗證失敗時整筆不寫入。主鍵沿用既有資料「前綴加流水號」的格式，取號前先取得該表專用的 advisory lock，避免同時建立的追蹤算出相同編號（見 3.4 節）。以下為會員 `USER1001` 追蹤「在總圖書館拾獲的黑色水壺、水杯」30 天：

#code("create_track.sql")

執行後 `MEMBER_TRACK` 新增 `TRACK0264`，狀態為 `active`，`expires_at` 為 2027-01-06 00:00（臺北時間）；`TRACK_ITEM_TYPES`、`TRACK_ITEM_BUILDINGS`、`TRACK_ITEM_COLORS` 各新增一列，`TRACK_ITEM_KEYWORDS` 沒有列。

=== Authority：登錄拾獲物品與追蹤通知

登錄拾獲物品是 Authority 最常使用的功能。物品、顏色與第一筆狀態歷程在同一個 transaction 內寫入；`authority_id` 取自登入者，`record_time` 與狀態由後端決定，前端無法指定。

#code("create_item.sql")

執行後 `ITEM` 新增 `ITEM1700470`，`current_status` 為 `claiming`，`ITEM_STATUS` 新增第一筆歷程。每天 18:00 的排程 `notify_tracks` 以下列指令比對當天新登錄的物品與所有 `active` 追蹤。四種條件各以「子表沒有列，或有一列符合」表示，同時滿足才算符合；關鍵字以 `position()` 做不分大小寫的部分比對，不使用 `LIKE`，關鍵字中的 `%` 與 `_` 照字面比對。`NOTIFICATION` 的 `UNIQUE (track_id, item_id)` 搭配 `ON CONFLICT DO NOTHING`，排程重新執行也不會重複通知。

#code("notify_tracks.sql")

上例回傳一筆 `NOTI000936`（`TRACK0264`、`ITEM1700470`），排程 commit 後寄出通知信。實際的排程分兩步：先查出候選的組合，依序鎖住候選物品與追蹤（`FOR KEY SHARE`）後再寫入，避免寫入時追蹤剛好被會員刪除而違反 FK、整批失敗。

=== Authority：登記領回

會員到保管單位領回物品時，Authority 登記領回者的資料。會員可以出示 App 上的 6 位數認領碼，讓領回紀錄連結到會員帳號；認領碼由後端以 HMAC 計算，每 10 分鐘更換，不存入資料庫。領回紀錄、物品狀態與追蹤狀態在同一個 transaction 內寫入，認領碼不符時整筆 rollback，不會出現物品已是 `reclaimed` 卻沒有領回紀錄的情形。

#code("reclaim_item.sql")

執行後 `ITEM_RECLAIMED` 新增一筆，`ITEM1700470` 的歷程為 `claiming` → `reclaimed`，`TRACK0264` 轉為 `found`，之後不再收到通知；分析「失物追蹤成效」中的「找回」即依此定義。第 4 步先鎖住追蹤、再以另一個陳述式比對條件，是因為 READ COMMITTED 下，`UPDATE` 等到鎖之後只會重新檢查 `MEMBER_TRACK` 的列，條件子表仍是等鎖前的快照；分成兩步後，若剛才等待的是修改追蹤條件的 transaction，比對使用的是修改後的條件。

=== Member：搶購預約

逾期物品上架後，會員在進行中的場次預約商品，預約成立後 7 天內到保管單位付款取貨。預約的 transaction 如下，第 1 步的 `FOR UPDATE` 與 `SALES` 上的 partial unique index 共同保證同一件物品最多一筆有效交易，詳見 3.4 節。

#code("reserve_transaction.sql")

以會員 `USER1001` 預約場次 `SESSION49001` 中的行動電源 `ITEM1201291` 為例，執行後 `SALES` 新增 `SALE49003`（`pending_payment`），物品由 `selling` 轉為 `pending_payment`。之後其他會員再預約同一件物品，會在第 3 步讀到這筆交易而收到 `409 ITEM_ALREADY_RESERVED`。
