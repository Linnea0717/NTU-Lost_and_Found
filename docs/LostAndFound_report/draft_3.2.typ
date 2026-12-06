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

本節列出重要功能的指令。前五個是 Member 與 Authority 最常使用的功能。前四個以一件物品的流程為例：會員搜尋不到遺失的水壺而建立追蹤，總圖一樓服務台（`USER0049`）登錄拾獲的保溫瓶後，系統每天比對追蹤條件並通知該會員，會員再到服務台以認領碼領回；第五個為逾期物品販售時的搶購預約。後端以 psycopg 3 執行參數化 SQL，以下的指令為了閱讀方便把參數值直接代入。

=== Member：搜尋遺失物

訪客與會員可以依關鍵字、類別、顏色、拾獲建築物、樓層、拾獲日期與物品狀態搜尋遺失物。以下為搜尋關鍵字「保溫」、黑色、招領中物品的指令（欄位清單有節錄），執行結果如 @tab:search-result。

#code("search_items.sql")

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

會員可以設定物品類別、拾獲建築物、關鍵字、顏色與追蹤天數建立失物追蹤。以下為會員 `USER1001` 追蹤「在總圖書館拾獲的黑色水壺、水杯」30 天的指令。

#code("create_track.sql")

=== Authority：登錄拾獲物品

Authority 填寫物品名稱、類別、顏色、描述、拾獲時間、拾獲建築物、樓層與拾獲地點說明，登錄保管的拾獲物品，以下為總圖一樓服務台（`USER0049`）登錄在總圖書館三樓拾獲的黑色保溫瓶的指令。

#code("create_item.sql")

=== Authority：登記領回

Authority 負責填寫領回者的姓名、電話、學號或身分證末四碼與領回時間登記領回，會員出示認領碼時另連結到會員帳號。以下為會員 `USER1001` 出示認領碼領回保溫瓶 `ITEM1700470` 的指令。

#code("reclaim_item.sql")

=== Member：搶購預約

會員可以在進行中的販售場次選擇商品預約購買。以下為會員 `USER1001` 預約場次 `SESSION49001` 中行動電源 `ITEM1201291` 的指令。

#code("reserve_transaction.sql")
