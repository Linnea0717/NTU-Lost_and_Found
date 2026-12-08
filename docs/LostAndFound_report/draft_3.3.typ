// 報告 3.3「效能分析與索引設計」的草稿，取代 main.typ 的 TODO。
// main.typ 為已繳交的版本，不直接修改；可單獨編譯預覽：typst compile draft_3.3.typ
// 分析的指令為 3.2「Member：搜尋遺失物」的 search_items.sql。數據皆在本機 PostgreSQL 18 實際量測：
//   - 放大資料：資料庫 lostfound_1m，匯入 data/db_csv 與 data/perf_csv（由 data/perf_csv/generate_perf_data.py 產生）。
//   - 原始資料：資料庫 lostfound_real，只匯入 data/db_csv。
// 定稿前待確認：
//   1. 文中的索引目前只在測試資料庫建立，db/schema.sql 還沒有；若報告寫「資料庫建立了這些索引」，需把部分索引等加進 schema.sql。
//   2. 「單一值改用 =」「type.name 改為 ARRAY(子查詢)」是改寫後的 SQL，backend/app/item_search.py 目前仍是原寫法。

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

原始資料只有約一萬七千件物品，因此我們以 Python 程式以同類別的物品為模板產生新物品，沿用品名、描述、地點、建築物、保管單位與顏色，拾獲日期在模板日期前後 60 天內，使各篩選條件的分布接近原始資料；狀態歷程與領回紀錄依相同的生命週期規則產生（領回機率、延遲與逾期處分皆由原始資料算出）。加上原本的資料，`ITEM` 共 1,000,000 筆，`ITEM_COLORS` 377,077 筆，`ITEM_STATUS` 2,599,878 筆，其中招領中的物品有 58,009 筆（5.8%，真實資料為 6.1%）。這支指令在放大後有 279 筆符合條件。以下測量在一台本機 Windows 電腦上以 PostgreSQL 18 執行，以 `EXPLAIN (ANALYZE, BUFFERS)` 取得資料庫端的執行時間，每種索引設計先重建索引並執行 `VACUUM ANALYZE`，再連續執行 21 次（資料已在快取中）取中位數。測量用的 SQL、原始數字與重現步驟放在專案的 `analysis/` 資料夾。

#code("search_items.sql")

=== 改寫指令與索引設計

在原始資料（17,152 筆）上，這支指令只需約 11 毫秒，不論有沒有索引都一樣；放大到 100 萬筆後，沒有索引需要約 1,160 毫秒。執行計畫顯示，資料庫沒有從 `ITEM` 出發，而是先從 `ITEM_COLORS` 找出 127,745 件黑色物品，再逐一用主鍵到 `ITEM` 查詢（約 50 萬個 buffer），最後對剩下的 279 筆排序取 20 筆，雖然只需要 20 筆，卻做了 12 萬多次查詢。我們測試了多種索引設計，最後由以下兩個較有效索引做比較（@tab:perf-index）：組合索引 B，以及只包含招領中物品的部分索引 C；但在原寫法下，兩者都沒有效果（約 1,140 到 1,150 毫秒），必須在同時改寫原 SQL 指令才能發揮效果。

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

@tab:perf-change 列出逐步改寫後的執行時間：每一列都在前一列的基礎上再多改一項，數字是完整的搜尋指令在對應索引設計下的執行時間，100 毫秒以內以粗體標示。

#let sql-change(before, after) = grid(
  columns: (auto, 1fr),
  column-gutter: 5pt,
  row-gutter: 3pt,
  text(fill: luma(110))[前], before,
  grid.cell(colspan: 2, line(length: 100%, stroke: (paint: luma(150), thickness: 0.5pt, dash: "dashed"))),
  text(fill: luma(110))[後], after,
)

#figure(
  kind: table,
  caption: [逐步改寫後的執行時間（毫秒，100 萬筆 `ITEM`，21 次的中位數）],
  block(breakable: false, {
    set text(size: 8.5pt)
    set par(justify: false, first-line-indent: 0pt)
    table(
      columns: (auto, 1fr, auto, auto, auto),
      stroke: none,
      align: (left + horizon, left + horizon, center + horizon, center + horizon, center + horizon),
      inset: (x: 6pt, y: 5pt),
      table.vline(x: 2, stroke: 0.4pt + luma(180)),
      toprule,
      [*步驟*], [*SQL改寫*], [*A：無索引*], [*B：組合索引*], [*C：部分索引*],
      midrule,
      [原寫法（3.2 節）], [—], [1,161.9], [1,138.1], [1,154.2],
      table.hline(stroke: 0.3pt + luma(170)),
      [改寫關鍵字比對],
      sql-change(
        `t.name ILIKE '%保溫%'`,
        `i.type_id = ANY(ARRAY(SELECT type_id FROM type WHERE name ILIKE '%保溫%'))`,
      ),
      [1,116.6], [1,141.0], [*11.9*],
      table.hline(stroke: 0.3pt + luma(170)),
      [再把狀態改用 `=`],
      sql-change(
        `current_status = ANY('{claiming}')`,
        `current_status = 'claiming'`,
      ),
      [1,106.9], [*11.5*], [*11.7*],
      toprule,
    )
  }),
) <tab:perf-change>

兩項改寫的原因如下：

- *改寫關鍵字比對*：`t.name` 屬於另一張表，整個 `OR` 要等 JOIN 之後才能判斷，planner 只能從黑色物品出發；改後四個條件都在 `ITEM` 上，可沿索引由新到舊讀取。
- *把狀態改用 `=`*：`ANY(陣列)` 表示「等於陣列中的任何一個值」，相當於 `IN`，後端因為使用者可以複選而一律傳入陣列；我們推測 planner 因為陣列可能含多個值，無法確定索引順序就是排序結果，單一值的 `=` 則明確。部分索引只含招領中一種狀態，所以不受影響。


兩項改寫都做並建立索引後，執行時間從約 1,150 毫秒降到約 12 毫秒，約快 100 倍。此時資料庫沿著索引由新到舊讀取，只讀約 3,100 筆索引項目（其中 107 筆符合關鍵字、20 筆有黑色）就湊滿 20 筆，讀取的 buffer 從約 50 萬降到約 3,700；沒有索引時（A 欄）不論怎麼改寫都沒有效果（約 1,110 到 1,160 毫秒）。改寫後的 `WHERE` 如下（`SELECT` 與 `FROM` 同 3.2 節）：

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

兩種索引的效能相同，但部分索引 C 的大小只有 B 的 1/24、寫入成本不高於 B，物品狀態改變時還幾乎沒有額外成本（見下段），而且不受 `ANY` 影響，因此最後只保留索引 C，不建立組合索引 B。這個做法能成立，是因為招領中的物品都是近半年登記的，由新到舊讀取很快就能找到 20 筆；符合的物品太少時優勢會縮小，這也是原始資料上沒有差別的原因。我們也測過單欄、顏色、`pg_trgm` 全文、覆蓋與不分狀態排序等索引，這些設計沒有額外好處或效果不好，因此細節從略。

索引會讓寫入變慢，因為每次寫入都要同步更新索引。我們測了兩種寫入，皆在交易中處理 20,000 筆後 `ROLLBACK`（每次測量前重建索引，取 5 次中位數）：新登記物品（插入 20,000 筆招領中的 `ITEM`）與物品被領回（20,000 筆由招領中改為已領回）。沒有索引時分別需要 318 與 506 毫秒；只建索引 B 為 396 毫秒（1.2 倍）與 634 毫秒（1.3 倍）；只建索引 C 為 382 毫秒（1.2 倍）與 518 毫秒（1.0 倍）。新登記的物品一開始都是招領中，兩個索引都要更新，成本相近；物品被領回時離開招領中，我們推測 C 不需要新增項目，因此幾乎沒有額外成本，B 則要新增一筆。

搜尋 API 每次還會執行 `SELECT COUNT(*) FROM (SELECT 1 … LIMIT 1001)` 計算總筆數。它不能靠索引順序提早停止，在所有索引設計下都仍需約 1,150 毫秒；改為先在招領中的物品上篩選關鍵字的寫法可降到約 130 到 180 毫秒，但剩下的時間花在逐筆 `ILIKE` 比對，索引已無幫助。

=== 依地點、依類別搜尋

「依地點搜尋」與「依類別搜尋」是兩個主要入口：進入頁面時以 `GROUP BY` 計算各建築物（類別）招領中的物品數，點選後以 `GET /api/items?building_id=…&status=claiming` 取前 20 筆。這兩類查詢沒有關鍵字，不需要改寫，只需單一值用 `=`。招領中的物品分布不均，因此各取一個熱門與一個冷門的項目：建築物 `BD014`（18,106 筆招領中）與 `BD612`（12 筆），類別 `TYPE12`（11,762 筆）與 `TYPE06`（178 筆）。除 A、B、C 外，設計 D 為 C 再加兩個只含招領中物品的部分索引：`idx_item_claiming_building`（`ITEM(found_building_id, record_time DESC, item_id DESC)`）與 `idx_item_claiming_type`（`ITEM(type_id, record_time DESC, item_id DESC)`），各 2.8 MB。結果如 @tab:perf-bt。

#figure(
  kind: table,
  caption: [依地點、依類別搜尋的執行時間（毫秒，中位數）],
  rtable((
    header: ("查詢", "A：無索引", "B：組合", "C：部分", "D：C + 專用索引"),
    rows: (
      ("各建築物招領數（`GROUP BY`）", "85.2", "62.7", "54.5", "6.0"),
      ("各類別招領數（`GROUP BY`）", "82.8", "61.4", "54.2", "5.9"),
      ("建築物列表：熱門 `BD014`", "99.1", "1.1", "0.9", "0.8"),
      ("建築物列表：冷門 `BD612`", "78.9", "57.1", "49.5", "0.6"),
      ("類別列表：熱門 `TYPE12`", "100.1", "1.2", "1.1", "0.9"),
      ("類別列表：冷門 `TYPE06`", "85.1", "26.4", "23.5", "0.8"),
    ),
  ), mono-body: false),
) <tab:perf-bt>

熱門項目的招領中物品很多，沿著「全部招領中物品依時間」的索引由新到舊讀就能很快湊滿 20 筆，所以 B、C 就夠快（約 1 毫秒）；冷門項目符合的物品很少，B、C 必須讀過大部分招領中的物品才能確定沒有更多（24 到 57 毫秒），需要專用索引直接定位（約 0.7 毫秒）。各地點、各類別的招領數需要掃描所有招領中的物品，D 的索引內含分組欄位，我們推測資料庫只需讀這個小索引、不讀資料表（Index Only Scan），降到約 6 毫秒，快約 14 倍。分頁的總筆數（`LIMIT 1001`）趨勢相同（熱門項目約 50 毫秒降到 0.3 毫秒，冷門項目約 85 到 93 毫秒降到 0.1 到 0.2 毫秒）。

=== 結果
在 100 萬筆資料上，搜尋指令從約 1,150 毫秒降到約 12 毫秒，約快 100 倍，但必須同時改寫指令並建立索引，只做其中一項都沒有效果。有效的索引中保留索引 C；並於依地點、依類別的頁面再加兩個專用的部分索引 D，冷門項目與各地點、各類別的招領數也能降到數毫秒。限制是測試資料由原始物品複製產生，關鍵字的命中數比真實資料集中，且測量都在資料已進快取的狀態。最終建立的索引如下：

#code("indexes.sql")
另外參考 `docs/index-proposal.md`，以相同方式測試其他功能的查詢，並建立有明顯效果的索引：管理者系統紀錄的六個排序欄位（物品狀態更新、領回、訂單建立、取貨、追蹤、通知）、會員的領回與訂單紀錄，以及販售場次的物品與訂單。資料量小或沒有改善的建議則不建立。

