# 待討論的事項

2026-11-25 整理。

## 1. 顏色清單

> Peggy: A or C 應該都行，洗資料基本上也是叫 AI 做，人工看一看而已
> 
> 方: 前端要做選單的話感覺多建一張表維護現存 color 比較好，這樣可以直接跟後端拿目前那張表有哪些顏色就好

現況：

- `item_colors` 有 225 種不同值，同色不同寫法很多（`黑`／`黑色`、`粉紅色`／`粉色`／`粉紅`、`黑紅色`／`紅黑色`）。
- 17,139 件物品中有 11,548 件沒有顏色。
- `track_item_colors` 的 `透明色`、`暗黑色`、`條紋色` 在物品端寫作 `透明`、`暗黑`、`條紋`，以字串相等比對會漏通知。
- API 規格寫「顏色清單由後端定義，寫入時驗證必須在清單內」，清單內容尚未決定。

| 作法 | 優點 | 缺點 |
| --- | --- | --- |
| A. 固定清單約 12～15 色，舊資料清洗成清單內的值 | 篩選與追蹤比對準確；前端下拉選單單純 | DB 組要寫對照表重洗 `item_colors`、`track_item_colors`；雙色（`黑紅色`）要拆成兩筆 |
| B. 固定清單，舊資料不清洗 | 不必動資料 | 以顏色篩選或追蹤時大量漏掉舊物品，demo 時看得出來 |
| C. 新增 `color` 查找表，`item_colors.color`、`track_item_colors.color` 加 FK | DB 層保證值域；報告的正規化章節有內容可寫 | 改 schema（第 18 張表）；清洗工作同 A |
| D. 不限制值域，比對時正規化（例如去掉「色」字） | 不需要清單 | 規則補不完，`粉色`／`粉紅` 這類仍對不上 |

建議：A。清單可以從 MongoDB `search` 紀錄實際用到的 10 色（`黑色`、`白色`、`灰色`、`銀色`、`紅色`、`粉紅色`、`藍色`、`深藍色`、`綠色`、`咖啡色`）出發，再補 `透明`、`黃`、`橘`、`紫`、`金`。

## 2. 領回紀錄與會員帳號的對應

> Peggy: 我們當初設計的時候好像是想說可以讓使用者要設定手機號碼的時候要收驗證碼，但這裡的 B 看起來也行，之前的想法是盡量減少管理員的工作。
> 
> 方: 感覺 B 不錯，應該可以用簽章就好這樣後端驗證後，可以直接拆出 `user_id` 去資料庫撈他的 track 然後比對看這個物品有沒有符合他的 track

現況：「找回紀錄」（`GET /api/me/reclaimed`）與「登記領回時自動把追蹤設為 `found`」都以 `users.phone_number` 比對 `item_reclaimed.claimant_phone_number`。電話沒有驗證，會員可以在 `PUT /api/me` 把電話改成別人的，進而看到對方找回了哪些物品，或讓對方的追蹤被結束。

電話比對不保留：任何人只要改自己的電話，就能影響別人的追蹤。只登記 member ID 也不行，因為報出別人的 ID 一樣能冒用。

以下兩個作法擇一。

### 作法 A：拔掉自動比對，會員手動結束追蹤

- 登記領回只記錄認領者資料，不再比對帳號、不再自動結束追蹤。
- 會員找回物品後，自己把追蹤設為 `found`：`PUT /api/me/tracks/{track_id}/status` 除了 `paused`、`active`，也接受 `found`。
- 移除 `GET /api/me/reclaimed`。「我的帳號」頁若要顯示找回紀錄，改列出自己標為 `found` 的追蹤（`GET /api/me/tracks?status=found`），不需要新 API。
- Schema 不變；既有 35 筆 `found` 的追蹤照常顯示。

| 優點 | 缺點 |
| --- | --- |
| 沒有任何比對，漏洞消失 | 沒做到 proposal 承諾的「領回時自動停止追蹤」，報告要說明修改理由 |
| 工作量最小：後端只放寬一個狀態值，前端多一個「已找回」按鈕 | 找回紀錄只剩會員自己標記的追蹤，看不到是哪件物品、何時領回 |
| 不改 schema，不用 DB 組配合 | 會員忘記標記時，追蹤會繼續寄通知直到到期 |

### 作法 B：一次性認領碼

流程：

1. 會員在 App「我的帳號」頁按「臨櫃認領」，畫面顯示認領碼（附 QR code），10 分鐘內有效。
2. 認領者到櫃台，Authority 照常核對學生證與物品特徵，登記姓名、電話、學號、證件末四碼。
3. 認領者出示認領碼時，Authority 一併輸入；後端驗證有效後把該會員寫入 `claimant_user_id`，並把該帳號中符合物品特徵的追蹤設為 `found`。

沒有帳號、不知道這個 App、或當下沒帶手機的人照常認領，`claimant_user_id` 留空；認領碼只用來把領回紀錄連到帳號，不是認領的條件。沒出示認領碼的會員，可以自己把追蹤設為 `found`（同作法 A）。

認領碼的驗證方式：

| 方式 | 作法 | 優點 | 缺點 |
| --- | --- | --- | --- |
| 簽章 | 畫面顯示 `user_id` 與 6 位碼；6 位碼是後端以密鑰對 `user_id` 與 10 分鐘時間區間計算的 HMAC。Authority 兩者都輸入，後端重算比對 | 不需儲存任何狀態，不需額外服務 | Authority 要多輸入 `user_id`（照畫面抄或掃 QR code）；有效期內可重複使用，但只能綁到同一個會員，沒有實際危害 |
| Redis | 後端產生隨機 6 位碼，存入 Redis（`碼 → user_id`，TTL 10 分鐘），使用後刪除 | Authority 只輸入 6 位碼；可做到一次性使用 | 多一個服務要安裝與說明，README 與 Docker Compose 都要加 |

Schema 與 API 變更：

- `item_reclaimed` 新增 `claimant_user_id VARCHAR(10) NULL`，FK `users(user_id)`，ON DELETE SET NULL：領回紀錄必須永久保留，與帳號的連結只是輔助資訊；`users` 採 soft delete，實務上不會觸發。需 DB 組同意。
- 舊資料以電話一次性補上 `claimant_user_id`（目前有 35 筆對得到會員），之後不再以電話比對：

  ```sql
  UPDATE item_reclaimed r
  SET claimant_user_id = u.user_id
  FROM users u
  WHERE u.phone_number = r.claimant_phone_number
    AND u.role = 'member';
  ```

- 新增 `POST /api/me/claim-code`（Member）：產生認領碼。
- `POST /api/authority/items/{item_id}/reclaim` 的 request 新增選填的 `claim_code`（簽章方式另加 `claimant_user_id`）；無效或過期回 `422 CLAIM_CODE_INVALID`。
- `GET /api/me/reclaimed` 改以 `claimant_user_id` 查詢。

| 優點 | 缺點 |
| --- | --- |
| 保留 proposal 的「自動停止追蹤」與找回紀錄 | 工作量中等：一支產生認領碼的 API、登記領回多驗一個欄位、前端一個顯示認領碼的畫面與一個輸入框 |
| 由認領者當場出示，比對可信 | 改 schema，需要 DB 組配合 |
| 報告可作為「發現漏洞並改進」的例子 | 會員要在櫃台打開 App |

## 3. 資料量擴充

> meander: 我是覺得這個完全可以之後再想
>
> Peggy: 效能分析應該可以本機灌資料做就好，supabase 免費量沒辦法到那麼多筆
>   
> 方：我也覺得效能分析本機處理

現況：`item` 17,139 筆、`item_status` 約 4.5 萬筆。課程規格寫效能分析「應該會需要幾百萬筆」資料，此項屬於「資料庫效能與實作」15 分。

| 作法 | 優點 | 缺點 |
| --- | --- | --- |
| A. `item`、`item_status` 擴充到百萬筆，放在 Supabase | 系統與分析用同一份資料，最符合規格 | Supabase 免費方案資料庫上限約 500 MB（需確認目前方案）；粗估 100 萬筆 `item`、300 萬筆 `item_status` 加 index 可能超過 |
| B. Supabase 維持現有規模，另在本機 PostgreSQL 灌百萬筆做效能分析 | 雲端容量不受影響；可以放心反覆建立、刪除 index 做比較 | 報告要說明分析環境與系統環境不同 |
| C. 只擴充到 10～30 萬筆 | 免費方案放得下 | index 效果仍不明顯，說服力不足 |
| D. 不擴充 | 不需額外工作 | 規格要求的效能分析難以呈現 |

建議：先確認 Supabase 方案與目前用量，再於 A、B 之間選擇。

## 4. `item` 的 index

> meander: 可能要等後端這邊定好 api 才知道確切需要哪些 index
>
> Peggy: `(current_status, record_time DESC)` 感覺會需要，其他要等拿資料測試
> 
> 方：我們想說等 schema 確定不動之後再開始處理資料庫效能的東東

現況：`item` 除 PK 外沒有任何 index。

候選 index 與對應查詢：

| index | 對應查詢 |
| --- | --- |
| `item (current_status, record_time DESC)` | 遺失物列表預設條件：`claiming`，依登錄時間新到舊 |
| `item (found_building_id, record_time DESC)` | 地圖點選建築物 |
| `item (type_id, record_time DESC)` | 依類別篩選 |
| `item_colors (color, item_id)` | 依顏色篩選 |
| `item (authority_id, current_status)` | Authority 物品管理頁、逾期處理清單 |
| `pg_trgm` GIN（`name`、`description`） | 關鍵字搜尋 `ILIKE '%傘%'` |

待決定：

- 建立哪些 index，由誰以 `EXPLAIN ANALYZE` 做建立前後的比較。
- 報告挑哪一條「最複雜、執行時間最長」的查詢做優化分析。
- `pg_trgm` 對 3 個字以下的關鍵字幾乎用不到 index，而中文關鍵字常只有 1～2 個字。可比較 `pg_bigm` 或全文檢索，作為報告中的取捨討論。

## 5. 開發與繳交的資料庫環境

> Peggy: Docker Compose 應該可以給 DB 包，目前 Database 分枝有 db/schema.sql、匯入腳本。其他感覺問助教。
> 
> 方：記得問助教雲端服務的 env 怎麼給他們或是把他們加進 project，他們有沒有要真的跑 code 之類的

現況：

- 所有人共用雲端的 Supabase 與 MongoDB Atlas。測試會污染共用資料，例如測搶購時建立的交易，或以假設時間執行排程，會把一批物品轉成 `overdue_pending`。
- Schema 變更直接在 Supabase SQL Editor 執行，repo 裡沒有 schema 檔；`supabase_migrations` 只記錄到 2026-11-19，之後的變更（`user_id` 改 `VARCHAR`、電話 CHECK、`track_item_types`）都沒有紀錄。
- GitHub 必須附資料庫備份檔。

規劃：

1. **Schema 進 repo**：目前的 schema 匯出成 SQL 檔放進 repo；之後每次變更都另寫一個 SQL 檔進 repo，本機與雲端執行同一份。
2. **本機開發環境**：Docker Compose 啟動 PostgreSQL 與 MongoDB，以 repo 裡的 schema 檔與備份檔建立資料。開發時在本機測試，功能確認後再連雲端做整合測試與 demo。本機也可灌入大量資料做效能分析。
3. **繳交**：詢問助教要連雲端，還是用備份檔還原。不論答案為何，都附上備份檔與 Docker Compose，作為連不上雲端時的備案。

待決定：

- Docker Compose 由後端還是 DB 組負責。
- 若助教要連雲端：金鑰如何交給助教；Supabase 免費專案閒置約一週會被暫停，繳交後到批改期間由誰定期喚醒。
- R2 照片在本機環境仍需金鑰；沒有金鑰時前端顯示預設圖。

## 6. 公開搜尋開放哪些物品狀態

> Peggy: 我覺得可以預設搜尋只顯示 `claiming` 就好，我們之前的設定是 `overdue_pending` 不能領回。可以加進階搜尋讓使用者查 `reclaimed`，但其他狀態感覺就沒必要給大家看？我看一般的失物招領系統也不會寫之前被丟掉的東西，而且照目前的設定所有東西的保存期限都是半年，照理說不會要找那麼久之前的東西吧？
> 
> 方: 我也覺得可以預設 `claiming` 然後進階搜尋 `reclaimed`

現況：

- API 規格目前允許公開搜尋所有 `current_status`，`status` 不帶時不限狀態。
- MongoDB 既有的 `search` 紀錄等同只搜尋 `claiming`：不帶條件的搜尋 `result_count` 為 1,021–1,035，接近 `claiming` 的物品數；`filters` 也沒有記錄狀態條件。
- 物品在 `claiming` 與 `overdue_pending` 時都可以登記領回，因此不論採用哪個方案，這兩種狀態都必須搜尋得到。

決定開放範圍後，後端與 NoSQL 資料依同一規則：DB 組依規則重新產生 `result_count`，並視方案記錄 `filters.statuses`。

| 方案 | 開放的狀態 | 前端預設 | 優點 | 缺點 |
| --- | --- | --- | --- | --- |
| A. 只開放可領回的物品 | `claiming`、`overdue_pending` | 不需要狀態篩選器 | 最單純，公開搜尋只回答「還能不能領回」；`overdue_pending` 只有 44 件，既有資料幾乎不用改 | 失主查不到物品已被領走或已處置，可能以為還沒被撿到 |
| B. 可領回加上已結案 | A 加上 `reclaimed`、`disposed` | `claiming`、`overdue_pending` | 失主能確認物品已被領走或已處置，不必空等 | 要重新產生資料並記錄 `filters.statuses`；公開了「某件物品已被領走」（不含領回者資料） |
| C. 全部開放 | 全部 9 種 | `claiming`、`overdue_pending` | 最透明，API 不需額外限制 | 販售中的物品（`pending_sale` 至 `sold`）已在販售頁呈現，混在失物搜尋中容易混淆；要重新產生資料並記錄 `filters.statuses` |

不論採用哪個方案：

- 物品詳情 `GET /api/items/{item_id}` 套用相同限制，不開放的狀態回 `404`，避免列表看不到、以 ID 卻查得到。
- 方案 B、C 的每筆 `search` 紀錄都寫入 `filters.statuses`；方案 A 不需要此欄位。
