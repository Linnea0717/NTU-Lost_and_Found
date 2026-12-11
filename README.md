# NTU Lost & Found：臺大整合式失物招領平台

資料庫管理（115-1）期末專案，第一組：方婷、劉羿岑、簡立佩、李贊韻。

臺大的失物招領資訊分散在總圖、駐警隊、學生活動中心、各系館等單位。本系統把各單位登記的拾獲物品集中在同一個網站，並提供逾期物品的販售功能：

- **訪客／會員**：依地點、類別、顏色、關鍵字搜尋拾獲物品；會員可以設定失物追蹤，有符合的新物品時收到通知信，也可以預約購買逾期物品（先搶先得，7 天內付款）。
- **保管單位（Authority）**：登錄拾獲物品、登記領回、處理逾期物品（販售或處分）、建立販售場次並確認付款與取貨。
- **系統管理員（Admin）**：維護物品類別的期限與處理規則、建築物與類別資料、帳號管理、查看全校物品與交易紀錄。

| 元件 | 技術 |
| --- | --- |
| 前端 | HTML／CSS／JavaScript（`frontend/`），由後端一併提供 |
| 後端 | Python 3.12、FastAPI（`backend/`），REST API + JWT |
| 關聯式資料庫 | PostgreSQL 17（交易資料，19 張表） |
| NoSQL 資料庫 | MongoDB（使用者行為紀錄：搜尋、瀏覽販售商品） |

## 安裝與執行

只需要安裝 [Docker Desktop](https://www.docker.com/products/docker-desktop/)（含 Docker Compose），以及用來產生密鑰的 Python 3。

1. 下載專案：

   ```bash
   git clone https://github.com/Linnea0717/NTU-Lost_and_Found.git
   cd NTU-Lost_and_Found
   ```

2. 建立設定檔，並自動填入兩組登入用的隨機密鑰（`JWT_SECRET`、`CLAIM_CODE_SECRET`）：

   ```bash
   cp .env.example .env
   python3 -c "import re,secrets;p='.env';s=open(p).read();s=re.sub(r'^(JWT_SECRET|CLAIM_CODE_SECRET)=$',lambda m:m.group(1)+'='+secrets.token_urlsafe(32),s,flags=re.M);open(p,'w').write(s)"
   ```

3. 啟動資料庫與網站。第一次啟動會自動建立 PostgreSQL 資料表、匯入全部資料，並在本機 MongoDB 匯入使用者行為紀錄（`data/user_events.jsonl`，約 2.6 萬筆）：

   ```bash
   docker compose up -d --build --wait
   ```

4. 開啟 <http://localhost:8001>，用下方的示範帳號登入。API 文件在 <http://localhost:8001/docs>。

停止服務：`docker compose down`。若要清空資料、回到初始狀態：`docker compose down -v` 後再執行第 3 步。

### 選用功能

以下功能需要外部服務的金鑰，未設定時網站其他部分照常運作（MongoDB 不需要金鑰，預設使用 Docker 啟動的本機 MongoDB）：

| `.env` 變數 | 用途 | 未設定時 |
| --- | --- | --- |
| `R2_*` | 上傳販售商品照片到 Cloudflare R2 | 無法上傳新照片（既有照片仍可顯示） |
| `SMTP_*` | 寄送失物追蹤通知信 | 信件內容只印在後端 log（`docker compose logs web`） |

改完 `.env` 後執行 `docker compose up -d` 套用。

## 資料庫備份檔

| 檔案 | 內容 |
| --- | --- |
| `db/lostfound.backup` | PostgreSQL 完整備份（`pg_dump -Fc`，含 schema 與 19 張表的資料），內容同下兩列 |
| `db/schema.sql` | PostgreSQL 建表指令（含 constraint、index） |
| `data/db_csv/` | PostgreSQL 19 張表的完整資料（CSV），用 `db/import_csv.sh` 匯入 |
| `data/user_events.jsonl` | MongoDB `user_event` collection 的資料，用 `nosql/import_user_events.py` 匯入 |

Docker 啟動時會自動匯入 PostgreSQL 的部分。若要匯入到其他 PostgreSQL（會先清空所有資料表）：

```bash
psql "<連線字串>" -f db/schema.sql
./db/import_csv.sh "<連線字串>"
```

或用備份檔還原到一個空的資料庫（需 PostgreSQL 17 以上的 `pg_restore`）：

```bash
createdb lostfound
pg_restore --no-owner -d lostfound db/lostfound.backup
```

MongoDB 的部分也會在 Docker 第一次啟動時自動匯入（`nosql/mongo-init.sh`：匯入 `user_event` collection 並建立索引），之後網站上的搜尋、瀏覽販售商品會繼續寫入新的紀錄。查看資料與執行 NoSQL 分析：

```bash
docker compose exec mongo mongosh lost_and_found --eval "db.user_event.countDocuments()"   # 筆數
docker compose exec mongo mongosh lost_and_found /repo/nosql/analysis.js                  # 分析：近 90 天搜不到的熱門關鍵字
```

也可以用 MongoDB Compass 等工具連 `mongodb://localhost:27018/` 瀏覽。若要重新匯入行為紀錄，同樣執行 `docker compose down -v` 後再啟動（PostgreSQL 也會一起回到初始狀態）。改用 MongoDB Atlas 時，把 `.env` 的 `MONGODB_URI` 換成 Atlas 的連線字串，再執行 `pip install -r requirements.txt && python nosql/import_user_events.py` 匯入。

物品資料取自臺大公開的失物招領公告（校園公佈欄、總圖失物招領系統、學生活動中心、保健中心）；領回、販售、追蹤、搜尋紀錄等無法公開取得的資料依常理生成。

## 示範帳號

所有帳號由登入頁（右上角「登入」）登入，系統依角色自動進入對應頁面。

| 角色 | 名稱 | 帳號 | 密碼 |
| --- | --- | --- | --- |
| Admin | 系統管理員 | `found-lost-admin@ntu.im` | `K7mQ2vN9pL4x` |
| Authority | 總圖行政組 | `libexe@ntu.edu.tw` | `N8qT5wB3jL6m` |
| Authority | 總圖一樓服務台 | `tul@ntu.edu.tw` | `F4xQ9mL2vK7n` |
| Authority | 管理學院一號館（管一） | `manage.0043@ntu.edu.tw` | `Z6mH3qV8xB5n` |
| Authority | 管理學院二號館（管二） | `manage@ntu.edu.tw` | `Y4rP7wK2nC9x` |
| Authority | 駐警隊 | `police@ntu.edu.tw` | `V3mK7qP2xN8w` |
| Authority | 第二學生活動中心（二活） | `acenter.0012@ntu.edu.tw` | `M9vC4kR7xP2j` |
| Member | 曾郁婷 | `yuting1218@example.com` | `W4vL8qW2mN6x` |
| Member | 林詩涵 | `shihan1224@example.com` | `C6mN2vP8xL4q` |
| Member | 方品妍 | `pinyan1149@example.com` | `M7qW3nR9xP5k` |

三位會員都有追蹤、領回或購買紀錄。也可以在網站上自行註冊新會員。

## 使用示例

1. **搜尋失物（不用登入）**：在「依地點搜尋」點地圖上的「總圖書館」，或在「拾獲物清單」用關鍵字「耳機」搜尋，點進物品可以看到保管單位與狀態。
2. **失物追蹤（會員）**：登入會員，在「失物追蹤」新增條件（例如類別「錢包」、地點「管一」）。保管單位之後登記符合的物品時，系統會在每天 18:00 寄出通知。
3. **登錄與領回（保管單位）**：登入總圖行政組，在「拾獲物管理」新增一筆拾獲物品，或對物品「登記領回」。會員可在右上角姓名進入的個人頁面「產生認領碼」，領回時輸入就會連結到會員帳號。
4. **處理逾期物品（保管單位）**：總圖行政組的「逾期待處理」列出可上架販售的物品，可以在「拍賣會」建立場次並加入物品；「待丟棄」列出要處分的物品。
5. **搶購與併行控制（兩個會員）**：「拍賣會」中的 `SESSION49001`（總圖一樓服務台，開放到 2027/1/6）目前可以購買。用一般視窗和無痕視窗分別登入兩位會員，同時預約同一件商品，只有一人會成功，另一人會看到商品已被預約。
6. **確認付款（保管單位）**：登入總圖一樓服務台，在「交易」確認付款，物品變成「已售出」。
7. **系統管理（Admin）**：在「保存天數」調整各類別的規則，在「使用者管理」新增保管單位帳號、停用帳號或重設密碼，在「管理總覽」查看全校物品與交易。

## 專案結構

```
backend/    FastAPI 後端（API、交易與併行控制、排程）
frontend/   前端頁面
db/         schema.sql、資料匯入腳本、本機資料庫初始化
data/       資料庫備份檔（db_csv/、user_events.jsonl）
nosql/      MongoDB 匯入與分析腳本
analysis/   效能分析（索引設計）的指令與結果
docs/       API 規格（api.md）、期末報告原始檔與簡報素材
```

## 開發者說明

以下不需要 Docker 架設網站時才用得到。

### 不用 Docker 執行後端

需要 Python 3.12 以上，PostgreSQL 可以用 `docker compose up -d --wait postgres` 只啟動資料庫：

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn backend.app.main:app --reload    # http://localhost:8000
```

`.env` 的 `DATABASE_URL` 預設連本機 Docker 的 `postgresql://postgres:postgres@localhost:5433/lostfound`。本機資料庫另有 `lostfound_seed`（匯入後的範本）與 `lostfound_test`（整合測試用）；`./db/local/reset.sh` 可把 `lostfound` 重設為匯入後的狀態。

### 排程與手動觸發

後端啟動後自動執行排程（`docs/api.md` 第 9 節）：每分鐘處理販售場次開始、結束與付款逾期；每日 00:00 處理追蹤到期與物品逾期；每日 18:00 寄送追蹤通知。`.env` 設 `SCHEDULER_ENABLED=false` 可關閉。

Admin 可在 API 文件（`/docs`，按 Authorize 貼上登入取得的 token）呼叫 `POST /api/admin/jobs/{job_name}/run` 立即執行一次排程；`APP_ENV=local` 時可帶 `now` 假設目前時間，例如 `{"now": "2026-12-20T00:00:00+08:00"}`。

### 測試

```bash
pytest   # 設定 TEST_DATABASE_URL（例如 postgresql://postgres:postgres@localhost:5433/lostfound_test）時另外執行整合測試
mypy
```

### 併行預約展示腳本

```bash
python -m backend.scripts.concurrency_demo --buyers 20   # 後端不在 http://localhost:8000 時加 --base-url
```

建立進行中的場次後，讓 20 個會員同時預約同一件物品（同一場次、物品同時上架在兩個場次、取消後再搶一次三種情境），每一輪都應只有 1 人成功、其餘收到 409，資料庫中恰好一筆有效交易。另以兩條資料庫連線交錯執行預約的 SQL 作為對照：拿掉 `FOR UPDATE` 時，第二人也通過狀態檢查，INSERT 由 partial unique index `sales_one_active_per_item` 擋下；保留時，第二人等到鎖後讀到 `pending_payment` 而放棄。兩種情況資料庫中都只有一筆有效交易。
