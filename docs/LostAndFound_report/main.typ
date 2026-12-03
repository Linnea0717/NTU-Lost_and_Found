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
#codly(inset: 0.12em, display-icon: false)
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
  第一組
  #v(2pt)
  B13705032 方婷　B13705033 劉羿岑　B13705034 簡立佩　B13902058 李贊韻
  #v(2pt)
  GitHub 專案連結：#text(fill: red)[（TODO：補上 GitHub repo 連結）]
  #v(2pt)
  展示影片 YouTube 連結：#text(fill: red)[（TODO：補上影片連結）]
  #v(2pt)
  2026 年 12 月
]
#v(6pt)

= 系統分析

「臺大資管 XXX 同學！你的學生證在 XXX，幫你放在 XXX 喔～（附上一張碼掉頭貼的學生證照片）」相信大家一定都曾在 Facebook 交流版、Threads 等社群平台上看過類似的拾獲學生證貼文。除此之外，組員也有經常將水壺遺忘在飲水機上、把雨傘忘在某間教室外等經驗。遺失物品可說是大學校園生活中十分常見的情況。

然而，以臺灣大學為例，目前校園內的失物招領資訊分散於總圖書館、駐警隊及其他校內單位，各單位分別管理拾獲物品並公告相關資訊。當學生遺失物品時，可能需要逐一查詢不同單位的網站、回到可能遺失的地點尋找，或是在社群平台上搜尋相關貼文。由於缺乏統一的資訊整合平台，失主必須花費額外的時間與精力蒐集資訊，也可能因為未能及時發現拾獲公告，而錯過認領物品的機會。

為了解決上述問題，本專案計畫開發*NTU Lost & Found：臺大整合式失物招領平台*，將各官方機構登記的拾獲物品集中於同一平台，讓使用者能依照物品特徵、時間及地點等條件進行查詢。此外，系統提供失物追蹤功能，定期比對新登記的物品，並透過電子郵件通知符合條件的使用者。未來也考慮串接 Google Maps API，提供更直覺的校園失物地圖。

除了失物查詢與認領，本系統也提供逾期物品管理及販售功能。系統會依照物品類別的認領期限與處理規則，自動判斷物品應進入販售或丟棄流程。符合販售條件的物品可由官方機構設定固定價格及販售場次，開放使用者於指定時間預約購買，以改善長期無人認領物品的問題。

本系統主要分為三種帳號角色：一般使用者（Member）、官方機構（Authority）及系統管理者（Admin）。所有人皆可註冊成為一般使用者，不限臺大教職員生；未登入者也能瀏覽公開資訊及提出認領。官方機構負責拾獲物品的登錄、認領確認及逾期物品處理，系統管理者則負責帳號權限與平台維護。各角色的詳細功能將於下節說明。

== 系統功能

=== 關於失物招領的相關設定

+ 每筆拾獲物品皆具有獨立編號，並記錄物品名稱、類別、顏色、拾獲時間、登記時間、拾獲建築物、樓層、詳細地點描述、外觀描述、負責官方機構及目前狀態等資訊。其中，拾獲時間代表物品實際被拾獲的時間，登記時間則代表物品送達管理人員並完成登記的時間。

+ 所有拾獲物品皆由總圖書館、駐警隊、保健中心及行政大樓等官方機構統一登錄與管理，一般使用者無法自行刊登物品。每件物品皆由一個官方機構負責保管，且不會在不同保管單位之間轉移。

+ 系統中的官方機構以管理帳號表示，每個 Authority 帳號只能隸屬於一個建築物，但同一建築物可以有多個 Authority 帳號，例如總圖書館一樓服務台與行政處可以分別擁有獨立帳號。

+ 每個物品類別皆設定認領期限及逾期處理方式。當物品超過認領期限且尚未被領回時，系統會根據所屬類別的規則，將物品安排進入販售或丟棄流程。對於可販售的類別，另設定最長保存期間，以決定物品最長可以保留的時間。


+ 系統會記錄每件物品的目前狀態及歷次狀態變更，涵蓋招領、認領、逾期處理、販售及丟棄等階段，以便官方機構追蹤物品的處理進度。各項物品狀態及其意義將於系統設計章節中詳細說明。

+ 使用者無須註冊或登入即可查詢拾獲物品資訊。若欲認領物品，須親自前往負責保管的官方機構，由管理人員現場核對身分及物品所有權。每件物品最多只能有一筆成功認領紀錄。

+ 當物品完成認領、販售或丟棄後，即視為完成最終處理。系統不會因為後續修改物品類別規則，而覆寫這些已完成的結果。若規則變更影響尚未完成處理的物品，系統則須重新判斷其適用的處理流程。

=== 關於逾期物品販售的相關設定

+ 對於超過認領期限且符合販售條件的物品，系統提供定時販售功能。官方機構可以建立販售場次，設定場次開始與結束時間，並將符合條件的物品加入場次。

+ 每件物品在特定販售場次中具有獨立的刊登資訊，包括展示名稱、商品照片及固定售價。同一件物品可以安排於不同販售場次，且各場次的刊登資訊與價格可以不同，但同一時間不得被重複有效預約。

+ 販售物品的價格由負責管理的官方機構決定，使用者依照固定價格預約購買。每個販售場次由建立該場次的 Authority 帳號獨立管理，即使其他 Authority 帳號屬於同一建築物，也不能管理該帳號的販售場次。

+ 系統採用定時開放、先搶先得的購買機制。例如某場次設定於 2026/11/10 晚上 8:00 開始，則在該時間之前，使用者只能瀏覽商品資訊，無法預約。當販售場次開始後，使用者即可預約尚未被保留的物品。場次開始後，官方機構不得再新增物品，也不得修改該場次既有商品的任何刊登資訊。

+ 當使用者成功預約某件物品時，系統會建立一筆待付款交易紀錄，並立即保留該物品，使其他使用者無法再次預約，同時將該物品從其他販售場次中隱藏，避免重複購買。

+ 使用者須於預約成立後 7 天內完成付款，由負責的 Authority 確認並登記付款成功。物品實際完成取貨時，系統另記錄取貨時間。若交易完成，物品狀態更新為「已售出」；若使用者取消預約或超過付款期限，交易則更新為「已取消」，並由系統重新判斷物品是否可以繼續販售。

+ 販售場次結束不影響已成立且仍有效的預約，使用者仍可在交易期限內完成付款及取貨。對於未售出的物品，系統會根據其他有效販售安排及最長保存期限，決定是否重新安排販售或進入丟棄流程。

+ 若物品類別規定逾期後應丟棄，或可販售物品已達最長保存期限且沒有有效交易，系統會將其更新為「待處分」，由官方機構實際完成處分後再登記為「已處分」。若物品已有有效待付款交易，則允許該交易依原期限繼續處理；交易失敗後再依保存期限決定後續處理方式。

=== 給 Member 的功能

在本系統中，一般使用者可以執行以下功能：

+ *帳號註冊與登入：* 所有人皆可自行註冊帳號並登入，不限臺大教職員生。未登入者可瀏覽公開的拾獲物品資訊及提出認領，但須登入才能使用失物追蹤與逾期物品預約購買功能。

+ *查詢拾獲物品：* 使用者可以瀏覽各官方機構登記的拾獲物品，並依照物品名稱、類別、顏色、拾獲日期及建築物等條件進行篩選，查看物品詳細資訊、目前狀態及負責管理的官方機構。

+ *追蹤遺失物品：* 使用者可以建立多筆個人的遺失物品追蹤條件，設定物品類別、拾獲建築物、關鍵字、顏色及追蹤期限等資訊。物品類別及建築物可以不指定，代表不限制該條件，也可以複選，例如錢包裡有證件時，可同時勾選錢包與證件類別。建築物清單中另有「其他」選項，代表校外或未列在清單中的地點（例如總圖後草地、公館捷運站）；建立追蹤時，介面會以提示文字說明「其他」只涵蓋清單以外的地點，若想不限地點則不要勾選任何建築物。系統會記錄追蹤建立時間、到期時間及目前狀態，並允許使用者手動暫停追蹤。追蹤期限從建立日的隔天開始計算，到期時間為期滿隔日的 00:00（例如 11 月 24 日建立、追蹤 30 天，於 12 月 25 日 00:00 到期），追蹤狀態包含有效（active）、暫停（paused）、到期（expired）及已找到（found）。

+ *接收失物提醒信件：* 系統每天 18:00 自動檢查有效的追蹤條件，依照物品登記時間，找出新登記且符合物品類別、建築物、關鍵字及顏色等條件的拾獲物品。若有符合條件的物品，系統會將同一追蹤條件下的所有符合物品整合為一封電子郵件寄送給使用者，並記錄通知紀錄，避免同一追蹤條件重複通知相同物品。

+ *現場認領物品：* 使用者找到疑似遺失的物品後，可前往系統提供的保管單位提出認領。官方機構核對身分及物品特徵無誤後，交還物品並登記領回資訊，將狀態更新為「已領回」。已註冊的會員可在「我的帳號」頁面產生一次性的認領碼（10 分鐘內有效），於臨櫃認領時出示；官方機構輸入認領碼後，系統即將這筆領回紀錄連結到該會員帳號，並將該會員符合領回物品特徵（如類別、顏色等）的失物追蹤更新為已找到（found）。認領碼只用來連結帳號，並非認領的條件，沒有帳號或未出示認領碼者仍可照常認領；未出示認領碼的會員也可以自行將追蹤標記為已找到。

+ *預約購買逾期物品：* 使用者可以瀏覽官方機構建立的販售場次及商品資訊，在指定時間開始後，以先搶先得的方式預約購買。預約成功後，物品會被保留，使用者須於 7 天內完成付款，並依官方機構安排完成取貨程序。

+ *查看購買與交易狀態：* 使用者可以查看自己的預約購買紀錄，了解交易目前為待付款、已完成或已取消，並確認是否仍在有效付款期限內。即使販售場次已結束，只要預約仍有效，使用者仍可以繼續完成交易程序。


=== 給 Authority 的功能

在本系統中，Authority 為官方機構的管理帳號，代表總圖書館、駐警隊、保健中心及行政大樓等校內單位，可以執行以下功能：

+ *登錄與管理拾獲物品：* 官方機構可以新增拾獲物品資訊，包括物品名稱、類別、顏色、實際拾獲時間、完成登記時間、拾獲建築物、樓層、詳細地點描述及外觀描述，並記錄負責管理的 Authority 帳號、物品目前狀態及狀態更新時間。物品初次登記時，狀態為「招領中」，後續則依認領、逾期、販售或丟棄流程更新。

+ *確認認領與登錄領回紀錄：* 官方機構依據認領者提供的身分、聯絡資料、物品特徵及相關證明，確認其是否為物品所有人。確認無誤後，登錄認領者資料及認領時間，建立成功認領紀錄，並將物品狀態更新為「已領回」；若認領者出示會員的認領碼，一併輸入以連結其帳號。每件物品最多只能有一筆成功認領紀錄，完成認領後不再進入販售或丟棄流程。


+ *管理逾期未領物品：* 系統會根據物品類別的認領期限及逾期處理規則，自動判斷物品是否符合販售或丟棄條件，並透過管理介面分別列出當日可安排上架販售及待丟棄的物品，提醒官方機構進行後續處理。官方機構可依據清單安排販售場次，或於實際處分物品後將物品狀態由「待處分」更新為「已處分」，確保系統紀錄與實際處理情況一致。

+ *設定與管理販售場次：* 官方機構可以建立及管理自己負責的販售場次，設定開始與結束時間，並在場次開始前加入符合條件的物品、設定展示名稱、商品照片及固定售價。場次開始後，系統會鎖定所有刊登資訊，禁止新增物品或修改既有商品資料。

+ *管理預約與販售交易：* 官方機構可以查詢所屬販售場次的預約及交易紀錄，包括購買者、預約時間、商品價格及交易狀態。當使用者成功預約時，系統會將物品保留並更新為「待付款」；官方機構則負責確認付款結果，於付款成功時登記交易完成，並在使用者實際取貨後記錄取貨時間。

+ *處理取消與逾期交易：* 當使用者取消預約或超過 7 天付款期限時，系統會將交易狀態更新為「已取消」。若原販售場次尚未結束且物品仍符合販售條件，則可以恢復原本的刊登；若場次已結束，則須根據其他有效販售安排及保存期限，重新判斷是否可以繼續販售或應進入丟棄流程。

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
    entity((6, 13.3), [sale], name: <sa>, attrs: (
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

`Users` 用來儲存使用者的基本資料，包括使用者 ID、名稱、密碼雜湊值、電話號碼、電子郵件、角色及帳號狀態，並以 `user_id` 作為主鍵。由於 `USER` 是 PostgreSQL 的保留字，此關聯在資料庫中命名為 `users`，以免每次查詢都必須加上引號。帳號採軟刪除設計：使用者刪除帳號時，系統僅將 `status` 更新為 `deleted`，不實際執行 `DELETE`，因此交易、追蹤等參考到使用者的歷史紀錄不會因帳號刪除而消失或失去主人。

`Authorities` 用來記錄遺失物管理單位使用者及其所處的建築物。其中 `user_id` 同時為主鍵及外鍵，參考 `Users` 的主鍵；`building_id` 則參考 `Building` 的主鍵。不同的 Authority 即使在同一棟建築物，仍然是彼此獨立的管理者，不能共用或管理其他 Authority 所建立的販售場次。

`Building` 用來儲存建築物的 ID、名稱及所屬學院或類別（`department`，例如「工學院」「宿舍」「其他」），其中 `BD000`「其他」代表校外或未列在建築物清單中的地點，並以 `building_id` 作為主鍵。

`Type` 用來儲存物品類型及其處理規則，包括類型名稱、最長招領期限及逾期處理方式，並以 `type_id` 作為主鍵。`Sell_rule` 則用來記錄各物品類型適用的販售及棄置規則，其中 `type_id` 同時作為主鍵及外鍵，參考 `Type` 的主鍵。`overdue_action` 的可能值為 `sell`（販售）、`pending`（由管理員逐件決定販售或處分，用於「其他」類）、`discard`（丟棄）、`donate`（捐贈）、`return_to_bank`（交還發卡銀行）及 `send_to_police`（送交警察機關）；`sell` 與 `pending` 類別逾期後進入 `overdue_pending`，其餘進入 `waiting_disposal`。認領期限從物品登記日的隔天開始計算 `max_claim_days` 天，到期時間為期滿隔日的 00:00，例如 11 月 24 日登記、認領期限 30 天的物品，於 12 月 25 日 00:00 逾期。系統於每日 00:00 統一將當日逾期的物品轉為逾期狀態，保管單位每天上班時看到的是一份固定的逾期清單，不會在上班時間陸續冒出新的逾期物品。目前，`Sell_rule` 僅包含 `max_preserve_days`，用來記錄物品自開始由保管單位保管起的最長存放天數。為避免物品因未能順利售出而長期存放，造成保管單位的管理負擔，當物品的存放時間超過此期限時，系統將把此物品的狀態改為待處分（`waiting_disposal`）。

`Item` 是失物招領管理的核心關聯，用來記錄物品名稱、類型、描述、拾獲時間、登記時間、拾獲建築物、樓層、位置描述、負責保管的 Authority，以及目前狀態，並以 `item_id` 作為主鍵。其中 `type_id` 參考 `Type` 的主鍵，`found_building_id` 參考 `Building` 的主鍵，而 `authority_id` 參考 `Authorities` 的主鍵。

`Color` 用來維護系統提供的顏色選項，以 `color_id` 作為主鍵，並以唯一的 `color_name` 儲存顯示名稱。物品與顏色為多對多關係，因此以 `ITEM_COLORS` 關聯記錄物品的顏色，使用 `(item_id, color_id)` 作為複合主鍵；其中 `item_id` 參考 `Item`，`color_id` 參考 `Color`。

`Item_Status` 用來記錄物品的狀態變更歷史，包括物品 ID、狀態更新時間及當時的物品狀態，並以 `(item_id, last_update_time)` 作為複合主鍵。其中 `item_id` 同時作為外鍵，參考 `Item` 的主鍵。`status` 用來記錄物品在不同處理階段的狀態，其可能值及意義如下：
#set list(indent: 4em, body-indent: 0.5em)
- `claiming`：認領期限內（從登記日的隔天起算），等待失主認領。
- `reclaimed`：已被認領（終止）。
- `overdue_pending`：已逾期且類別規則為販售或由管理員決定，等待官方確認上架資訊或改為處分。
- `pending_sale`：已設定上架資訊，等待販售場次開始。
- `selling`：販售場次進行中。
- `pending_payment`：已有購買預約，等待付款及取貨；交易取消或逾期時重新判斷販售或處分。
- `sold`：交易完成（終止）。
- `waiting_disposal`：類別規則為丟棄，或物品未能售出，等待官方實際處分。
- `disposed`：已完成處分，例如丟棄、捐贈、交還銀行或送交警察機關（終止）。
透過此關聯，系統可以保留物品歷次的狀態及其更新時間，追蹤物品從拾獲、認領、販售到最終處理的狀態變化歷程。

當物品被領回時，系統會將領回者的相關資訊及領回時間儲存在 `Item_reclaimed`。此關聯以 `item_id` 作為主鍵及外鍵，參考 `Item` 的主鍵，使每件物品至多對應一筆領回紀錄，並將領回資訊與一般物品資料分開管理。領回者若以認領碼證明自己是會員，`claimant_user_id` 記錄其使用者 ID，參考 `Users` 的主鍵，否則為空值。領回紀錄必須永久保留，與帳號的連結只是輔助資訊，因此若帳號被刪除，此欄位設為空值（`ON DELETE SET NULL`）；由於帳號採軟刪除，實務上不會觸發。

`Member_track` 用來儲存使用者設定的物品追蹤條件，包括追蹤 ID、使用者 ID、建立時間、到期時間及追蹤狀態，並以 `track_id` 作為主鍵，其中 `user_id` 參考 `Users` 的主鍵。每筆追蹤條件必定屬於一位使用者（`user_id` 為 NOT NULL）；若使用者資料列真的被移除，其追蹤條件也會一併刪除（ON DELETE CASCADE），避免留下沒有主人的追蹤。由於一筆追蹤條件可能包含多個物品類別、建築物、關鍵字及顏色，因此將這四項分別拆分為 `TRACK_ITEM_TYPES`、`TRACK_ITEM_BUILDINGS`、`TRACK_ITEM_KEYWORDS` 及 `TRACK_ITEM_COLORS` 四個關聯。

`TRACK_ITEM_TYPES` 以 `(track_id, type_id)` 作為複合主鍵，記錄一筆追蹤條件所涵蓋的物品類別；`TRACK_ITEM_BUILDINGS` 以 `(track_id, building_id)` 作為複合主鍵，記錄涵蓋的建築物；`TRACK_ITEM_KEYWORDS` 以 `(track_id, keyword)` 作為複合主鍵，記錄追蹤關鍵字；`TRACK_ITEM_COLORS` 則以 `(track_id, color_id)` 作為複合主鍵，記錄追蹤顏色。四個關聯中的 `track_id` 均參考 `Member_track` 的主鍵；`TRACK_ITEM_TYPES` 中的 `type_id`、`TRACK_ITEM_BUILDINGS` 中的 `building_id`，以及 `TRACK_ITEM_COLORS` 中的 `color_id`，分別參考 `Type`、`Building` 與 `Color` 的主鍵。當追蹤條件未設定特定物品類別、建築物、關鍵字或顏色時，對應的子關聯不會有該筆 `track_id` 的資料，代表該項條件不受限制。

`Notification` 用來記錄系統產生的物品通知，包括通知 ID、追蹤 ID、物品 ID 及通知日期，並以 `notification_id` 作為主鍵。其中 `track_id` 參考 `Member_track` 的主鍵，而 `item_id` 參考 `Item` 的主鍵。透過這兩個外鍵，系統可以記錄每筆通知所對應的追蹤及符合條件的物品。此外，`(track_id, item_id)` 上設有 UNIQUE 限制，確保同一追蹤條件不會重複通知相同物品。

`Selling_session` 用來記錄販售場次，包括場次 ID、負責該場次的 Authority，以及場次的開始與結束時間，並以 `session_id` 作為主鍵。其中 `authority_id` 參考 `Authorities` 的主鍵，用以識別負責管理該場次的 Authority。每個販售場次均由所屬的 Authority 獨立管理，不同 Authority 之間不能互相管理對方的場次。

`Selling_Item` 用來記錄物品在特定販售場次中的刊登資訊，包括販售名稱、圖片 URL 及價格。此關聯以 `(item_id, session_id)` 作為複合主鍵，其中 `item_id` 參考 `Item` 的主鍵，而 `session_id` 參考 `Selling_session` 的主鍵。此設計可確保同一件物品在同一場次中至多具有一筆刊登紀錄，同時允許同一件物品在不同場次中具有不同的刊登資訊。

`Sales` 用來記錄交易資訊，包括交易 ID、物品 ID、場次 ID、買家 ID、下單時間、取貨時間及交易狀態，並以 `sale_id` 作為主鍵。其中 `buyer_user_id` 參考 `Users` 的主鍵，而 `(item_id, session_id)` 共同參考 `Selling_Item` 的複合主鍵，以確保每筆交易所對應的物品確實刊登於指定場次。由於帳號採軟刪除，正常情況下不會發生刪除 `Users` 資料列的操作；`buyer_user_id` 設為 NOT NULL，並以 ON DELETE RESTRICT 保護交易紀錄，確保每筆交易都找得到買家。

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
      [`max_preserve_days`], [最長存放天數], [`INT`], [], [NOT NULL], [],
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
      [`expires_at`], [追蹤到期時間], [`TIMESTAMPTZ`], [], [NOT NULL], [],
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

若關聯滿足 1NF，且所有非鍵屬性（non-prime attribute）都完全功能相依（fully functional dependency）於每一個候選鍵（candidate key），則滿足 2NF。部分功能相依只可能出現在由多個屬性組成的候選鍵上，因此 `USERS`、`ITEM`、`SALES`、`NOTIFICATION` 等以單一屬性為主鍵的關聯不會有這個問題，需要檢視的是具有複合主鍵的關聯。

`SELLING_ITEM` 以 `(item_id, session_id)` 作為主鍵，其非鍵屬性 `selling_name`、`photo_url` 與 `price` 描述的是「某件物品在某個場次中的刊登內容」。一件物品在某場次未售出後，可以在其他場次以不同的名稱、照片或價格重新上架，這些屬性必須同時由物品與場次決定，而非只由任一決定。反之，只取決於物品的屬性（例如物品名稱）或只取決於場次的屬性（例如場次的開始與結束時間、負責的保管單位）都沒有放在 `SELLING_ITEM`，而是分別保留在 `ITEM` 與 `SELLING_SESSION`，避免形成 $"item_id" -> "name"$ 或 $"session_id" -> "start_time"$ 這類部分相依。

`ITEM_STATUS` 以 `(item_id, last_update_time)` 作為主鍵，唯一的非鍵屬性 `status` 表示物品在某個時間點的狀態，必須由完整的主鍵決定；物品本身的資料則不在此關聯中重複記錄。至於 `ITEM_COLORS` 與三個 `TRACK_ITEM_*` 關聯，所有屬性皆屬於主鍵，沒有非鍵屬性，自然滿足 2NF。

=== 3NF

若關聯滿足 2NF，且沒有任何非鍵屬性遞移相依（transitively dependent）於候選鍵，也就是不存在 $X -> Y -> A$，其中 $Y$ 不是超鍵（superkey）而 $A$ 為非鍵屬性，則滿足 3NF。

在 `ITEM` 中，招領期限與逾期處理方式取決於物品種類，因此 `max_claim_days`、`overdue_action` 存放在 `TYPE`，最長存放天數 `max_preserve_days` 存放在 `SELL_RULE`，`ITEM` 只保留 `type_id`。若將這些規則直接存入 `ITEM`，就會形成 $"item_id" -> "type_id" -> "max_claim_days"$，同一種類的每件物品都重複記錄相同的規則，修改規則時也必須逐筆更新。

同理，建築物的名稱存放在 `BUILDING`，`ITEM` 只以 `found_building_id` 參考。此處需要特別說明的是：`ITEM.found_building_id` 記錄的是物品的拾獲地點，與保管單位所在的建築物 `AUTHORITIES.building_id` 語意不同，因此不構成 $"item_id" -> "authority_id" -> "building_id"$ 的遞移相依。

在販售與追蹤功能中也採取相同原則。`SALES` 不記錄販售名稱與價格，而是以複合外鍵 `(item_id, session_id)` 參考 `SELLING_ITEM` 取得，避免 $"sale_id" -> ("item_id", "session_id") -> "price"$；`NOTIFICATION` 不記錄接收通知的使用者，而是由 `track_id` 經 `MEMBER_TRACK.user_id` 推得，避免 $"notification_id" -> "track_id" -> "user_id"$。

值得注意的是 `ITEM_RECLAIMED`。在領回者為學生時，`claimant_student_id` 非空，而學號可以決定姓名，因此存在 $"item_id" -> "claimant_student_id" -> "claimant_name"$ 的關聯性。因此嚴格來說，此關聯並不滿足 3NF。我們選擇不將領回者拆成獨立的關聯，原因在於此關聯記錄的是「領回當下現場登記的資料」；此取捨的代價是同一位領回者的多筆紀錄之間不保證一致，但保證資料反映記錄當下的實際資訊。同理，`claimant_user_id` 雖然連到會員帳號，紀錄中的姓名與電話仍是現場登記的資料，會員日後修改帳號資料不會改寫當時的紀錄。

=== BCNF

BCNF 要求關聯中每一個非平凡（non-trivial）的功能相依 $X -> Y$，其左方的 $X$ 都必須是超鍵。滿足 3NF 但不滿足 BCNF 的情況，通常發生在關聯具有多個重疊的候選鍵，或某個非鍵屬性決定了主鍵的一部分時。

本系統中具有多個候選鍵的關聯是 `USERS` 與 `TYPE`。`USERS` 的 `user_id`、`phone_number` 與 `email` 皆為候選鍵，因此 $"phone_number" -> "user_name"$ 或 $"email" -> "role"$ 等相依的左方都是超鍵；`TYPE` 的 `type_id` 與 `name` 也都是候選鍵。在具有複合主鍵的關聯中，非鍵屬性也不會反過來決定主鍵的一部分，例如 `SELLING_ITEM` 的 `price` 無法決定 `item_id`，`ITEM_STATUS` 的 `status` 也無法決定 `last_update_time`。因此除了前述的 `ITEM_RECLAIMED` 之外，其餘關聯皆滿足 BCNF。

=== 4NF

若關聯滿足 BCNF，且不存在非平凡的多值相依（multi-valued dependency）$X ->> Y$，其中 $X$ 不是超級鍵，則滿足 4NF。多值相依通常出現在一個關聯同時存放兩組以上彼此獨立的多值資料時。

本系統中最可能出現多值相依的是追蹤條件。一筆追蹤的物品類別、建築物、關鍵字與顏色彼此獨立，若將它們合併存放在單一關聯 `TRACK_CONDITION(track_id, type_id, building_id, keyword, color_id)` 中，就會形成 $"track_id" ->> "type_id" | "building_id" | "keyword" | "color_id"$。此時若一筆追蹤的四項條件各設定兩個值，必須存放所有組合共 $2 times 2 times 2 times 2 = 16$ 列才能正確表達；每新增一個關鍵字，都要再新增與其他條件組合數量相同的列，漏掉任何一列都會使資料表達出錯誤的條件。

因此我們將四者分別拆成 `TRACK_ITEM_TYPES`、`TRACK_ITEM_BUILDINGS`、`TRACK_ITEM_KEYWORDS` 與 `TRACK_ITEM_COLORS`，同樣的條件只需 $2 + 2 + 2 + 2 = 8$ 列。`ITEM_COLORS` 的情況相同，而其他關聯中不存在兩組以上彼此獨立的多值資料，因此本系統的綱要滿足 4NF。

=== 刻意保留的冗餘

如 2.1 所述，`ITEM.current_status` 是為了查詢效率而刻意保留的冗餘。就 `ITEM` 本身而言，$"item_id" -> "current_status"$ 的左方為主鍵，並不違反任何正規式；但此欄位的值可以由 `ITEM_STATUS` 中該物品最新的一筆紀錄推得，屬於跨關聯的冗餘。由於物品列表、追蹤比對與販售篩選都需要頻繁取得物品目前的狀態，若每次都從 `ITEM_STATUS` 找出各物品的最新紀錄，將需要額外的分組與子查詢，因此我們選擇保留此欄位。為了避免兩者不一致，系統在物品狀態變更時，會在同一個 transaction 中新增 `ITEM_STATUS` 紀錄並更新 `ITEM.current_status`。

此外，有兩組資料以不同形式表示同一件事：`USERS.role` 為 `authority` 等同於該使用者存在於 `AUTHORITIES`，`TYPE.overdue_action` 為 `sell` 或 `pending` 也等同於該種類存在對應的 `SELL_RULE`。這兩組資料都不違反功能相依，系統會在新增或修改資料時一併檢查，以維持一致。

== 前端設計

#text(fill: red)[（TODO：說明系統提供哪些功能給每種角色，以及各角色依序執行哪些步驟使用這些功能）]

== 前後端整合與 Client-Server 架構

#text(fill: red)[（TODO：說明哪些部分放在伺服器、哪些放在前端，前後端透過什麼方式溝通與交換資料）]

== NoSQL 資料庫設計

#text(fill: red)[（TODO：說明 NoSQL 資料庫儲存的行為資料、資料庫架構與對應的分析功能）]

= 系統實作

== 資料建置方式

本系統的失物資料以臺大官方公開的失物招領公告為基礎。依〈國立臺灣大學校園遺失物處理要點〉，校內收到遺失物的行政單位應於校園公佈欄公告招領，因此我們以校園公佈欄「失物招領」類別為主要來源（2009 年至 2026 年 11 月），並補充總圖書館失物招領系統（2018 年至 2026 年 11 月）、學生活動中心管理組的一活與二活失物月報（2020 至 2022 年），以及保健中心的失物招領公告。我們以 Python 程式擷取上述公開頁面，排除不屬於校總區的醫學院公告與醫學院圖書館物品後，共取得 11,111 則公佈欄公告；由於各單位的公告格式不一，我們再依各自的格式將公告內文拆解為單件物品，並將民國紀年統一轉換為西元日期，四個來源合計 16,993 件物品。

我們接著以 Python 程式清理資料：合併誤拆成兩筆的物品、刪除無法判讀的資料（共 381 筆，含依專案範圍排除的水源校區與公衛學院），並整理品名；再以名稱、別名與地點描述關鍵字將物品對應到 `BUILDING` 與 `AUTHORITIES`，無法判斷拾獲建築物者依同一保管單位的分布補上，不在清單中的地點則歸為 `BD000`「其他」。

公開公告不含領回與處分結果，因此以下資料依常理生成：近半年補充 540 件物品，讓每個保管單位與建築物都有資料；物品狀態依種類設定領回機率（例如證件、手機高，隨身碟、雨傘低），半年以前未領回者依生命週期逾期並完成處分（`disposed`），近半年約 22% 已領回；領回者約 85% 為學生；另有 174 位會員建立的 262 筆追蹤（其中 12 筆複選了多個物品類別）及對應的通知。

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
      ("item", "17,152", "track_item_colors", "71"),
      ("item_colors", "6,053", "notification", "980"),
      ("item_status", "44,644", "selling_session / selling_item / sales", "1 / 9 / 1"),
    ),
  )),
) <tab:row-counts>

#text(fill: red)[（TODO：販售相關資料表的建置方式與筆數）]

== 重要功能的 SQL／NoSQL 指令

#text(fill: red)[（TODO：至少十個重要功能的指令與說明——至少五個為一般使用者或 Authority 常用功能、至少五個為分析功能，其中至少一個使用 NoSQL）]

=== Admin：新增官方機構帳號

有新的保管單位加入平台時，由 Admin 在管理介面輸入單位名稱、聯絡電話、電子郵件並選擇所屬建築物，後端產生帳號 ID 與初始密碼的雜湊值後執行以下指令：

=== 分析：各種類物品的旺季

我們以 2009 至 2025 年共 17 個完整年度的真實失物資料，計算每個種類在各月份的「旺季指數」，也就是該月件數除以該種類的月平均件數；指數大於 1 代表該月比平均多。指令先依種類與月份分組，再以 window function 計算各種類的總數與月份排名，並列出指數至少 1.3 的月份作為旺季。由於 `found_time` 為 `TIMESTAMPTZ`，月份以臺北時間計算，避免每月 1 日的物品在 UTC 下被算到前一個月。

=== 分析：各種類物品領回的成效

此分析計算各種類物品的領回率與領回所需時間，讓保管單位了解哪些物品容易被領回、哪些物品多半會進入逾期處理。為避免仍在認領期的物品拉低領回率，只納入認領期已結束的物品，也就是目前狀態不是 `claiming` 者；領回所需天數則以登記時間到領回時間計算。指令以 `LEFT JOIN` 保留沒有領回紀錄的物品，再依種類分組計算領回率、平均與中位數天數（`percentile_cont`）及 7 天內領回的比例，最後以 window function `rank()` 依領回率排名。

#code("analysis_reclaim_by_type.sql")

=== 分析：各種類物品賣掉的成效

此分析計算逾期物品上架販售後各種類的售出率、平均價格、總收入與上架後多久售出，作為之後定價與挑選上架物品的參考。每一筆 `SELLING_ITEM` 代表一次上架，以 `LEFT JOIN` 對應該次上架中狀態為 `completed` 的交易，沒有完成交易的上架即為未售出；售出時間以場次開始到下單時間計算。指令以 `FILTER` 只對已售出的上架計算成交價與收入，並以 `ROLLUP` 同時算出各種類與全部的結果。

#code("analysis_sales_by_type.sql")

=== 分析：失物追蹤成效

此分析比較追蹤條件設定的數量（物品類別、建築物、關鍵字、顏色中設定了幾種）與通知、找回的關係。「找回」定義為會員收到通知的物品後來由本人領回，以領回紀錄的 `claimant_user_id` 對應追蹤的會員，與系統將追蹤更新為 `found` 的規則相同。指令以相關子查詢計算每筆追蹤的條件數與通知數，再以 `ROLLUP` 同時算出各組與全體的結果。

#code("analysis_track_effect.sql")


== 效能分析與索引設計

#text(fill: red)[（TODO：針對最複雜、執行最久的指令做了哪些分析與優化，建立了哪些索引、帶來多少效能提升）]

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

我們在預約的 transaction 一開始以 `FOR UPDATE` 鎖住該物品在 `ITEM` 中的列，完整流程如下：

#code("reserve_transaction.sql")

後到的請求在第 1 步等待，直到前一個 transaction commit 才取得鎖。READ COMMITTED 下每個陳述式讀取最新的已 commit 資料，因此它在第 3 步看到前一筆 `pending_payment` 交易，回傳 `409 ITEM_ALREADY_RESERVED`。第 3 步依交易、上架場次與保存期限重新判斷物品狀態，而不只看 `current_status`：場次剛開始時，排程可能尚未把物品從 `pending_sale` 轉為 `selling`，此時這一步會先把物品更新為 `selling` 再繼續預約。

*鎖定單位的選擇。* 我們鎖的是物品（`ITEM` 的一列），而不是上架紀錄 `SELLING_ITEM (item_id, session_id)` 或整個場次：

- 同一件物品可以同時上架在多個場次，「最多一筆有效交易」的限制以物品為單位。若只鎖 `(item_id, session_id)`，從不同場次預約同一件物品的請求不會互相等待，仍會重複售出。
- 鎖單一物品不影響其他物品：同一場次中不同物品的預約可以同時進行，不需要鎖整個場次或整張表。
- 取消、確認付款、付款逾期與排程變更物品狀態時，也都先鎖同一列，同一件物品的所有狀態變更因此依序執行。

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

作為對照，腳本另以兩條資料庫連線 A、B 依固定順序交錯預約同一件物品，比較有無 `FOR UPDATE` 的差異（@tab:concurrency-control）。為了讓交錯的順序固定，預約簡化為「讀物品狀態，若為 `selling` 就寫入交易」兩步，寫入的 SQL 與上述第 5 步相同。沒有 row lock 時，B 依據過時的狀態通過檢查，同一件物品出現兩筆 `pending_payment` 交易；加上 `FOR UPDATE` 後，B 等到 A commit 才讀到物品狀態，因此放棄預約。

#figure(
  kind: table,
  caption: [兩個 transaction 交錯預約同一件物品],
  rtable((
    header: ("步驟", "沒有 FOR UPDATE", "有 FOR UPDATE"),
    rows: (
      ([1. A 讀物品狀態], [`selling`], [`selling`，A 鎖住物品]),
      ([2. B 讀物品狀態], [`selling`], [等待 A 的鎖]),
      ([3. A 寫入交易並 commit], [成功], [成功，B 取得鎖並讀到 `pending_payment`]),
      ([4. B], [寫入交易並 commit], [已被預約，rollback]),
      ([有效交易筆數], [2（錯誤）], [1]),
    ),
  ), mono-body: false),
) <tab:concurrency-control>

= 分工資訊

#text(fill: red)[（TODO：每位組員負責專案中的哪些項目）]

= 專案心得

#text(fill: red)[（TODO：每位組員各自的心得）]
