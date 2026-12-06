// 報告 3.3「效能分析與索引設計」的草稿，取代 main.typ 的 TODO。
// main.typ 為已繳交的版本，不直接修改；可單獨編譯預覽：typst compile draft_3.3.typ
// 分析的指令為 3.2「Member：搜尋遺失物」的 search_items.sql。數據皆在本機 PostgreSQL 18 實際量測：
//   - 放大資料：資料庫 lostfound_1m，匯入 data/db_csv 與 data/perf_csv（由 data/perf_csv/generate_perf_data.py 產生）。
//   - 原始資料：資料庫 lostfound_real，只匯入 data/db_csv。
// 定稿前待確認：
//   1. 文中的索引目前只在測試資料庫建立，db/schema.sql 還沒有；若報告寫「資料庫建立了這些索引」，需把部分索引等加進 schema.sql。
//   2. 「單一值改用 =」「type.name 改為 ARRAY(子查詢)」是改寫後的 SQL，backend/app/item_search.py 目前仍是原寫法。
//   3. 文中的索引名稱與測試時建立的相同；測試資料庫 lostfound_1m 目前留有 idx_item_status_record 與 idx_item_claiming_record。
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
#counter(heading).update((3, 2))  // 單獨編譯時，下方標題編號為 3.3

== 效能分析與索引設計

系統中最常執行、資料量最大的指令是遺失物搜尋（`GET /api/items`）：使用者可任意組合關鍵字、類別、建築物、顏色、狀態、樓層與拾獲日期，並依登記或拾獲時間排序分頁，查詢對象是數萬筆等級的 `ITEM`。由於條件組合很多，無法事先為每一種組合準備最佳的執行方式，因此我們以這支 API 作為效能分析與索引設計的對象，分析的指令即 3.2 節「Member：搜尋遺失物」的 `search_items.sql`（關鍵字「保溫」、黑色、招領中，依登記時間由新到舊取前 20 筆）。

真實資料只有約一萬七千件物品，因此我們以 Python 程式以同類別的真實物品為模板產生新物品，沿用品名、描述、地點、建築物、保管單位與顏色，拾獲日期在模板日期前後 60 天內，使各篩選條件的分布接近真實資料；狀態歷程與領回紀錄依相同的生命週期規則產生（依類別的領回機率與延遲決定是否領回，未領回者 181 天後逾期並依類別處分，各參數皆由真實資料算出）。加上原本的資料，`ITEM` 共 1,000,000 筆，`ITEM_COLORS` 377,077 筆，`ITEM_STATUS` 2,599,878 筆，其中招領中的物品有 58,009 筆（5.8%，真實資料為 6.1%）。這支指令在放大後的資料中符合條件的有 279 筆。

=== 測量方法

以下測量都在一台本機 Windows 電腦上以 PostgreSQL 18 執行，以 `EXPLAIN (ANALYZE, BUFFERS)` 取得資料庫端的執行時間（不含網路傳輸）與讀取的 buffer 數。每種索引設計都先重建索引並執行 `VACUUM ANALYZE`，再連續執行 21 次（資料已在快取中）取中位數。

=== 沒有索引時的執行計畫

在原始資料（17,152 筆）上，這支指令只需約 11 毫秒；放大到 100 萬筆後，沒有索引時需要約 1,160 毫秒，讀取約 50 萬個 buffer。從執行計畫可以看到，資料庫沒有從 `ITEM` 出發，而是先從 `ITEM_COLORS` 找出全部 127,745 件黑色物品，再逐一用主鍵到 `ITEM` 查詢，之後才檢查狀態與關鍵字，最後對剩下的 279 筆排序取 20 筆。雖然只需要 20 筆，卻做了 12 萬多次主鍵查詢。

=== 原寫法下索引沒有效果

我們先替這支指令建立索引（見下節），但在原寫法下，執行時間仍約 1,140 到 1,160 毫秒，和沒有索引時（約 1,160 毫秒）幾乎相同。原因（我們的推測，以下改寫後的結果與此一致）出在 `WHERE` 的關鍵字條件：

```sql
WHERE (i.name ILIKE '%保溫%' OR i.description ILIKE '%保溫%'
       OR i.location_description ILIKE '%保溫%' OR t.name ILIKE '%保溫%')
  AND i.current_status = ANY('{claiming}')
```

四個條件以 `OR` 連接，其中 `t.name` 是另一張表 `TYPE` 的欄位，整個條件必須等 JOIN 之後才能判斷，planner 因此仍從黑色物品出發。我們把它改寫：先查出名稱符合的類別，再用 `i.type_id = ANY(ARRAY(子查詢))` 比對（`TYPE` 只有 23 筆，子查詢只執行一次；`ITEM.type_id` 為 `NOT NULL` 外鍵，結果與原寫法相同）。

同時，後端把狀態寫成 `ANY('{claiming}')`。`ANY(陣列)` 表示「等於陣列中的任何一個值」，相當於 `IN`；因為使用者可以複選狀態、類別與建築物，後端事先不知道會選幾個，所以一律傳入陣列，即使只選一個值也是。我們改為只選一個值時用 `=`，選多個值才用 `ANY`。改寫後的 `WHERE` 如下（`SELECT` 與 `FROM` 同 3.2 節）：

```sql
WHERE (i.name ILIKE '%保溫%' OR i.description ILIKE '%保溫%'
       OR i.location_description ILIKE '%保溫%'
       OR i.type_id = ANY(ARRAY(SELECT type_id FROM type WHERE name ILIKE '%保溫%')))
  AND i.current_status = 'claiming'
  AND EXISTS (SELECT 1 FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
              WHERE ic.item_id = i.item_id AND c.color_name = ANY('{黑色}'))
ORDER BY i.record_time DESC, i.item_id DESC
LIMIT 20 OFFSET 0;
```

=== 改寫後的索引效果

有效的索引有兩種（@tab:perf-index）：組合索引 B，以及只包含招領中物品的部分索引 C。

#figure(
  kind: table,
  caption: [有效的索引設計],
  rtable((
    header: ("設計", "索引", "欄位", "大小"),
    rows: (
      ("B", [`idx_item_status_record`], [`ITEM(current_status, record_time DESC, item_id DESC)`（組合）], "56 MB"),
      ("C", [`idx_item_claiming_record`], [`ITEM(record_time DESC, item_id DESC) WHERE current_status = 'claiming'`（部分）], "2.3 MB"),
    ),
  ), mono-body: false),
) <tab:perf-index>

@tab:perf-result 的三欄是同一支指令的三種寫法：「原寫法」是 3.2 節目前的寫法；「改寫後」做了上述兩項改寫；「改寫後，狀態用 ANY」只做第一項改寫（`type_id = ANY(ARRAY(子查詢))`），狀態仍寫成 `ANY`，用來分辨兩項改寫各自的效果。

#figure(
  kind: table,
  caption: [100 萬筆 `ITEM` 上的執行時間（毫秒，中位數）],
  rtable((
    header: ("設計", "原寫法", "改寫後", "改寫後，狀態用 ANY"),
    rows: (
      ("A：無索引", "1,161.9", "1,106.9", "1,116.6"),
      ("B：組合索引", "1,138.1", "11.5", "1,141.0"),
      ("C：部分索引", "1,154.2", "11.7", "11.9"),
    ),
  ), mono-body: false),
) <tab:perf-result>

改寫後只要有索引，執行時間就從約 1,150 毫秒降到約 12 毫秒，約快 100 倍，讀取的 buffer 數從約 50 萬降到約 3,700。從執行計畫可以看到，資料庫改為沿著索引由新到舊讀取招領中的物品，逐筆檢查關鍵字，符合的再檢查顏色：只讀了約 3,100 筆索引項目，找到 107 筆符合關鍵字的物品，其中 20 筆有黑色，就湊滿 20 筆而停止：

```
Limit  (actual time=0.996..12.179 rows=20)
  ->  Nested Loop Semi Join  (rows=20)
        ->  Index Scan using idx_item_claiming_record on item i  (rows=107)
              Filter: (name ~~* '%保溫%' OR description ~~* '%保溫%' OR
                       location_description ~~* '%保溫%' OR type_id = ANY (InitPlan 2))
              Rows Removed by Filter: 2991
        ->  Index Only Scan using item_colors_pkey on item_colors ic  (loops=107)
Buffers: shared hit=3659        Execution Time: 12.337 ms
```

改寫有效，是因為兩項改寫各移除了一個阻礙：

- *跨表的 `OR` 條件*：原寫法的 `t.name` 讓整個關鍵字條件必須等 JOIN 之後才能判斷，planner 從黑色物品下手。改寫後四個條件都只用到 `ITEM` 自己的欄位，掃描 `ITEM` 時就能直接判斷。
- *`ANY` 與索引的順序*：以索引 B 為例，索引內先依狀態、再依時間排序。條件為 `current_status = 'claiming'` 時，只需看 `claiming` 那一段，其內容已依時間排好，讀前 20 筆就是答案。條件為 `ANY('{claiming}')` 時，陣列可能含有多個值，各段拼起來就不是整體依時間排序，我們推測 planner 因此不採用索引的順序，改為先找出全部符合的列再排序，所以 B 在這一欄退回約 1,140 毫秒。部分索引 C 裡只有招領中一種狀態，不需要這個保證，所以不受影響。

兩者的效能相同，但 C 只有 B 的 1/24（2.3 MB 對 56 MB），而且不受 `ANY` 影響，因此以部分索引最划算。這個做法能成立，是因為招領中的物品都是近半年登記的，由新到舊讀取很快就能找到 20 筆；符合條件的物品太少時（例如原始資料只有 5 筆），資料庫得讀完整個索引，優勢會縮小，原始資料上所有設計都約 11 毫秒，索引沒有差別。

我們也測過單欄、顏色、`pg_trgm` 全文、覆蓋與不分狀態排序等其他索引，這些設計沒有額外好處或效果不好（單欄與 `pg_trgm` 沒有效果，覆蓋索引不比部分索引快但大了 40 倍以上，不分狀態排序索引慢約 6 倍），細節從略。單一值用 `=` 對其他單選條件也有幫助：以保管單位為例，`= ANY('{USER0024}')` 需要 166 毫秒，`= 'USER0024'` 只需要 0.8 毫秒。

=== 索引的寫入成本

索引會讓新增物品變慢。我們在交易中插入 20,000 筆 `ITEM` 後 `ROLLBACK`，取 5 次的中位數（@tab:perf-write）：

#figure(
  kind: table,
  caption: [插入 20,000 筆 `ITEM` 的時間],
  rtable((
    header: ("索引組合", "時間（毫秒）", "相對沒有索引"),
    rows: (
      ("沒有額外索引", "387", "1.0 倍"),
      ("五個招領中部分索引加顏色索引", "417", "1.1 倍"),
      ("五個組合索引加顏色索引", "1,027", "2.7 倍"),
    ),
  ), mono-body: false),
) <tab:perf-write>

部分索引只需維護招領中的物品（約 6%），寫入只慢約 8%；組合索引則慢 2.7 倍。

=== 分頁的總筆數查詢與小結

搜尋 API 每次還會執行一句 `SELECT COUNT(*) FROM (SELECT 1 … LIMIT 1001)` 計算總筆數。它沒有 `ORDER BY`，不能靠索引順序提早停止，在所有索引設計下都仍需約 1,150 毫秒；改寫為先在招領中的物品上篩選關鍵字的寫法可降到約 130 到 180 毫秒，但剩下的時間花在逐筆 `ILIKE` 比對，索引已無幫助。

整體而言，在 100 萬筆資料上，搜尋指令的頁面查詢從約 1,150 毫秒降到約 12 毫秒，靠的是改寫指令與建立依 `record_time` 排序的索引兩件事一起做，只做其中一件都沒有效果。限制是：新資料由真實物品模板產生，關鍵字的命中數比真實的更集中；測量都在資料已進快取的狀態；分頁的總筆數查詢仍受限於兩字關鍵字的比對成本。
