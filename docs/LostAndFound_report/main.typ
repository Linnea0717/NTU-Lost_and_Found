#import "typst 模板/homework.typ": *
#import "typst 模板/erd.typ": *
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
#codly(inset: (x: 0.12em, top: 0.06em, bottom: 0.18em), display-icon: false, zebra-fill: none, stroke: 0.5pt + luma(215))
// 程式碼太長自動換行時，續行縮排、只算一行
#show raw.where(block: true): it => { show raw.line: l => par(hanging-indent: 4em, spacing: 0pt, l); it }
#set list(indent: 0.6em)
#set enum(indent: 0.6em)

// 圖的統一樣式
#let er = erd.with(font: diag-font, text-size: 10pt, cell-size: (2.5em, 2.1em), spacing: (1.4em, 2em), attr-radius: (1.25, 0.75))
#let wide(body) = pad(x: -0.25in, body)
#let sdiagram = schema.with(font: diag-font, text-size: 7.5pt, lane: 7pt, lane-step: 2.2pt, row-gap: 2pt)

// 資料字典表格（Column Name / Meaning / Data Type / Key / Constraint / Domain）
#show figure.where(kind: table): set block(breakable: true)
#let dictionary-table(rows, references: ()) = {
  let reference-rows = ()

  if references.len() > 0 {
    for i in range(0, references.len(), step: 3) {
      reference-rows += (
        table.cell(colspan: 3)[#(references.at(i))],
        [#(references.at(i + 1))],
        [#(references.at(i + 2))],
        [],
      )
    }
  }

  let reference-content = ()

  if references.len() > 0 {
    reference-content = (
      table.hline(stroke: 0.5pt),
      table.cell(colspan: 3)[*Referential Triggers*],
      [*On Delete*],
      [*On Update*],
      [],
      table.hline(stroke: 0.5pt),
      ..reference-rows,
    )
  }

  set text(size: 8.5pt)
  set par(justify: false, first-line-indent: 0em, leading: 0.55em)
  table(
    columns: (1.35fr, 1.2fr, 1.05fr, 1.6fr, 1.45fr, 1.35fr),
    align: (left, left, left, left, left, left),
    inset: (x: 4pt, y: 2.5pt),
    stroke: none,

    table.hline(stroke: 0.5pt),

    table.header(
      repeat: true,
      [*Column Name*],
      [*Meaning*],
      [*Data Type*],
      [*Key*],
      [*Constraint*],
      [*Domain*],
    ),

    table.hline(stroke: 0.5pt),

    ..rows,
    ..reference-content,

    table.hline(stroke: 0.5pt),
  )
}

// 標題頁

#align(center)[
  #text(size: 16pt, weight: "bold")[資料庫管理（115-1）期末專案報告]
  #v(6pt)
  #text(size: 14pt, weight: "bold")[NTU Lost & Found：臺大整合式失物招領平台]
  #v(8pt)
  第一組：B13705032 方婷　B13705033 劉羿岑　B13705034 簡立佩　B13902058 李贊韻
  #v(2pt)
  GitHub 專案連結：#text(fill: red)[https://github.com/Linnea0717/NTU-Lost_and_Found.git]
  #v(2pt)
  展示影片 YouTube 連結：#text(fill: red)[https://youtu.be/mV8pSx5XiPk]
]
#v(6pt)

= 系統分析

「臺大資管 XXX 同學！你的學生證在 XXX，幫你放在 XXX 喔～（附上一張碼掉頭貼的學生證照片）」相信大家一定都曾在 Facebook 交流版、Threads 等社群平台上看過類似的拾獲學生證貼文。除此之外，組員也有經常將水壺遺忘在飲水機上、把雨傘忘在某間教室外等經驗。遺失物品可說是大學校園生活中十分常見的情況。

然而，以臺灣大學為例，目前校園內的失物招領資訊分散於總圖書館、駐警隊及其他校內單位，各單位分別管理拾獲物品並公告相關資訊。當學生遺失物品時，可能需要逐一查詢不同單位的網站、回到可能遺失的地點尋找，或是在社群平台上搜尋相關貼文。由於缺乏統一的資訊整合平台，失主必須花費額外的時間與精力蒐集資訊，也可能因為未能及時發現拾獲公告，而錯過認領物品的機會。

為了解決上述問題，本專案計畫開發*NTU Lost & Found：臺大整合式失物招領平台*，將各官方機構登記的拾獲物品集中於同一平台，讓使用者能依照物品特徵、時間及地點等條件進行查詢。此外，系統提供失物追蹤功能，定期比對新登記的物品，並透過電子郵件通知符合條件的使用者。

除了失物查詢與認領，本系統也提供逾期物品管理及販售功能。系統會依照物品類別的認領期限與處理規則，自動判斷物品應進入販售或丟棄流程。符合販售條件的物品可由官方機構設定固定價格及販售場次，開放使用者於指定時間預約購買，以改善長期無人認領物品的問題。

本系統主要分為三種帳號角色：一般使用者（Member）、官方機構（Authority）及系統管理者（Admin）。所有人皆可註冊成為一般使用者，不限臺大教職員生；未登入者也能瀏覽公開資訊。官方機構負責拾獲物品的登錄、認領確認及逾期物品處理，系統管理者則負責帳號權限與平台維護。各角色的詳細功能將於下節說明。

== 系統功能

=== 關於失物招領的相關設定

+ 每筆拾獲物品皆具有獨立編號，並記錄物品名稱、類別、顏色、拾獲時間、登記時間、拾獲建築物、樓層、詳細地點描述、外觀描述、負責官方機構及目前狀態等資訊。其中，拾獲時間代表物品實際被拾獲的時間，登記時間則代表物品送達管理人員並完成登記的時間。

+ 所有拾獲物品皆由總圖書館、駐警隊、保健中心及行政大樓等官方機構統一登錄與管理，一般使用者無法自行刊登物品。每件物品皆由一個官方機構負責保管，且不會在不同保管單位之間轉移。

+ 系統中的官方機構以管理帳號表示，每個 Authority 帳號只能隸屬於一個建築物，但同一建築物可以有多個 Authority 帳號，例如總圖書館一樓服務台與行政處可以分別擁有獨立帳號。

+ 每個物品類別皆設定認領期限及逾期處理方式。當物品超過認領期限且未被領回時，系統會根據所屬類別的規則，安排物品進入販售或丟棄流程。對於可販售的類別，另設定保存天數：認領期限結束後，物品最多再保留這段期間以安排販售，之後才進入丟棄流程。「其他」類的物品性質差異大，逾期後由保管單位逐件決定安排販售或直接處分。


+ 系統會記錄每件物品的目前狀態及歷次狀態變更，涵蓋招領、認領、逾期處理、販售及丟棄等階段，以便官方機構追蹤物品的處理進度。各項物品狀態及其意義將於系統設計章節中詳細說明。

+ 認領物品須親自前往負責保管的官方機構，由管理人員現場核對身分及物品所有權。

+ 當物品完成認領、販售或丟棄後，即視為完成最終處理。系統不會因為後續修改物品類別規則，而覆寫這些已完成的結果。若規則變更影響尚未完成處理的物品，系統則須重新判斷其適用的處理流程。

=== 關於逾期物品販售的相關設定

+ 對於超過認領期限且符合販售條件的物品，系統提供定時販售功能。官方機構可以建立販售場次，設定場次開始與結束時間，並將符合條件的物品加入場次。

+ 每件物品在特定販售場次中具有獨立的刊登資訊，包括展示名稱、商品照片及固定售價。同一件物品可以安排於不同販售場次，且各場次的刊登資訊與價格可以不同，但同一時間不得被重複有效預約。

+ 販售物品的價格由負責管理的官方機構決定，使用者依照固定價格預約購買。每個販售場次由建立該場次的 Authority 帳號獨立管理，即使其他 Authority 帳號屬於同一建築物，也不能管理該帳號的販售場次。

+ 系統採用定時開放、先搶先得的購買機制：場次開始之前使用者只能瀏覽商品資訊，無法預約。販售場次開始後，使用者可預約尚未被保留的物品、官方機構不得再新增物品，也不得修改該場次既有商品的任何刊登資訊。

+ 當使用者成功預約某件物品時，系統會建立一筆待付款交易紀錄，並立即保留該物品，使其他使用者無法再次預約，同時將該物品從其他販售場次中隱藏，避免重複購買。

+ 使用者須於預約成立後 7 天內完成付款，由負責的 Authority 確認並登記付款成功。物品實際完成取貨時，系統另記錄取貨時間。若交易完成，物品狀態更新為「已售出」；若使用者取消預約，交易更新為「已取消」，超過付款期限則更新為「已逾期」，並由系統重新判斷物品是否可以繼續販售。

+ 販售場次結束不影響已成立且仍有效的預約，使用者仍可在交易期限內完成付款及取貨。對於未售出的物品，系統會根據其他有效販售安排及最長保存期限，決定是否重新安排販售或進入丟棄流程。

+ 若物品類別規定逾期後應做非販售的處分，或可販售物品已達最長保存期限且沒有有效交易，系統會將其更新為「待處分」，由官方機構實際完成處分後再登記為「已處分」。若物品已有有效待付款交易，則允許該交易依原期限繼續處理；交易失敗後再依保存期限決定後續處理方式。

=== 給 Member 的功能

在本系統中，一般使用者可以執行以下功能：

+ *帳號註冊與登入：* 所有人皆可自行註冊帳號並登入，須登入才能使用失物追蹤與逾期物品預約購買功能。

+ *查詢拾獲物品：* 使用者可以瀏覽各官方機構登記的拾獲物品，並依照物品名稱、類別、顏色、拾獲日期及建築物等條件進行篩選，查看物品詳細資訊、目前狀態及負責管理的官方機構。

+ *追蹤遺失物品：* 使用者可以建立多筆個人的遺失物品追蹤條件，設定物品類別、拾獲建築物、關鍵字、顏色及追蹤期限等資訊。物品類別及建築物可以不指定，代表不限制該條件，也可以複選，例如錢包裡有證件時，可同時勾選錢包與證件類別；建築物的「其他」只涵蓋清單以外的地點，不限地點則不勾選。使用者可以手動暫停追蹤；追蹤期限的計算方式與認領期限相同（見 @subsection:schema），追蹤狀態包含有效（active）、暫停（paused）、到期（expired）及已找到（found）。

+ *接收失物提醒信件：* 系統每天 18:00 自動檢查有效的追蹤條件，依照物品登記時間，找出新登記且符合物品類別、建築物、關鍵字及顏色等條件的拾獲物品。若有符合條件的物品，系統會將同一追蹤條件下的所有符合物品整合為一封電子郵件寄送給使用者，並記錄通知紀錄，避免同一追蹤條件重複通知相同物品。

+ *現場認領物品：* 會員可在「個人資料」頁面產生一次性的認領碼（10 分鐘內有效），於臨櫃認領時出示；官方機構輸入認領碼後，系統即將這筆領回紀錄連結到該會員帳號，並將該會員符合領回物品特徵（如類別、顏色等）的失物追蹤更新為已找到（found）。認領碼只用來連結帳號，並非認領的條件，沒有帳號或未出示認領碼者仍可照常認領；未出示認領碼的會員也可以自行將追蹤標記為已找到。

+ *預約購買與查看交易：* 使用者可以瀏覽販售場次及商品，於場次開始後先搶先得地預約，並查看自己的交易狀態（待付款、已完成、已取消或已逾期）及付款期限。

=== 給 Authority 的功能

在本系統中，Authority 為官方機構的管理帳號，代表總圖書館、駐警隊、保健中心及行政大樓等校內單位，可以執行以下功能：

+ *登錄與管理拾獲物品：* 官方機構可以新增拾獲物品，登錄 1.1.1 所列資訊，並記錄負責管理的 Authority 帳號、物品目前狀態及狀態更新時間。初次登記時狀態為「招領中」，後續則依認領、逾期、販售或丟棄流程更新。

+ *確認認領與登錄領回紀錄：* 核對認領者的身分及物品特徵後，登錄認領者資料及認領時間，並將物品狀態更新為「已領回」；若認領者出示會員的認領碼，一併輸入以連結其帳號。

+ *管理逾期未領物品：* 管理介面分別列出可安排上架販售及待處分的逾期物品；「其他」類的逾期物品由官方機構逐件選擇安排販售或不販售（直接轉為待處分）。實際處分物品後，官方機構將狀態由「待處分」更新為「已處分」。

+ *設定與管理販售場次：* 建立自己負責的販售場次，並在場次開始前加入物品、設定展示名稱、商品照片及固定售價。

+ *管理預約與販售交易：* 查詢所屬場次的預約及交易紀錄，確認付款後登記交易完成，並在使用者實際取貨後記錄取貨時間。

+ *處理取消與逾期交易：* 使用者取消預約時，交易狀態更新為「已取消」；超過 7 天付款期限時，由系統更新為「已逾期」。若原販售場次尚未結束且物品仍符合販售條件，則可以恢復原本的刊登；若場次已結束，則須根據其他有效販售安排及保存期限，重新判斷是否可以繼續販售或應進入丟棄流程。

+ *查詢物品狀態與處理紀錄：* 官方機構可以查看所管理物品的目前狀態及歷次狀態變更，追蹤物品從登記、認領、逾期、販售到最終處理的過程，以利後續管理及查核。

=== 給 Admin 的功能

在本系統中，Admin 為平台管理者，可以執行以下功能：

+ *系統維護：* 負責網站、資料庫及通知排程的日常維護，確保平台正常運作並處理系統故障。

+ *帳號與權限管理：* 系統中的所有帳號統一管理，並區分 Admin、Authority 及 Member。Admin 負責管理使用者帳號及角色權限，維護官方帳號與所屬建築物的對應關係，並處理帳號或權限相關問題。

+ *系統規則與資料維護：* 維護系統所需的基礎資料與相關設定，包括建築物、物品類別、認領期限及逾期處理規則等。

+ *異常事件與資料完整性管理：* 查詢系統活動及操作紀錄，處理異常登錄、狀態變更、認領及交易問題，並確保資料關聯正確，避免重複預約或通知等情況。

= 系統設計

== ER Diagram

本系統的 ER model 共有 13 個 entity，如@f-er 所示。

#figure(
  wide(erd.with(font: diag-font, text-size: 8.5pt, cell-size: (2.3em, 2.0em), spacing: (1.4em, 1.4em))(
    // ---- 左：失物追蹤 ----
    entity((0, 3), [member_track], name: <mt>, attrs: (attribute((-0.6, 1.9), [track_id], key: true), attribute((-1, 2.5), [keyword], multi: true), attribute((-1, 3.3), [color], multi: true), attribute((-0.9, 4), [created_at]), attribute((0, 1.5), [expires_at]), attribute((-0.6, 4.6), [status]))),
    // ---- 中：種類、通知、建築、使用者 ----
    weak-entity((4, -2.5), [sell_rule], name: <sr>, attrs: (attribute((6.0, -2.5), [max_preserve_days]),)),
    entity((4, 0.5), [type], name: <ty>, attrs: (attribute((5.6, -0.4), [type_id], key: true), attribute((5.9, 0.2), [name]), attribute((2.5, 0.0), [max_claim_days]), attribute((2.5, -0.6), [overdue_action]))),
    entity((4, 3), [notification], name: <nt>, attrs: (attribute((4, 2.0), [notification_id], key: true), attribute((4, 3.95), [notify_date]))),
    entity((4, 4.8), [building], name: <bd>, attrs: (attribute((2.8, 5), [building_id], key: true), attribute((3, 5.6), [name]), attribute((5, 5), [department]))),
    entity((4, 7), [authority], name: <au>),
    entity((4, 11), [user], name: <us>, attrs: (
      attribute((3.4, 10.3), [user_id], key: true), attribute((2.7, 10.5), [user_name]), attribute((2.7, 11.5), [passwd]),
      attribute((3.0, 12.1), [phone_number]), attribute((3.9, 12.5), [email]), attribute((4.8, 10.3), [role]), attribute((5.4, 11.4), [status]),
    )),
    // ---- 右：物品、狀態、領回 ----
    entity((8, 3.5), [item], name: <it>, attrs: (
      attribute((10.9, 0.0), [item_id], key: true), attribute((10.9, 0.55), [name]), attribute((10.9, 1.1), [color], multi: true), attribute((10.9, 1.65), [description]), attribute((10.9, 2.2), [found_time]), attribute((10.9, 2.75), [record_time]), attribute((10.9, 3.3), [found_floor]), attribute((10.9, 3.85), [location_description]), attribute((10.9, 4.4), [current_status]),
    )),
    weak-entity((8, -1.5), [item_status], name: <st>, attrs: (attribute((6.1, -1.5), [last_update_time], partial-key: true), attribute((9.9, -1.5), [status]))),
    weak-entity((10.6, 6.6), [item_reclaimed], name: <rc>, attrs: (attribute((11.5, 5.3), [claimant_student_id]), attribute((11.7, 6), [claimant_name]), attribute((11.8, 6.7), [claimant_phone_number]), attribute((11.5, 7.5), [claimant_id_last4]), attribute((9.5, 7.7), [reclaimed_time]))),
    // ---- 下：搶購 ----
    weak-entity((8, 11), [selling_item], name: <si>, attrs: (attribute((9.6, 11.9), [selling_name]), attribute((9.9, 11.35), [photo_url]), attribute((9.6, 10.8), [price]))),
    entity((6.1, 8), [selling_session], name: <ss>, attrs: (attribute((5.6, 7), [session_id], key: true), attribute((6.1, 6.5), [start_time]), attribute((6.6, 7), [end_time]))),

    id_rel_ship([has_rule], name: <hr>),
    part(<ty>, <hr>, card: "1"), part(<sr>, <hr>, card: "1", total: true),
    rel_ship([of_type], name: <ot>),
    part(<it>, <ot>, card: "N", total: true), part(<ty>, <ot>, card: "1"),
    rel_ship([about], name: <ab>),
    part(<nt>, <ab>, card: "N", total: true), part(<it>, <ab>, card: "1"),
    rel_ship([found_in], name: <fi>),
    part(<it>, <fi>, card: "N", total: true), part(<bd>, <fi>, card: "1"),
    rel_ship([kept_by], name: <kb>),
    part(<it>, <kb>, card: "N", total: true), part(<au>, <kb>, card: "1"),
    id_rel_ship([status_log], name: <sl>),
    part(<it>, <sl>, card: "1", total: true), part(<st>, <sl>, card: "N", total: true),
    id_rel_ship([reclaimed_as], name: <ra>),
    part(<it>, <ra>, card: "1"), part(<rc>, <ra>, card: "1", total: true),
    rel_ship([has], name: <in>),
    part(<au>, <in>, card: "N", total: true), part(<bd>, <in>, card: "1"),
    rel_ship((10.6, 9.4), [claimed_by], name: <cb>),
    part(<rc>, <cb>, card: "N"), part(<us>, <cb>, card: "1", card-pos: 25%),
    rel_ship([Is_A], name: <ia>),
    part(<us>, <ia>, card: "1"), part(<au>, <ia>, card: "1", total: true),
    rel_ship([track_type], name: <tt>),
    part(<mt>, <tt>, card: "N"), part(<ty>, <tt>, card: "N"),
    rel_ship([for_track], name: <ft>),
    part(<nt>, <ft>, card: "N", total: true), part(<mt>, <ft>, card: "1"),
    rel_ship([track_building], name: <tb>),
    part(<mt>, <tb>, card: "N"), part(<bd>, <tb>, card: "N"),
    rel_ship((0, 11), [tracks], name: <tr>),
    part(<us>, <tr>, card: "1"), part(<mt>, <tr>, card: "N", total: true),
    id_rel_ship([listed_as], name: <la>),
    part(<it>, <la>, card: "1"), part(<si>, <la>, card: "N", total: true),
    id_rel_ship([sells], name: <is>),
    part(<ss>, <is>, card: "1"), part(<si>, <is>, card: "N", total: true),
    entity((6, 13.3), [sales], name: <sa>, attrs: (
      attribute((5.0, 14.1), [sale_id], key: true), attribute((6.0, 14.3), [order_time]), attribute((7.0, 14.1), [pickup_time]), attribute((7.3, 13.4), [status]),
    )),
    rel_ship((5.0, 12.4), [reserves], name: <rv>),
    part(<us>, <rv>, card: "1"), part(<sa>, <rv>, card: "N", total: true),
    rel_ship((7.1, 12.3), [for_listing], name: <fl>),
    part(<si>, <fl>, card: "1"), part(<sa>, <fl>, card: "N", total: true),
    rel_ship([hosts], name: <ho>),
    part(<au>, <ho>, card: "1"), part(<ss>, <ho>, card: "N", total: true),
  )),
  caption: [ER diagram],
) <f-er>

@f-er 的設計重點如下：

- *使用者*：一般會員、官方機構與系統管理員都是 `USER`，以 `role` 區分。帳號採軟刪除（soft delete）設計：以 `status` 標記帳號為有效或已刪除，使用者刪除帳號時僅更新狀態、不實際刪除資料列，交易等歷史紀錄因此不會遺失。
- *官方機構（Authority）*：官方機構是 `User` 的 subtype，繼承使用者的基本資料。每間官方機構只屬於一棟建築物，而一棟建築物可以有多間官方機構，因此 `AUTHORITY` 與 `BUILDING` 形成一對多關係。每件物品由一間官方機構保管，透過 `KEPT_BY` 關係連接 `ITEM` 與 `AUTHORITY`。官方機構在 `IS_A` 與 `HAS` 中皆為 total participation。
- *物品*：每件物品一定屬於一個種類（`OF_TYPE`）、在某棟建築被拾獲（`FOUND_IN`），並由一個官方機構保管（`KEPT_BY`），三者都是全部參與。
- *狀態紀錄*：物品的每次狀態變更記錄在 weak entity `ITEM_STATUS`，以更新時間 `last_update_time` 作為 partial key。每件物品登記時就有第一筆「招領中」，因此 `ITEM` 是 total participation。`ITEM` 上的 `current_status` 是最新一筆狀態，為了查詢效率而保留。
- *販售規則*：只有能販售的種類才有販售規則，因此設計成依附在 `TYPE` 的 weak entity `SELL_RULE`，兩者一對一。
- *領回*：領回紀錄 `ITEM_RECLAIMED` 依附在物品上，一件物品最多被領回一次，記錄領取人的學號（非學生可為空）、姓名、電話與證件末四碼。領取人若是會員且臨櫃出示認領碼，領回紀錄會透過 `CLAIMED_BY` 連到該會員的 `USER`；沒有帳號或未出示認領碼者不連結，因此兩邊都是 partial participation，一位會員可以有多筆領回紀錄。我們不以電話比對帳號，因為電話未經驗證、會員可以自行修改，若改成他人的電話，就能看到對方的找回紀錄或讓對方的追蹤被結束。
- *失物追蹤*：會員可以建立多筆追蹤（`TRACKS`）。追蹤條件中的種類與建築都可以複選，因此 `MEMBER_TRACK` 分別與 `TYPE`、`BUILDING` 透過 `TRACK_TYPE`、`TRACK_BUILDING` 形成多對多關係，沒有指定代表不限種類或建築。種類與建築都可以不指定，因此 `MEMBER_TRACK` 在 `TRACK_TYPE` 與 `TRACK_BUILDING` 中是 partial participation。符合條件的新物品會產生通知 `NOTIFICATION`，每筆通知連到一筆追蹤與一件物品。一筆追蹤可以設定多個關鍵字與多個顏色，因此 `keyword` 與 `color` 是多值屬性；追蹤天數由會員自行設定，`expires_at` 記錄到期時間。
- *搶購*：官方機構以 `HOSTS` 建立搶購場次 `SELLING_SESSION`。上架品 `SELLING_ITEM` 同時依附在物品與場次上，由兩者的 primary key 共同識別。一件物品若在某場次沒有賣出，可以在其他場次再次上架，因此 `ITEM` 與 `SELLING_ITEM` 是一對多。會員預約購買上架品時會產生一筆交易 `SALE`，以 `sale_id` 識別，記錄下單時間、取貨時間與交易狀態。預約可能被取消或逾期，之後同一件上架品可以再被預約，因此一件上架品可以有多筆交易，`SALE` 設計成獨立的 entity，分別以 `RESERVES` 連到預約的會員、以 `FOR_LISTING` 連到對應的上架品，兩者都是一對多。

== Relational Database Schema Diagram <subsection:schema>

由上節 ER Diagram 經過轉換後，形成由十九個關聯所組成的關聯式資料庫綱要，如 @fig:all-schema 所示。以下說明各關聯的用途、主要的主鍵與外鍵設計，以及系統的重要業務規則。

#figure(
  align(center)[
    #include "./data_schema/all.typ"
  ],
  caption: [「NTU Lost & found」的 Relational Database Schema Diagram],
) <fig:all-schema>

`Users` 用來儲存使用者的基本資料，包括使用者 ID、名稱、密碼雜湊值、電話號碼、電子郵件、角色及帳號狀態。由於 `USER` 是 PostgreSQL 的保留字，此關聯在資料庫中命名為 `users`，以免每次查詢都必須加上引號。如上節所述，帳號採軟刪除，系統僅將 `status` 更新為 `deleted`，不實際執行 `DELETE`。

`Authorities` 用來記錄遺失物管理單位使用者及其所處的建築物。

`Building` 用來儲存建築物的 ID、名稱及所屬學院或類別（`department`，例如「工學院」「宿舍」「其他」），其中 `BD000`「其他」代表校外或未列在建築物清單中的地點。

`Type` 用來儲存物品類型及其處理規則，包括類型名稱、最長招領期限及逾期處理方式。`Sell_rule` 則用來記錄各物品類型適用的販售及棄置規則。`Type` 的 `overdue_action` 可能值為 `sell`（販售）、`pending`（由保管單位逐件決定販售或處分，用於「其他」類）、`discard`（丟棄）、`donate`（捐贈）、`return_to_bank`（交還發卡銀行）及 `send_to_police`（送交警察機關）；`sell` 與 `pending` 類別逾期後進入 `overdue_pending`，其餘進入 `waiting_disposal`。認領期限從物品登記日的隔天開始計算 `max_claim_days` 天，到期時間為期滿隔日的 00:00，例如 11 月 24 日登記、認領期限 30 天的物品，於 12 月 25 日 00:00 逾期。系統於每日 00:00 統一將當日逾期的物品轉為逾期狀態，保管單位每天上班時看到的是一份固定的逾期清單，不會在上班時間陸續冒出新的逾期物品。目前，`Sell_rule` 僅包含 `max_preserve_days`，代表認領期限結束後，物品還可以保留、安排販售的天數，保存期限即為認領期限再加上 `max_preserve_days` 天，例如認領期限 180 天、保存 60 天的衣物，約在登記後 240 天到期。為避免物品因未能順利售出而長期存放，造成保管單位的管理負擔，保存期限到期時仍未售出、也沒有有效交易的物品，系統將把此物品的狀態改為待處分（`waiting_disposal`）。`pending` 類別的物品則由保管單位在保存期限前逐件決定安排販售，或直接改為待處分。

`Item` 是失物招領管理的核心關聯，用來記錄物品名稱、類型、描述、拾獲時間、登記時間、拾獲建築物、樓層、位置描述、負責保管的 Authority，以及目前狀態。

`Color` 用來維護系統提供的顏色選項，以唯一的 `color_name` 儲存顯示名稱。物品與顏色為多對多關係，因此以 `ITEM_COLORS` 關聯記錄物品的顏色。

`Item_Status` 用來記錄物品的狀態變更歷史，包括物品 ID、狀態更新時間及當時的物品狀態。`status` 用來記錄物品在不同處理階段的狀態，其可能值及意義如下：
#set list(indent: 4em, body-indent: 0.5em)
- `claiming`：認領期限內（從登記日的隔天起算），等待失主認領。
- `reclaimed`：已被認領（終止）。
- `overdue_pending`：已逾期且類別規則為販售或由保管單位決定，等待官方確認上架資訊或改為處分。
- `pending_sale`：已設定上架資訊，等待販售場次開始。
- `selling`：販售場次進行中。
- `pending_payment`：已有購買預約，等待付款及取貨；交易取消或逾期時重新判斷販售或處分。
- `sold`：交易完成（終止）。
- `waiting_disposal`：類別逾期處理規則為販售外之處理方式，或物品未能售出，等待官方實際處分。
- `disposed`：已完成處分，例如丟棄、捐贈、交還銀行或送交警察機關（終止）。
透過此關聯，系統可以保留物品歷次狀態及其更新時間，追蹤物品從拾獲、認領、販售到最終處理的狀態變化歷程。

當物品被領回時，系統會將領回者的相關資訊及領回時間儲存在 `Item_reclaimed`。每件物品至多對應一筆領回紀錄，並將領回資訊與一般物品資料分開管理。領回者若以認領碼證明自己是會員，`claimant_user_id` 記錄其使用者 ID，否則為空值。領回紀錄必須永久保留，與帳號的連結只是輔助資訊，因此若帳號被刪除，此欄位設為空值（`ON DELETE SET NULL`）；由於帳號採軟刪除，實務上不會觸發。

`Member_track` 儲存使用者設定的物品追蹤條件，包括追蹤 ID、使用者 ID、建立時間、到期時間及追蹤狀態。每筆追蹤條件必定屬於一位使用者；若使用者資料列真的被移除，其追蹤條件也會一併刪除（ON DELETE CASCADE），避免留下沒有主人的追蹤。由於一筆追蹤條件可能包含多個物品類別、建築物、關鍵字及顏色，因此將這四項分別拆分為 `TRACK_ITEM_TYPES`、`TRACK_ITEM_BUILDINGS`、`TRACK_ITEM_KEYWORDS` 及 `TRACK_ITEM_COLORS` 四個關聯。

`TRACK_ITEM_TYPES` 記錄一筆追蹤條件所涵蓋的物品類別；`TRACK_ITEM_BUILDINGS` 記錄涵蓋的建築物；`TRACK_ITEM_KEYWORDS` 記錄追蹤關鍵字；`TRACK_ITEM_COLORS` 則記錄追蹤顏色。當追蹤條件未設定特定物品類別、建築物、關鍵字或顏色時，對應的子關聯不會有該筆 `track_id` 的資料，代表該項條件不受限制。

`Notification` 用來記錄系統產生的物品通知，包括通知 ID、追蹤 ID、物品 ID 及通知日期。透過這兩個 `track_id` 和 `item_id`，系統可以記錄每筆通知所對應的追蹤及符合條件的物品。此外，`(track_id, item_id)` 上設有 UNIQUE 限制，確保同一追蹤條件不會重複通知相同物品。

`Selling_session` 用來記錄販售場次，包括場次 ID、負責該場次的 Authority，以及場次的開始與結束時間。其中 `authority_id` 用以識別負責管理該場次的 Authority。

`Selling_Item` 用來記錄物品在特定販售場次中的刊登資訊，包括販售名稱、圖片 URL 及價格。此關聯以 `(item_id, session_id)` 作為複合主鍵，可確保同一件物品在同一場次中至多具有一筆刊登紀錄，同時允許同一件物品在不同場次中具有不同的刊登資訊。

`Sales` 用來記錄交易資訊，包括交易 ID、物品 ID、場次 ID、買家 ID、下單時間、取貨時間及交易狀態。其中 `(item_id, session_id)` 共同參考 `Selling_Item` 的複合主鍵，以確保每筆交易所對應的物品確實刊登於指定場次。`buyer_user_id` 設為 NOT NULL，並以 ON DELETE RESTRICT 保護交易紀錄，確保每筆交易都找得到買家。

=== Reference 設計與 Delete 設計

所有外鍵都設為 `ON UPDATE CASCADE`，刪除則依資料的性質採用不同的規則：

- *不實際刪除*：帳號採軟刪除，使用者刪除帳號時只把 `status` 改為 `deleted`，資料列仍然存在，參考它的交易、追蹤與領回紀錄都不受影響。物品則不提供刪除功能，處理完畢後停在 `reclaimed`、`sold` 或 `disposed` 等終止狀態，作為歷史紀錄保留。
- *RESTRICT*：被其他紀錄參考的基礎資料與歷史紀錄設為 `ON DELETE RESTRICT`，只要還有資料參考就拒絕刪除。例如類別、顏色、建築物與保管單位被物品或場次使用時不能刪除，物品有領回紀錄、上架品或帳號有交易時也不能刪除。即使有人直接在資料庫中下 `DELETE`，也不會連帶刪除物品、領回或交易紀錄，必須先處理參考它的資料。
- *SET NULL*：領回紀錄必須永久保留，與會員帳號的連結只是輔助資訊，因此帳號被刪除時只把 `claimant_user_id` 設為空值（`ON DELETE SET NULL`）。
- *CASCADE*：依附在主資料上的關聯離開主資料就沒有意義，因此設為 `ON DELETE CASCADE`，主資料刪除時一起刪除。例如物品的顏色、狀態歷程與上架紀錄跟著物品；追蹤條件的類別、建築物、關鍵字、顏色與通知跟著追蹤；上架紀錄跟著場次。系統中實際會發生的刪除是會員刪除追蹤，以及保管單位刪除尚未開始的場次，前者的條件與通知、後者的上架紀錄都會一併刪除。

== Data Dictionary

本系統的資料表共有 @fig:all-schema 所示的十九個，各個資料表的欄位相關資訊依序呈現在表 1 到表 19。所有時間欄位皆使用 `TIMESTAMPTZ`（帶時區的時間戳記）：資料庫伺服器以 UTC 儲存時間，前端再依使用者所在時區（臺灣為 UTC+8）顯示，避免伺服器與使用者時區不同時出現時間偏差。

長度固定的代碼（建築物 ID、物品類型 ID、學號、身分證末四碼）使用長度剛好的 `CHAR(n)`，會隨系統運作持續增加的流水號 ID 則使用 `VARCHAR(n)`。電話號碼一律只存數字，例如 `0912345678`，避免同一支電話因格式不同（如 `0912-345-678`）而被視為不同號碼。

#figure(
  kind: table,
  caption: [資料表 USERS 的欄位資訊],
  dictionary-table(
    (
      [`user_id`], [使用者 ID], [`VARCHAR(10)`], [PK], [NOT NULL], [],
      [`user_name`], [使用者名稱], [`VARCHAR(20)`], [], [NOT NULL], [],
      [`passwd`], [使用者密碼雜湊值], [`VARCHAR(255)`], [], [NOT NULL], [],
      [`phone_number`], [電話號碼], [`VARCHAR(20)`], [], [NOT NULL, UNIQUE, CHECK], [僅限數字，例如 `0912345678`],
      [`email`], [電子郵件], [`VARCHAR(254)`], [], [NOT NULL, UNIQUE], [],
      [`role`], [使用者角色], [`VARCHAR(20)`], [], [NOT NULL, CHECK], [`member`, `authority`, `admin`],
      [`status`], [帳號狀態], [`VARCHAR(10)`], [], [NOT NULL, CHECK, DEFAULT('active')], [`active`, `deleted`],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 AUTHORITIES 的欄位資訊],
  dictionary-table(
    (
      [`user_id`], [保管單位使用者 ID], [`VARCHAR(10)`], [PK, FK: `USERS(user_id)`], [NOT NULL], [],
      [`building_id`], [所在建築物 ID], [`CHAR(5)`], [FK: `BUILDING(building_id)`], [NOT NULL], [],
    ),
    references: (
      [`user_id`: `USERS(user_id)`], [CASCADE], [CASCADE],
      [`building_id`: `BUILDING(building_id)`], [RESTRICT], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 BUILDING 的欄位資訊],
  dictionary-table(
    (
      [`building_id`], [建築物 ID], [`CHAR(5)`], [PK], [NOT NULL], [],
      [`name`], [建築物名稱], [`VARCHAR(100)`], [], [NOT NULL], [],
      [`department`], [所屬學院或類別], [`VARCHAR(20)`], [], [NOT NULL], [],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 TYPE 的欄位資訊],
  dictionary-table(
    (
      [`type_id`], [物品類型 ID], [`CHAR(6)`], [PK], [NOT NULL], [],
      [`name`], [物品類型名稱], [`VARCHAR(50)`], [], [NOT NULL, UNIQUE], [],
      [`max_claim_days`], [最長招領天數], [`INT`], [], [NOT NULL], [],
      [`overdue_action`], [逾期處理方式], [`VARCHAR(20)`], [], [NOT NULL, CHECK], [`discard`, `sell`, `pending`, `donate`, `return_to_bank`, `send_to_police`],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 SELL_RULE 的欄位資訊],
  dictionary-table(
    (
      [`type_id`], [物品類型 ID], [`CHAR(6)`], [PK, FK: `TYPE(type_id)`], [NOT NULL], [],
      [`max_preserve_days`], [認領期限後的保存天數], [`INT`], [], [NOT NULL], [],
    ),
    references: (
      [`type_id`: `TYPE(type_id)`], [CASCADE], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 COLOR 的欄位資訊],
  dictionary-table(
    (
      [`color_id`], [顏色 ID], [`CHAR(7)`], [PK], [NOT NULL], [],
      [`color_name`], [顏色名稱], [`VARCHAR(50)`], [], [NOT NULL, UNIQUE], [],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 ITEM 的欄位資訊],
  dictionary-table(
    (
      [`item_id`], [物品 ID], [`VARCHAR(11)`], [PK], [NOT NULL], [],
      [`name`], [物品名稱], [`VARCHAR(100)`], [], [NOT NULL], [],
      [`type_id`], [物品類型 ID], [`CHAR(6)`], [FK: `TYPE(type_id)`], [NOT NULL], [],
      [`description`], [物品描述], [`TEXT`], [], [], [],
      [`found_time`], [拾獲時間], [`TIMESTAMPTZ`], [], [NOT NULL], [],
      [`record_time`], [登記時間], [`TIMESTAMPTZ`], [], [NOT NULL, DEFAULT(CURRENT_TIMESTAMP)], [],
      [`found_building_id`], [拾獲建築物 ID], [`CHAR(5)`], [FK: `BUILDING(building_id)`], [NOT NULL], [],
      [`found_floor`], [拾獲樓層], [`VARCHAR(20)`], [], [], [樓層文字，例如 1F、B1],
      [`location_description`], [拾獲位置描述], [`TEXT`], [], [], [],
      [`authority_id`], [保管單位使用者 ID], [`VARCHAR(10)`], [FK: `AUTHORITIES(user_id)`], [NOT NULL], [],
      [`current_status`], [目前物品狀態], [`VARCHAR(20)`], [], [NOT NULL, CHECK], [`claiming`, `reclaimed`, `overdue_pending`, `pending_sale`, `selling`, `pending_payment`, `sold`, `waiting_disposal`, `disposed`],
    ),
    references: (
      [`type_id`: `TYPE(type_id)`], [RESTRICT], [CASCADE],
      [`found_building_id`: `BUILDING(building_id)`], [RESTRICT], [CASCADE],
      [`authority_id`: `AUTHORITIES(user_id)`], [RESTRICT], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 ITEM_COLORS 的欄位資訊],
  dictionary-table(
    (
      [`item_id`], [物品 ID], [`VARCHAR(11)`], [PK, FK: `ITEM(item_id)`], [NOT NULL], [],
      [`color_id`], [顏色 ID], [`CHAR(7)`], [PK, FK: `COLOR(color_id)`], [NOT NULL], [],
    ),
    references: (
      [`item_id`: `ITEM(item_id)`], [CASCADE], [CASCADE],
      [`color_id`: `COLOR(color_id)`], [RESTRICT], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 ITEM_STATUS 的欄位資訊],
  dictionary-table(
    (
      [`item_id`], [物品 ID], [`VARCHAR(11)`], [PK, FK: `ITEM(item_id)`], [NOT NULL], [],
      [`last_update_time`], [狀態更新時間], [`TIMESTAMPTZ`], [PK], [NOT NULL], [],
      [`status`], [物品狀態], [`VARCHAR(20)`], [], [NOT NULL, CHECK], [`claiming`, `reclaimed`, `overdue_pending`, `pending_sale`, `selling`, `pending_payment`, `sold`, `waiting_disposal`, `disposed`],
    ),
    references: (
      [`item_id`: `ITEM(item_id)`], [CASCADE], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 ITEM_RECLAIMED 的欄位資訊],
  dictionary-table(
    (
      [`item_id`], [物品 ID], [`VARCHAR(11)`], [PK, FK: `ITEM(item_id)`], [NOT NULL], [],
      [`claimant_user_id`], [領回會員 ID], [`VARCHAR(10)`], [FK: `USERS(user_id)`], [], [出示認領碼的會員才有值],
      [`claimant_student_id`], [領回者學生 ID], [`CHAR(9)`], [], [], [],
      [`claimant_name`], [領回者姓名], [`VARCHAR(50)`], [], [NOT NULL], [],
      [`claimant_phone_number`], [領回者電話], [`VARCHAR(20)`], [], [NOT NULL, CHECK], [僅限數字，例如 `0912345678`],
      [`claimant_id_last4`], [領回者身分證末四碼], [`CHAR(4)`], [], [], [],
      [`reclaimed_time`], [領回時間], [`TIMESTAMPTZ`], [], [NOT NULL], [],
    ),
    references: (
      [`item_id`: `ITEM(item_id)`], [RESTRICT], [CASCADE],
      [`claimant_user_id`: `USERS(user_id)`], [SET NULL], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 SELLING_SESSION 的欄位資訊],
  dictionary-table(
    (
      [`session_id`], [販售場次 ID], [`VARCHAR(12)`], [PK], [NOT NULL], [],
      [`authority_id`], [負責保管單位 ID], [`VARCHAR(10)`], [FK: `AUTHORITIES(user_id)`], [NOT NULL], [],
      [`start_time`], [場次開始時間], [`TIMESTAMPTZ`], [], [NOT NULL], [],
      [`end_time`], [場次結束時間], [`TIMESTAMPTZ`], [], [NOT NULL, CHECK], [`end_time > start_time`],
    ),
    references: (
      [`authority_id`: `AUTHORITIES(user_id)`], [RESTRICT], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 SELLING_ITEM 的欄位資訊],
  dictionary-table(
    (
      [`item_id`], [物品 ID], [`VARCHAR(11)`], [PK, FK: `ITEM(item_id)`], [NOT NULL], [],
      [`session_id`], [販售場次 ID], [`VARCHAR(12)`], [PK, FK: `SELLING_SESSION(session_id)`], [NOT NULL], [],
      [`selling_name`], [販售顯示名稱], [`VARCHAR(100)`], [], [NOT NULL], [],
      [`photo_url`], [物品圖片 URL], [`VARCHAR(2048)`], [], [], [],
      [`price`], [販售價格], [`INT`], [], [NOT NULL], [],
    ),
    references: (
      [`item_id`: `ITEM(item_id)`], [CASCADE], [CASCADE],
      [`session_id`: `SELLING_SESSION(session_id)`], [CASCADE], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 SALES 的欄位資訊],
  dictionary-table(
    (
      [`sale_id`], [交易 ID], [`VARCHAR(10)`], [PK], [NOT NULL], [],
      [`item_id`], [物品 ID], [`VARCHAR(11)`], [FK: `SELLING_ITEM(item_id, session_id)`], [NOT NULL], [],
      [`session_id`], [販售場次 ID], [`VARCHAR(12)`], [FK: `SELLING_ITEM(item_id, session_id)`], [NOT NULL], [],
      [`buyer_user_id`], [買家使用者 ID], [`VARCHAR(10)`], [FK: `USERS(user_id)`], [NOT NULL], [],
      [`order_time`], [下單時間], [`TIMESTAMPTZ`], [], [NOT NULL, DEFAULT(CURRENT_TIMESTAMP)], [],
      [`pickup_time`], [取貨時間], [`TIMESTAMPTZ`], [], [], [],
      [`status`], [交易狀態], [`VARCHAR(20)`], [], [NOT NULL, CHECK], [`pending_payment`, `completed`, `cancelled`, `expired`],
    ),
    references: (
      [`(item_id, session_id)`: `SELLING_ITEM(item_id, session_id)`], [RESTRICT], [CASCADE],
      [`buyer_user_id`: `USERS(user_id)`], [RESTRICT], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 MEMBER_TRACK 的欄位資訊],
  dictionary-table(
    (
      [`track_id`], [追蹤 ID], [`VARCHAR(10)`], [PK], [NOT NULL], [],
      [`user_id`], [使用者 ID], [`VARCHAR(10)`], [FK: `USERS(user_id)`], [NOT NULL], [],
      [`created_at`], [建立時間], [`TIMESTAMPTZ`], [], [NOT NULL, DEFAULT(CURRENT_TIMESTAMP)], [],
      [`expires_at`], [追蹤到期時間], [`TIMESTAMPTZ`], [], [NOT NULL, CHECK], [`expires_at` > `created_at`],
      [`status`], [追蹤狀態], [`VARCHAR(20)`], [], [NOT NULL, CHECK], [`active`, `paused`, `expired`, `found`],
    ),
    references: (
      [`user_id`: `USERS(user_id)`], [CASCADE], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 TRACK_ITEM_TYPES 的欄位資訊],
  dictionary-table(
    (
      [`track_id`], [追蹤 ID], [`VARCHAR(10)`], [PK, FK: `MEMBER_TRACK(track_id)`], [NOT NULL], [],
      [`type_id`], [追蹤物品類型 ID], [`CHAR(6)`], [PK, FK: `TYPE(type_id)`], [NOT NULL], [],
    ),
    references: (
      [`track_id`: `MEMBER_TRACK(track_id)`], [CASCADE], [CASCADE],
      [`type_id`: `TYPE(type_id)`], [CASCADE], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 TRACK_ITEM_BUILDINGS 的欄位資訊],
  dictionary-table(
    (
      [`track_id`], [追蹤 ID], [`VARCHAR(10)`], [PK, FK: `MEMBER_TRACK(track_id)`], [NOT NULL], [],
      [`building_id`], [追蹤建築物 ID], [`CHAR(5)`], [PK, FK: `BUILDING(building_id)`], [NOT NULL], [],
    ),
    references: (
      [`track_id`: `MEMBER_TRACK(track_id)`], [CASCADE], [CASCADE],
      [`building_id`: `BUILDING(building_id)`], [CASCADE], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 TRACK_ITEM_KEYWORDS 的欄位資訊],
  dictionary-table(
    (
      [`track_id`], [追蹤 ID], [`VARCHAR(10)`], [PK, FK: `MEMBER_TRACK(track_id)`], [NOT NULL], [],
      [`keyword`], [追蹤關鍵字], [`VARCHAR(100)`], [PK], [NOT NULL], [],
    ),
    references: (
      [`track_id`: `MEMBER_TRACK(track_id)`], [CASCADE], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 TRACK_ITEM_COLORS 的欄位資訊],
  dictionary-table(
    (
      [`track_id`], [追蹤 ID], [`VARCHAR(10)`], [PK, FK: `MEMBER_TRACK(track_id)`], [NOT NULL], [],
      [`color_id`], [顏色 ID], [`CHAR(7)`], [PK, FK: `COLOR(color_id)`], [NOT NULL], [],
    ),
    references: (
      [`track_id`: `MEMBER_TRACK(track_id)`], [CASCADE], [CASCADE],
      [`color_id`: `COLOR(color_id)`], [CASCADE], [CASCADE],
    ),
  )
)

#figure(
  kind: table,
  caption: [資料表 NOTIFICATION 的欄位資訊],
  dictionary-table(
    (
      [`notification_id`], [通知 ID], [`VARCHAR(10)`], [PK], [NOT NULL], [],
      [`track_id`], [追蹤 ID], [`VARCHAR(10)`], [FK: `MEMBER_TRACK(track_id)`], [NOT NULL, UNIQUE (track_id, item_id)], [],
      [`item_id`], [物品 ID], [`VARCHAR(11)`], [FK: `ITEM(item_id)`], [NOT NULL, UNIQUE (track_id, item_id)], [],
      [`notify_date`], [通知日期], [`TIMESTAMPTZ`], [], [NOT NULL, DEFAULT(CURRENT_TIMESTAMP)], [],
    ),
    references: (
      [`track_id`: `MEMBER_TRACK(track_id)`], [CASCADE], [CASCADE],
      [`item_id`: `ITEM(item_id)`], [CASCADE], [CASCADE],
    ),
  )
)

== 正規化分析

設計關聯式資料庫綱要時，可以依序以第一正規式（1NF）到第四正規式（4NF）檢視綱要是否滿足正規化條件。以下各小節先說明該正規式的條件，再指出 @fig:all-schema 中的哪些設計使綱要滿足此條件；對於刻意不滿足或保留冗餘之處，也一併說明理由與因應方式。

=== 1NF

若關聯中的每個屬性都是簡單（simple）且單值（single-valued），也就是不含合成屬性（composite attribute）、多值屬性（multi-valued attribute）或重複群組（repeating group），則滿足 1NF。本系統從以下三方面處理。

首先是多值屬性。一件物品可能同時具有多種顏色，一筆追蹤條件也可以設定多個物品類別、關鍵字、顏色與建築物。若將這些值直接存放在 `ITEM` 或 `MEMBER_TRACK` 中，單一欄位就必須容納多個值。因此我們將物品顏色獨立為 `ITEM_COLORS`，並將追蹤條件中的物品類別、關鍵字、顏色與建築物分別獨立為 `TRACK_ITEM_TYPES`、`TRACK_ITEM_KEYWORDS`、`TRACK_ITEM_COLORS` 及 `TRACK_ITEM_BUILDINGS`。顏色名稱另由 `COLOR` 維護，兩個顏色關聯都以 `color_id` 參照該表；每一列只記錄一個所屬物品或追蹤及一個值，並以兩者組成複合主鍵。

其次是重複群組。一件物品在生命週期中會經歷多次狀態變更，也可能在多個販售場次上架，每次上架又可能產生多筆交易。我們並未在 `ITEM` 中設置 `status_1`、`status_2` 之類的重複欄位，而是將狀態歷程記錄在 `ITEM_STATUS`、上架資訊記錄在 `SELLING_ITEM`、交易記錄在 `SALES`，使每一次事件各自成為一列。

最後是 composite 屬性。物品的拾獲地點拆成拾獲建築物 `found_building_id`、樓層 `found_floor` 與位置描述 `location_description` 三個欄位；領回者資訊則拆成學號、姓名、電話與證件末四碼。

=== 2NF

若關聯滿足 1NF，且所有非鍵屬性（non-prime attribute）都完全功能相依（fully functional dependency）於每一個候選鍵（candidate key），則滿足 2NF。部分功能相依只可能出現在由多個屬性組成的候選鍵上，因此 `USERS`、`ITEM`、`SALES` 等候選鍵皆為單一屬性的關聯不會有這個問題，需要檢視的是具有複合候選鍵的關聯。

`SELLING_ITEM` 以 `(item_id, session_id)` 作為主鍵，其非鍵屬性 `selling_name`、`photo_url` 與 `price` 描述的是「某件物品在某個場次中的刊登內容」。一件物品在某場次未售出後，可以在其他場次以不同的名稱、照片或價格重新上架，這些屬性必須同時由物品與場次決定，而非只由任一決定。反之，只取決於物品的屬性（例如物品名稱）或只取決於場次的屬性（例如場次的開始與結束時間、負責的保管單位）都沒有放在 `SELLING_ITEM`，而是分別保留在 `ITEM` 與 `SELLING_SESSION`，避免形成 $"item_id" -> "name"$ 或 $"session_id" -> "start_time"$ 這類部分相依。

`ITEM_STATUS` 以 `(item_id, last_update_time)` 作為主鍵，唯一的非鍵屬性 `status` 表示物品在某個時間點的狀態，必須由完整的主鍵決定；物品本身的資料則不在此關聯中重複記錄。`NOTIFICATION` 除了主鍵 `notification_id`，`(track_id, item_id)` 也是候選鍵，`notify_date` 是某筆追蹤對某件物品發出通知的時間，由兩者共同決定。至於 `ITEM_COLORS` 與四個 `TRACK_ITEM_*` 關聯，所有屬性皆屬於主鍵，沒有非鍵屬性，自然滿足 2NF。

=== 3NF

若關聯滿足 2NF，且沒有任何非鍵屬性遞移相依（transitively dependent）於候選鍵，也就是不存在 $X -> Y -> A$，其中 $Y$ 不是超鍵（superkey）而 $A$ 為非鍵屬性，則滿足 3NF。

在 `ITEM` 中，招領期限與逾期處理方式取決於物品種類，因此 `max_claim_days`、`overdue_action` 存放在 `TYPE`，保存天數 `max_preserve_days` 存放在 `SELL_RULE`，`ITEM` 只保留 `type_id`。若將這些規則直接存入 `ITEM`，就會形成 $"item_id" -> "type_id" -> "max_claim_days"$，同一種類的每件物品都重複記錄相同的規則，修改規則時也必須逐筆更新。

同理，建築物的名稱存放在 `BUILDING`，`ITEM` 只以 `found_building_id` 參考。此處需要特別說明的是：`ITEM.found_building_id` 記錄的是物品的拾獲地點，與保管單位所在的建築物 `AUTHORITIES.building_id` 語意不同，因此不構成 $"item_id" -> "authority_id" -> "building_id"$ 的遞移相依。

在販售與追蹤功能中也採取相同原則。`SALES` 不記錄販售名稱與價格，而是以複合外鍵 `(item_id, session_id)` 參考 `SELLING_ITEM` 取得，避免 $"sale_id" -> ("item_id", "session_id") -> "price"$；`NOTIFICATION` 不記錄接收通知的使用者，而是由 `track_id` 經 `MEMBER_TRACK.user_id` 推得，避免 $"notification_id" -> "track_id" -> "user_id"$。

值得注意的是 `ITEM_RECLAIMED`。在領回者為學生時，`claimant_student_id` 非空，而學號可以決定姓名，因此存在 $"item_id" -> "claimant_student_id" -> "claimant_name"$ 的關聯性。因此嚴格來說，此關聯並不滿足 3NF。我們選擇不將領回者拆成獨立的關聯，原因在於此關聯記錄的是「領回當下現場登記的資料」；此取捨的代價是同一位領回者的多筆紀錄之間不保證一致，但保證資料反映記錄當下的實際資訊。同理，`claimant_user_id` 雖然連到會員帳號，紀錄中的姓名與電話仍是現場登記的資料，會員日後修改帳號資料不會改寫當時的紀錄。

=== BCNF

BCNF 要求關聯中每一個非平凡（non-trivial）的功能相依 $X -> Y$，其左方的 $X$ 都必須是超鍵。滿足 3NF 但不滿足 BCNF 的情況，通常發生在關聯具有多個重疊的候選鍵，或某個非鍵屬性決定了主鍵的一部分時。

本系統中具有多個候選鍵的關聯是 `USERS`、`TYPE`、`COLOR` 與 `NOTIFICATION`。`USERS` 的 `user_id`、`phone_number` 與 `email` 皆為候選鍵，因此 $"phone_number" -> "user_name"$ 或 $"email" -> "role"$ 等相依的左方都是超鍵；`TYPE` 的 `type_id` 與 `name`、`COLOR` 的 `color_id` 與 `color_name`，以及 `NOTIFICATION` 的 `notification_id` 與 `(track_id, item_id)` 也都是候選鍵。在具有複合主鍵的關聯中，非鍵屬性也不會反過來決定主鍵的一部分，例如 `SELLING_ITEM` 的 `price` 無法決定 `item_id`，`ITEM_STATUS` 的 `status` 也無法決定 `last_update_time`。因此除了前述的 `ITEM_RECLAIMED` 之外，其餘關聯皆滿足 BCNF。

=== 4NF

若關聯滿足 BCNF，且不存在非平凡的多值相依（multi-valued dependency）$X ->> Y$，其中 $X$ 不是超級鍵，則滿足 4NF。多值相依通常出現在一個關聯同時存放兩組以上彼此獨立的多值資料時。

本系統中最可能出現多值相依的是追蹤條件。一筆追蹤的物品類別、建築物、關鍵字與顏色彼此獨立，若將它們合併存放在單一關聯 `TRACK_CONDITION(track_id, type_id, building_id, keyword, color_id)` 中，就會形成 $"track_id" ->> "type_id" | "building_id" | "keyword" | "color_id"$。此時若一筆追蹤的四項條件各設定兩個值，必須存放所有組合共 $2 times 2 times 2 times 2 = 16$ 列才能正確表達；每新增一個關鍵字，都要再新增與其他條件組合數量相同的列，漏掉任何一列都會使資料表達出錯誤的條件。

因此我們將四者分別拆成 `TRACK_ITEM_TYPES`、`TRACK_ITEM_BUILDINGS`、`TRACK_ITEM_KEYWORDS` 與 `TRACK_ITEM_COLORS`，同樣的條件只需 $2 + 2 + 2 + 2 = 8$ 列。`ITEM_COLORS` 的情況相同，而其他關聯中不存在兩組以上彼此獨立的多值資料，因此本系統的綱要滿足 4NF。

=== 刻意保留的冗餘

如 2.1 所述，`ITEM.current_status` 是為了查詢效率而刻意保留的冗餘。就 `ITEM` 本身而言，$"item_id" -> "current_status"$ 的左方為主鍵，並不違反任何正規式；但此欄位的值可以由 `ITEM_STATUS` 中該物品最新的一筆紀錄推得，屬於跨關聯的冗餘。由於物品列表、追蹤比對與販售篩選都需要頻繁取得物品目前的狀態，若每次都從 `ITEM_STATUS` 找出各物品的最新紀錄，將需要額外的分組與子查詢，因此我們選擇保留此欄位。為了避免兩者不一致，系統在物品狀態變更時，會在同一個 transaction 中新增 `ITEM_STATUS` 紀錄並更新 `ITEM.current_status`。

此外，有兩組資料以不同形式表示同一件事：`USERS.role` 為 `authority` 等同於該使用者存在於 `AUTHORITIES`，`TYPE.overdue_action` 為 `sell` 或 `pending` 也等同於該種類存在對應的 `SELL_RULE`。這兩組資料都不違反功能相依，系統會在新增或修改資料時一併檢查，以維持一致。

== 前端設計

網站採用臺大目前學生證的清新大地色系，並設計了可愛的吉祥物放在首頁；其他有趣的小巧思包括每個頁面右下角燈泡造型的浮動操作按鈕，點開即可查看常見問題與相關規定，以及首頁最下方列出課程提供之聯絡信箱的 Footer。架構上，前端以 HTML、CSS 與 JavaScript 撰寫，依身分分為四個頁面入口，每個入口都是單頁網站，切換功能時只向後端取得資料並更新畫面；導覽列只顯示該身分可用的功能，但伺服器仍會在每個請求驗證身分。若請求未能完成，例如欲預約的商品已被他人搶先，畫面會以中文提示原因，表單填寫錯誤則直接標在出錯的欄位旁。

訪客進入首頁即可輸入關鍵字查詢拾獲物，或改用「依物品類別快速查詢」與「依地點搜尋」：前者以附插圖的卡片列出各類別及招領中件數，後者參考臺大校園地圖繪製簡化的 Q 版地圖，在各建築物上標示招領中件數，點選即可查看物品。Member 除了上述功能，還可以在「失物追蹤」設定物品追蹤的條件，有符合的物品登記時會收到通知信；拍賣會場次開始後，可在商品頁預約搶購，再到「我的預約」查看付款期限，於 7 天內到保管單位付款取貨或自行取消；臨櫃領回前也可在個人資料頁產生認領碼，讓領回紀錄連結到自己的帳號。

Authority 在「拾獲物管理」登記拾獲物品，失主前來時按「登記領回」填寫領回者資料。物品超過招領期限後會列在「逾期待處理」，可販售的物品可被加入拍賣會；類別處理方式為「待定」的物品（例如「其他」類），則由 Authority 逐件決定要加入場次販售，或選擇不販售。在「拍賣會」建立場次並設定展示名稱、售價與照片後，買家付款與取貨時再到「交易」頁確認。決定不販售、超過保存期限，或類別規定須丟棄、捐贈、交還銀行、送交警局的物品，會列在「待丟棄」，實際處置後按對應的確認按鈕即可。

Admin 可以在「管理總覽」查看系統紀錄，在「保存天數」調整各可販售類別的最長保存天數，並在「使用者管理」建立 Authority 帳號或停用使用者帳號。



== 前後端整合與 Client-Server 架構

@fig:arch 為本系統的架構。所有身分共用同一套前端，瀏覽器只負責執行網頁檔案與呈現畫面，登入後依帳號身分進入對應的頁面入口；畫面所需的資料一律以 `fetch()` 呼叫後端的 REST API 取得，前端不直接接觸任何資料庫，只有商品照片是由瀏覽器依後端給的網址直接向 Cloudflare R2 下載。伺服器端的 FastAPI 後端除了提供網頁檔案，也負責權限檢查、物品狀態轉換、交易與併行控制，並連線 PostgreSQL、MongoDB、R2 與寄信用的 SMTP 伺服器；每個請求由執行緒池中的一條執行緒處理，並向連線池借用資料庫連線，因此能同時服務多位使用者，另外由 APScheduler 定時處理場次、付款與物品逾期等排程。

前後端之間以 JSON 交換資料，回應統一包成 `success`、`data` 或錯誤代碼與中文訊息的格式。例如搶購時呼叫 `POST /api/sessions/{session_id}/items/{item_id}/reserve`，成功回傳 HTTP 201 與交易資料，商品已被他人預約則回傳 HTTP 409 與「此物品已被其他人預約」，前端直接顯示這段訊息。登入後，後端簽發有效期限 7 天的 JWT，前端存在 `localStorage` 並在每個請求的 `Authorization` 標頭附上；後端每次都會重新查詢該帳號的身分與狀態，因此被停用的帳號會立即失效，越權的請求也會被拒絕。
#import "@preview/fletcher:0.5.8" as fletcher: diagram, node, edge
#figure(
  {
    set text(size: 6.5pt)
    set par(first-line-indent: 0em, justify: false, leading: 0.45em)
    let client = rgb("#E4E8F7")
    let inner(body) = rect(width: 100%, radius: 2pt, stroke: 0.4pt, inset: 2.5pt, align(center, body))
    diagram(
      spacing: (12mm, 2.5mm),
      node-stroke: 0.5pt,
      node-corner-radius: 2pt,
      node-inset: 3pt,

      // 使用者端與伺服器端的分隔線
      node((0, -0.8), text(fill: gray)[使用者端], stroke: none),
      node((1.5, -0.8), text(fill: gray)[伺服器端], stroke: none),
      edge((0.75, -1.1), (0.75, 3.9), stroke: (paint: gray, dash: "dashed", thickness: 0.5pt)),

      // 使用者端：同一套前端，四種身分
      node((0, 0), [瀏覽器\ 訪客（未登入）], fill: client, width: 20mm, name: <guest>),
      node((0, 1), [瀏覽器\ Member 登入], fill: client, width: 20mm, name: <member>),
      node((0, 2), [瀏覽器\ Authority 登入], fill: client, width: 20mm, name: <authority>),
      node((0, 3), [瀏覽器\ Admin 登入], fill: client, width: 20mm, name: <admin>),
      node((0, 3.7), text(size: 5.5pt)[前端：`*.html`、`core.js`\ token 存在 `localStorage`], stroke: none),

      // 伺服器端：後端
      node((2, 1.5), width: 32mm, fill: luma(245), name: <backend>, {
        align(center, strong[FastAPI 後端（uvicorn）])
        v(1.5pt)
        inner[`routers/`：API 路由\ `auth.py`：JWT、權限]
        v(1.5pt)
        inner[SQL、交易、併行控制\ `scheduler.py`：排程]
      }),

      // 伺服器端：外部服務
      node((4, 0), [PostgreSQL\ 主要資料（19 張表）\ `db.py`：連線池], fill: rgb("#E3F2DF"), width: 25mm, name: <pg>),
      node((4, 1), [MongoDB\ 行為紀錄 `user_event`], fill: rgb("#FBE8D3"), width: 25mm, name: <mongo>),
      node((4, 2), [Cloudflare R2\ 商品照片], fill: rgb("#FFF3D6"), width: 25mm, name: <r2>),
      node((4, 3), [SMTP 伺服器\ 追蹤通知信], fill: luma(240), width: 25mm, name: <smtp>),

      // 前後端：HTTP / JSON
      edge(<guest>, <backend>, "<->"),
      edge(<member>, <backend>, "<->", label: [HTTP / JSON], label-side: left),
      edge(<authority>, <backend>, "<->"),
      edge(<admin>, <backend>, "<->"),

      // 後端與外部服務：往上的線標籤在上方，往下的線標籤在下方
      edge(<backend>, <pg>, "<->", label: `psycopg`, label-side: left, label-pos: 0.45),
      edge(<backend>, <mongo>, "->", label: `pymongo`, label-side: left, label-pos: 0.45),
      edge(<backend>, <r2>, "->", label: `boto3`, label-side: right, label-pos: 0.45),
      edge(<backend>, <smtp>, "->", label: `smtplib`, label-side: right, label-pos: 0.45),
    )
  },
  caption: [「NTU Lost & Found」的系統架構],
) <fig:arch>

== NoSQL 資料庫設計

使用者的行為紀錄（搜尋、瀏覽販售商品）存放在 MongoDB Atlas 的 `lost_and_found` 資料庫。這類資料與 PostgreSQL 中的物品、交易資料性質不同：每次搜尋都會產生一筆，數量遠多於物品本身；寫入後不會再修改，也不需要交易或與其他資料表 JOIN；不同事件記錄的內容也不一樣。若放在 PostgreSQL，需要為每種事件建立資料表，且大量的紀錄會拖慢主要資料庫，因此我們以 MongoDB 的文件（document）儲存，每種事件只保存分析需要的欄位。

所有紀錄共用 `user_event` collection，並以 `event_type` 區分事件種類；未登入或未提供有效工作階段識別碼時，`user_id` 或 `session_key` 為 Null。

共通欄位及兩種事件的欄位設計如 @tab:nosql-common、@tab:nosql-search 與 @tab:nosql-view 所示。

#figure(
  kind: table,
  caption: [MongoDB 文件 `user_event` 的共通欄位資訊],
  rtable((
    header: ("欄位", "型別", "說明"),
    rows: (
      (raw("event_type"), "String", "search 或 view_listing"),
      (raw("ts"), "Date", "事件時間（UTC）"),
      (raw("user_id"), "String / Null", "對應 PostgreSQL users.user_id"),
      (raw("session_key"), "String / Null", "工作階段識別碼"),
      (raw("device"), "String", "desktop 或 mobile"),
      (raw("payload"), "Object", "依 event_type 保存的內容"),
    ),
  ), mono-body: false),
) <tab:nosql-common>

`search` 記錄搜尋關鍵字、篩選條件及結果筆數；關鍵字另存正規化版本。

#figure(
  kind: table,
  caption: [`search` 事件的 `payload` 欄位],
  rtable((
    header: ("欄位", "型別", "說明"),
    rows: (
      (raw("keyword"), "String / Null", "原始關鍵字；未輸入為 Null"),
      (raw("keyword_norm"), "String / Null", "正規化關鍵字；未輸入為 Null"),
      (raw("filters"), "Object", "類別、建築物、顏色（字串陣列）及拾獲日期範圍（YYYY-MM-DD 或 Null）"),
      (raw("result_count"), "Integer", "符合條件的結果筆數"),
    ),
  ), mono-body: false),
) <tab:nosql-search>

`view_listing` 記錄商品詳情瀏覽，並保存瀏覽當下的商品、價格及場次狀態。

#figure(
  kind: table,
  caption: [`view_listing` 事件的 `payload` 欄位],
  rtable((
    header: ("欄位", "型別", "說明"),
    rows: (
      (raw("item_id"), "String", "販售物品 ID"),
      (raw("sell_session_id"), "String", "販售場次 ID"),
      (raw("type_id"), "String", "物品類別 ID"),
      (raw("type_name"), "String", "瀏覽當下的物品類別"),
      (raw("price"), "Number", "瀏覽當下的販售價格"),
      (raw("already_reserved"), "Boolean", "是否已預約或完成交易"),
      (raw("session_live"), "Boolean", "場次是否進行中"),
      (raw("seconds_to_start"), "Integer", "距離場次開始秒數；負值表示已開始"),
    ),
  ), mono-body: false),
) <tab:nosql-view>

為了加速行為資料的常見分析查詢，`user_event` collection 依查詢條件建立索引。`{ event_type: 1, ts: -1 }` 支援依事件種類及時間區間篩選；`{ user_id: 1, ts: -1 }` 支援查詢特定使用者的行為紀錄；`{ "payload.keyword_norm": 1 }` 支援依正規化關鍵字彙整搜尋；`{ "payload.item_id": 1, ts: -1 }` 則支援查詢特定商品的瀏覽紀錄。


= 系統實作

== 資料建置方式

本系統的失物資料以臺大官方公開的失物招領公告為基礎。依〈國立臺灣大學校園遺失物處理要點〉，校內收到遺失物的行政單位應於校園公佈欄公告招領，因此我們以校園公佈欄「失物招領」類別為主要來源（2009 年至 2026 年 11 月），並補充總圖書館失物招領系統（2018 年至 2026 年 11 月）、學生活動中心管理組的一活與二活失物月報（2020 至 2022 年），以及保健中心的失物招領公告。我們以 Python 程式擷取上述公開頁面，排除不屬於校總區的醫學院公告與醫學院圖書館物品後，共取得 11,111 則公佈欄公告；由於各單位的公告格式不一，我們再依各自的格式將公告內文拆解為單件物品，並將民國紀年統一轉換為西元日期，四個來源合計 16,993 件物品。

我們接著以 Python 程式清理資料：合併誤拆成兩筆的物品、刪除無法判讀的資料（含依專案範圍排除的水源校區與公衛學院），共減少 381 筆，剩 16,612 筆，並整理品名；再以名稱、別名與地點描述關鍵字將物品對應到 `BUILDING` 與 `AUTHORITIES`，無法判斷拾獲建築物者依同一保管單位的分布補上，不在清單中的地點則歸為 `BD000`「其他」。

公開公告不含領回與處分結果，因此以下資料依常理生成：近半年補充 540 件物品，讓每個保管單位與建築物都有資料；物品狀態依種類設定領回機率（例如證件、手機高，隨身碟、雨傘低），半年以前未領回者依生命週期逾期並完成處分（`disposed`），近半年約 22% 已領回；領回者約 85% 為學生；另有 174 位會員建立的 262 筆追蹤（其中 12 筆複選了多個物品類別）及對應的通知。

拍賣會是平台上線後才新增的功能，現實中沒有可以擷取的公開資料，因此販售相關資料表由我們手動建立一場示範拍賣會，作為初步功能展示與測試。場次（`selling_session`，1 筆）由總圖一樓服務台舉辦，期間為 2026 年 11 月 6 日至 2027 年 1 月 6 日；上架物品（`selling_item`，8 筆）則是由總圖一樓服務台保管、在公開公告中超過招領期限後沒有被領回的可販售物品。這些物品依生命週期補上待販售（`pending_sale`）至販售中（`selling`）的狀態歷程，再由人工設定販售名稱、價格與照片，照片存放於雲端儲存空間，資料庫只保存圖片網址。交易紀錄（`sales`）另有 1 筆待付款的預約，用來示範預約流程，此物品依生命週期補上待繳費（`pending_payment`）。

後續為了讓販售分析有足夠的資料，我們另外依系統的狀態規則，補上 2026 年 6–10 月駐警隊、第二學生活動中心與計中已結束的 7 個場次，每場兩週：

- 場次開始前 1–6 天，把已逾期且保存期限未到的物品上架，標價依種類設定範圍（例如雨傘 30–100 元）。
- 是否售出依種類與價格決定，3C、錢包較容易賣出，價格愈高愈難賣出。少數交易被取消或超過 7 天未付款，商品回到販售中，可能再被其他會員買走。
- 售出的物品在下單後 7 天內完成付款並轉為 `sold`；未售出的物品在場次結束後回到 `overdue_pending`，之後可以降價再上架。

這 7 個場次共上架 93 次，產生 58 筆交易：成交 53 筆、取消 1 筆、逾期未付款 4 筆。其中計中兩個場次的 8 件商品補上照片，存放於同一個雲端儲存空間；其他歷史商品沒有照片，`photo_url` 為 Null；NoSQL 中的`user_event` 也補上這些商品的瀏覽紀錄。

各資料表的筆數如 @tab:row-counts 所示。

#figure(
  kind: table,
  caption: [各資料表的資料筆數],
  rtable((
    header: ("資料表", "筆數", "資料表", "筆數"),
    rows: (
      ("users", "360", "item_reclaimed", "8,066"),
      ("building", "156", "member_track", "262"),
      ("authorities", "59", "track_item_types", "219"),
      ("type", "23", "track_item_buildings", "149"),
      ("sell_rule", "11", "track_item_keywords", "186"),
      ("color", "25", "track_item_colors", "71"),
      ("item", "17,152", "notification", "935"),
      ("item_colors", "6,447", "selling_session / selling_item / sales", "8 / 101 / 59"),
      ("item_status", "44,770", "", ""),
    ),
  )),
) <tab:row-counts>

== 重要功能的 SQL／NoSQL 指令

本節列出重要功能的指令。前五個是 Member 與 Authority 最常使用的功能。前四個以一件物品的流程為例：會員搜尋不到遺失的水壺而建立追蹤，總圖一樓服務台（`USER0049`）登錄拾獲的保溫瓶後，系統每天比對追蹤條件並通知該會員，會員再到服務台以認領碼領回；第五個為逾期物品販售時的搶購預約。後端以 psycopg 3 執行參數化 SQL，以下的指令為了閱讀方便把參數值直接代入。

=== Member：搜尋遺失物

訪客與會員可以依關鍵字、類別、顏色、拾獲建築物、樓層、拾獲日期與物品狀態搜尋遺失物。以下為搜尋關鍵字「保溫」、黑色、招領中物品的指令（欄位清單有節錄），執行結果如 @tab:search-result。

#code("search_items_rewritten.sql")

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

=== 分析：各種類物品領回的成效

此分析計算各種類物品的領回率與領回所需時間，讓保管單位了解哪些物品容易被領回、哪些物品多半會進入逾期處理。為避免仍在認領期的物品拉低領回率，只納入認領期已結束的物品，也就是目前狀態不是 `claiming` 者；領回所需天數則以登記時間到領回時間計算。指令以 `LEFT JOIN` 保留沒有領回紀錄的物品，再依種類分組計算領回率、平均與中位數天數（`percentile_cont`）及 7 天內領回的比例，最後以 window function `rank()` 依領回率排名。

#code("analysis_reclaim_by_type.sql")

=== 分析：各種類物品賣掉的成效

此分析計算逾期物品上架販售後各種類的售出率、平均價格、總收入與上架後多久售出，作為之後定價與挑選上架物品的參考。每一筆 `SELLING_ITEM` 代表一次上架，以 `LEFT JOIN` 對應該次上架中狀態為 `completed` 的交易，沒有完成交易的上架即為未售出；售出時間以場次開始到下單時間計算。指令以 `FILTER` 只對已售出的上架計算成交價與收入，並以 `ROLLUP` 同時算出各種類與全部的結果。

#code("analysis_sales_by_type.sql")

=== 分析：失物追蹤成效

此分析比較追蹤條件設定的數量（物品類別、建築物、關鍵字、顏色中設定了幾種）與通知、找回的關係。「找回」定義為會員收到通知的物品後來由本人領回，以領回紀錄的 `claimant_user_id` 對應追蹤的會員，與系統將追蹤更新為 `found` 的規則相同。指令以相關子查詢計算每筆追蹤的條件數與通知數，再以 `ROLLUP` 同時算出各組與全體的結果。

#code("analysis_track_effect.sql")

=== NoSQL：其他類別搜尋關鍵字分析

此分析彙整近 90 天有選取「其他」（`TYPE23`）且輸入關鍵字的搜尋，依正規化關鍵字列出搜尋次數、平均結果數、零結果次數及原始輸入範例。由於物品類別可複選，這也包含同時選取其他類別的搜尋；Admin 可參考高頻關鍵字，評估是否新增物品類別或補充分類規則。

#js-code("analysis_other_type_keywords.js")

=== NoSQL：販售商品瀏覽熱度

此分析統計近 90 天各類別在不同價格區間（0–99、100–199、200–299、300 以上）的瀏覽次數、商品數、平均價格及每件商品平均瀏覽次數，並列出瀏覽當下商品已預約的比例。結果依瀏覽次數排序，供 Authority 比較各類別及價格區間的關注情形，作為定價與上架策略的參考。

#js-code("analysis_listing_interest.js")

== 效能分析與索引設計

系統中最常執行、資料量最大的指令是遺失物搜尋（`GET /api/items`）：使用者可任意組合關鍵字、類別、建築物、顏色、狀態、樓層與拾獲日期，並依登記或拾獲時間排序分頁，查詢對象是數萬筆等級的 `ITEM`。由於篩選條件組合很多，因此我們以這支 API 作為效能分析的對象，分析的指令是 3.2 節「Member：搜尋遺失物」改寫前的原始版本（關鍵字「保溫」、黑色、招領中，依登記時間由新到舊取前 20 筆），如下；3.2 節列出的是依本節結果改寫後的版本。

#code("search_items.sql")

原始資料只有約一萬七千件物品，因此我們以 Python 程式以同類別的物品為模板產生新物品，沿用品名、描述、地點、建築物、保管單位與顏色，拾獲日期在模板日期前後 60 天內，使各篩選條件的分布接近原始資料；狀態歷程與領回紀錄依相同的生命週期規則產生（領回機率、延遲與逾期處分皆由原始資料算出）。加上原本的資料，`ITEM` 共 1,000,000 筆，`ITEM_COLORS` 376,520 筆，`ITEM_STATUS` 2,600,178 筆，其中招領中的物品有 57,820 筆（5.8%，真實資料為 6.1%）。這支指令在放大後有 287 筆符合條件。以下測量在一台本機 Windows 電腦上以 PostgreSQL 18 執行，以 `EXPLAIN (ANALYZE, BUFFERS)` 取得資料庫端的執行時間，每種索引設計先重建索引並執行 `VACUUM ANALYZE`，再連續執行 21 次（資料已在快取中）取中位數。測量用的 SQL、原始數字與重現步驟放在專案的 `analysis/` 資料夾。

=== 改寫指令與索引設計

在原始資料（17,152 筆）上，這支指令只需約 11 毫秒，不論有沒有索引都一樣；放大到 100 萬筆後，沒有索引需要約 1,870 毫秒。執行計畫顯示資料庫沒有從 `ITEM` 出發，而是先從 `ITEM_COLORS` 找出 127,403 件黑色物品，再逐一用主鍵到 `ITEM` 查詢，最後對剩下的 287 筆排序取 20 筆，雖然只需要 20 筆，卻做了 12 萬多次查詢。因此我們在改寫 SQL 指令後測試了多種索引設計，最後由以下兩個較有效索引做比較（@tab:perf-index）：組合索引 B，以及只包含招領中物品的部分索引 C；但在原寫法下，兩者都沒有效果（約 1,790 到 1,900 毫秒），必須在同時改寫原 SQL 指令才能發揮效果。

#figure(
  kind: table,
  caption: [較有效的索引設計],
  rtable((
    header: ("設計", "索引", "欄位", "大小"),
    rows: (
      ("B", [`idx_item_status_record`], [`ITEM(current_status, record_time DESC, item_id DESC)`（組合）], "56 MB"),
      ("C", [`idx_item_claiming_record`], [`ITEM(record_time DESC, item_id DESC) WHERE current_status = 'claiming'`（部分）], "2.3 MB"),
    ),
  ), mono-body: false),
) <tab:perf-index>

@tab:perf-change 列出逐步改寫原 SQL 後的執行時間：每一列都在前一列的基礎上再多改一項，數字是完整的搜尋指令在對應索引設計下的執行時間，100 毫秒以內以粗體標示。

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
      [原寫法], [—], [1,871.4], [1,899.8], [1,786.6],
      table.hline(stroke: 0.3pt + luma(170)),
      [改寫關鍵字比對],
      sql-change(
        `t.name ILIKE '%保溫%'`,
        `i.type_id = ANY(ARRAY(SELECT type_id FROM type WHERE name ILIKE '%保溫%'))`,
      ),
      [1,809.9], [1,863.3], [*12.7*],
      table.hline(stroke: 0.3pt + luma(170)),
      [再把狀態改用 `=`],
      sql-change(
        `current_status = ANY('{claiming}')`,
        `current_status = 'claiming'`,
      ),
      [1,549.8], [*12.2*], [*12.9*],
      toprule,
    )
  }),
) <tab:perf-change>

兩項改寫的原因如下：

- *改寫關鍵字比對*：`t.name` 屬於另一張表，整個 `OR` 要等 JOIN 之後才能判斷，planner 只能從黑色物品出發；改後四個條件都在 `ITEM` 上，可沿索引由新到舊讀取。
- *把狀態改用 `=`*：`ANY(陣列)` 表示「等於陣列中的任何一個值」，相當於 `IN`，後端因為使用者可以複選而一律傳入陣列；我們推測 planner 因為陣列可能含多個值，無法確定索引順序就是排序結果，單一值的 `=` 則明確。部分索引只含招領中一種狀態，所以不受影響。


兩項改寫都做並建立索引後，執行時間從 1,870 毫秒降到 13 毫秒，約快 140 倍。此時資料庫沿著索引由新到舊讀取，只讀約 2,900 筆索引項目（其中 99 筆符合關鍵字、20 筆有黑色）就湊滿 20 筆，讀取的 buffer 從約 53 萬降到約 3,400；沒有索引時（A 欄）不論怎麼改寫都沒有效果（約 1,550 到 1,870 毫秒）。改寫後的完整指令即 3.2 節列出的版本。

兩種索引的效能差不多，但部分索引 C 的大小只有 B 的 1/24、寫入成本低於 B，物品狀態改變時還幾乎沒有額外成本（見下段），而且不受 `ANY` 影響，因此最後保留索引 C，不建立組合索引 B。這個做法能成立，是因為招領中的物品都是近半年登記的，由新到舊讀取很快就能找到 20 筆；符合的物品太少時優勢會縮小，這也是原始資料上沒有差別的原因。我們也測過單欄、顏色、`pg_trgm` 全文、覆蓋與不分狀態排序等索引，這些設計效果沒有特別好，因此細節從略。

索引會讓寫入變慢，因為每次寫入都要同步更新索引。我們測了兩種寫入，皆在交易中處理 20,000 筆後 `ROLLBACK`（每次測量前重建索引，三種設計輪流各測 9 次取中位數）：新登記物品（插入 20,000 筆招領中的 `ITEM`）與物品被領回（20,000 筆由招領中改為已領回）。沒有索引時分別需要 507 與 656 毫秒；只建索引 B 為 580 毫秒（1.1 倍）與 778 毫秒（1.2 倍）；只建索引 C 為 535 毫秒（1.1 倍）與 640 毫秒（1.0 倍）。新登記的物品一開始都是招領中，兩個索引都要更新，成本相近；物品被領回時離開招領中，我們推測 C 不需要新增項目，因此幾乎沒有額外成本，B 則要新增一筆。

搜尋 API 每次還會執行 `SELECT COUNT(*) FROM (SELECT 1 … LIMIT 1001)` 計算總筆數。它不能靠索引順序提早停止，在所有索引設計下都仍需約 1,560 到 1,630 毫秒；改為先在招領中的物品上篩選關鍵字的寫法可降到約 130 到 280 毫秒，但剩下的時間花在逐筆 `ILIKE` 比對，索引已無幫助。

=== 依地點、依類別搜尋

「依地點搜尋」與「依類別搜尋」是兩個主要功能頁面：進入頁面時以 `GROUP BY` 計算各建築物（類別）招領中的物品數，點選後以 `GET /api/items?building_id=…&status=claiming` 取前 20 筆。這兩類查詢沒有關鍵字，不需要改寫，只需單一值用 `=`。招領中的物品分布不均，因此各取一個熱門與一個冷門的項目：建築物 `BD014`（17,983 筆招領中）與 `BD612`（17 筆），類別 `TYPE12`（11,711 筆）與 `TYPE06`（147 筆）。除 A、B、C 外，設計 D 為 C 再加兩個只含招領中物品的部分索引：`idx_item_claiming_building`（`ITEM(found_building_id, record_time DESC, item_id DESC)`）與 `idx_item_claiming_type`（`ITEM(type_id, record_time DESC, item_id DESC)`），各 2.8 MB。結果如 @tab:perf-bt。

#figure(
  kind: table,
  caption: [依地點、依類別搜尋的執行時間（毫秒，中位數）],
  rtable((
    header: ("查詢", "A：無索引", "B：組合", "C：部分", "D：C+專用索引"),
    rows: (
      ([各建築物招領數（`GROUP BY`）], "87.6", "56.4", "55.9", "7.6"),
      ([各類別招領數（`GROUP BY`）], "92.8", "56.0", "54.5", "7.6"),
      ([建築物列表：熱門 `BD014`], "118.5", "0.5", "0.4", "0.3"),
      ([建築物列表：冷門 `BD612`], "84.4", "56.2", "55.3", "0.3"),
      ([類別列表：熱門 `TYPE12`], "107.6", "0.5", "0.5", "0.5"),
      ([類別列表：冷門 `TYPE06`], "85.4", "10.9", "10.9", "0.3"),
    ),
  ), mono-body: false),
) <tab:perf-bt>

熱門項目的招領中物品很多，沿著「全部招領中物品依時間」的索引由新到舊讀就能很快湊滿 20 筆，所以 B、C 就夠快（約 0.5 毫秒）；冷門項目符合的物品很少，B、C 必須讀過大部分招領中的物品才能確定沒有更多（11 到 56 毫秒），需要專用索引直接定位（約 0.3 毫秒）。各地點、各類別的招領數需要掃描所有招領中的物品，D 的索引內含分組欄位，我們推測資料庫只需讀這個小索引、不讀資料表（Index Only Scan），降到約 8 毫秒，快約 12 倍。分頁的總筆數（`LIMIT 1001`）趨勢相同（熱門項目約 50 毫秒降到 0.1 到 0.2 毫秒，冷門項目約 84 到 88 毫秒降到 0.1 毫秒以下）。

=== 結果
在 100 萬筆資料上，搜尋指令從約 1,870 毫秒降到約 13 毫秒，約快 140 倍，但必須同時改寫指令並建立索引，只做其中一項都沒有效果。有效的索引中保留索引 C，並於依地點、依類別的頁面再加兩個專用的部分索引 D，冷門項目與各地點、各類別的招領數也能降到數毫秒。限制是測試資料由原始物品複製產生，關鍵字的命中數比真實資料集中，且測量都在資料已進快取的狀態。除了以上提到的三個索引外，對其他功能做類似測試後，最終決定建立的索引如下：

#figure(
  kind: table,
  caption: [最後建立的所有索引（大小為放大後的測試資料）],
  rtable((
    header: ("功能類別", "索引", "欄位", "大小"),
    rows: (
      ([遺失物搜尋], [`idx_item_claiming_record`], [`ITEM(record_time DESC, item_id DESC) WHERE current_status = 'claiming'`], "2.3 MB"),
      ([依地點搜尋], [`idx_item_claiming_building`], [`ITEM(found_building_id, record_time DESC, item_id DESC) WHERE current_status = 'claiming'`], "2.8 MB"),
      ([依類別搜尋], [`idx_item_claiming_type`], [`ITEM(type_id, record_time DESC, item_id DESC) WHERE current_status = 'claiming'`], "2.8 MB"),
      ([會員領回紀錄], [`idx_item_reclaimed_claimant`], [`ITEM_RECLAIMED(claimant_user_id, reclaimed_time DESC, item_id DESC) WHERE claimant_user_id IS NOT NULL`], "0.1 MB"),
      ([會員訂單], [`idx_sales_buyer`], [`SALES(buyer_user_id, order_time DESC)`], "1.1 MB"),
      ([販售場次], [`idx_selling_item_session`], [`SELLING_ITEM(session_id)`], "2.2 MB"),
      ([販售場次], [`idx_sales_session_status`], [`SALES(session_id, status)`], "1.1 MB"),
      ([搶購預約（交易）], [`sales_one_active_per_item`], [`SALES(item_id) WHERE status IN ('pending_payment', 'completed')`（唯一）], "4.9 MB"),
    ),
  ), mono-body: false),
) <tab:final-index>



== 交易管理與併行控制

後端以 psycopg 3 直接控制 transaction：每個寫入操作所需的檢查與寫入在同一個 transaction 內完成，正常結束時 commit，發生錯誤時整筆 rollback；排程一次處理多件物品時，每件物品各自一個 transaction，鎖只在處理該件物品期間持有。隔離等級使用 PostgreSQL 預設的 READ COMMITTED；需要「先檢查狀態、再依結果寫入」的操作，則在檢查前以 `SELECT ... FOR UPDATE` 鎖住相關的列，讓同一筆資料的變更依序執行。

為驗證上述併行控制機制，另提供併行預約展示腳本，模擬 20 位會員同時預約同一物品，涵蓋同場次搶訂、物品同時上架於兩個場次，以及取消後再次搶訂三種情境，並透過兩條資料庫連線比較有無 FOR UPDATE 的差異；詳細測試情境與執行方式請參閱專案的 README.md。

=== 需要交易管理的操作

@tab:transactions 列出系統中須在同一個 transaction 內完成的寫入。

#figure(
  kind: table,
  caption: [須在同一個 transaction 內完成的操作],
  rtable((
    header: ("操作", "同一 transaction 內的操作", "鎖住"),
    rows: (
      ([物品狀態變更], [INSERT `ITEM_STATUS`、UPDATE `ITEM.current_status`], [`ITEM`]),
      ([登記領回], [INSERT `ITEM_RECLAIMED`、`ITEM` 轉 `reclaimed`、會員符合的 `MEMBER_TRACK` 轉 `found`], [`ITEM` → `MEMBER_TRACK`]),
      ([上架、下架], [INSERT／DELETE `SELLING_ITEM`、重新判斷 `ITEM` 的狀態], [`SELLING_SESSION` → `ITEM`]),
      ([搶購預約], [INSERT `SALES`、`ITEM` 轉 `pending_payment`], [`ITEM`]),
      ([取消、付款逾期], [`SALES` 轉 `cancelled`／`expired`、重新判斷 `ITEM` 的狀態], [`ITEM` → `SALES`]),
      ([確認付款], [`SALES` 轉 `completed`、`ITEM` 轉 `sold`], [`ITEM` → `SALES`]),
      ([修改追蹤條件], [替換四張 `TRACK_ITEM_*`], [`MEMBER_TRACK`]),
    ),
  ), mono-body: false),
) <tab:transactions>





=== 搶購預約的併行控制

逾期物品上架販售時，多位會員可能在同一時間預約同一件物品，而同一件物品在任一時刻最多只能有一筆 `pending_payment` 或 `completed` 的交易。預約的邏輯是「物品仍是 `selling` 才寫入交易」，屬於典型的 check-then-act：若兩個 transaction 先後讀到 `selling`，再各自寫入交易，就會產生兩筆有效交易，物品被賣給兩個人。

我們以兩道防線處理。第一道是 row lock：預約的 transaction（3.2 節 搶購預約）在第 1 步以 `FOR UPDATE` 鎖住該物品在 `ITEM` 中的列。後到的請求在第 1 步等待，直到前一個 transaction commit 才取得鎖。READ COMMITTED 下每個陳述式讀取最新的已 commit 資料，因此它在第 3 步看到前一筆 `pending_payment` 交易，回傳 `409 ITEM_ALREADY_RESERVED`。

我們鎖的是物品（`ITEM` 的一列），而不是上架紀錄 `SELLING_ITEM (item_id, session_id)` 或整個場次：

- 同一件物品可以同時上架在多個場次，「最多一筆有效交易」的限制以物品為單位。若只鎖 `(item_id, session_id)`，從不同場次預約同一件物品的請求不會互相等待，仍會重複售出。
- 鎖單一物品不影響其他物品：同一場次中不同物品的預約可以同時進行，不需要鎖整個場次或整張表。
- 取消、確認付款、付款逾期與變更物品狀態時，也都先鎖同一列，同一物品的所有狀態變更因此依序執行。

第二道是 `SALES` 上的 partial unique index，直接在 DB 層表達「同一件物品最多一筆有效交易」：

```sql
CREATE UNIQUE INDEX sales_one_active_per_item ON sales (item_id)
WHERE status IN ('pending_payment', 'completed');
```

index 只涵蓋有效交易，`cancelled`、`expired` 的歷史交易不受限制，同一件物品被取消後仍可再次預約。正常流程中 row lock 已讓預約依序執行，不會觸發此 index；它防範的是日後新增的程式路徑忘記先鎖物品，或有人直接以 SQL 修改資料。只靠 index 也能擋下重複的交易，但 row lock 還保護了第 3 步的狀態判斷，以及同一 transaction 內對 `ITEM`、`ITEM_STATUS` 的寫入，因此兩者並用。

*鎖定順序與 deadlock。* 同時鎖住多種資料時，所有程式都依固定順序取得鎖：場次 → 物品 → 交易或追蹤。例如付款逾期的排程若先整批 UPDATE `SALES`、再處理物品，它會持有交易列的鎖去等物品，而同時確認付款的請求持有物品的鎖去等交易列，兩邊互相等待形成 deadlock。因此排程改為逐筆處理，每筆都先鎖物品、再更新交易。確認付款與會員取消同時送出時，同樣只有先取得物品鎖的一方成功，另一方回傳 `409 INVALID_SALE_STATUS`。

*主鍵的產生。* `SALE49002` 這類主鍵由「目前最大流水號加一」產生。兩個 transaction 若同時預約不同物品，物品鎖不會互相阻擋，可能算出相同的 ID。因此取號前先以 `pg_advisory_xact_lock` 取得該表專用的 advisory lock（第 4 步），commit 時自動釋放，同時新增的 transaction 會依序取號。

= 分工資訊

#{
  set text(size: 9pt)
  set par(first-line-indent: 0em, justify: false)
  table(
    columns: (auto, 1fr),
    stroke: none,
    inset: (x: 4pt, y: 3pt),
    table.hline(stroke: 0.8pt),
    [*組員*], [*負責項目*],
    table.hline(stroke: 0.5pt),
    [劉羿岑], [主題發想、資料庫設計與功能規劃、前端：訪客、會員、保管單位、管理員四種角色的頁面與 API 串接],
    [方婷], [主題發想、資料庫設計與功能規劃、Relational Schema、資料字典、NoSQL、效能分析與索引設計、demo 影片],
    [簡立佩], [主題發想、資料庫設計與功能規劃、資料爬蟲與建置、ERD、建表 SQL、物品領回與販售及追蹤成效分析、demo 影片],
    [李贊韻], [主題發想、資料庫設計與功能規劃、正規化分析、後端 API 規格與各功能串接實作、交易管理與併行控制、整合測試],
    table.hline(stroke: 0.8pt),
  )
}

= 專案心得

劉羿岑：超喜歡我們的專案！從隨口幾句主題發想到做成一個完整可以使用的系統很有成就感，也很感謝我的組員們，實作能力和效率都是一百分！最後不切實際的願望是如果這個系統之後真的能在現實中被使用就更好了～～

簡立佩：資料庫設計階段看似完整的 schema，到實際開發時才發現許多一開始沒想到的細節，例如追蹤要能複選多種類別、「其他」類逾期物品的處理方式等，都得回頭修改設計，讓我體會到設計和實作需要反覆來回調整。

方婷：原本以為資料庫只是單純將資料存入與取出，但透過這次專案和課程才發現，還需要考慮 Indexing、Transaction、Schema 設計及查詢效率等問題。這次實作也讓我更了解了許多資料庫背後值得深入研究的細節，很好玩。

李贊韻：發想的時候覺得需求很單純，結果仔細討論才發現 schema 好複雜，還有很多需要反覆釐清的細節；在抓出問題和調整之間獲得很多實作的經驗，也學會建置環境連結 DB。