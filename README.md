# NTU-Lost_and_Found

NTU Lost & Found：臺大整合式失物招領平台（資料庫管理 115-1 期末專案，第一組）。

## 資料庫

- 關聯式資料庫：PostgreSQL（Supabase），schema 在 `db/schema.sql`
- NoSQL：MongoDB Atlas，資料庫 `lost_and_found`，collection `user_event`（使用者行為紀錄：`search` 搜尋、`view_listing` 瀏覽販售商品）

### 建置

```bash
pip install -r requirements.txt   # 匯入 PostgreSQL 另需 psql
cp .env.example .env   # 填入 DATABASE_URL 與 MONGODB_URI
```

1. 在 PostgreSQL 執行 `db/schema.sql` 建表
2. 匯入資料（備份檔即 `data/db_csv/`，會先清空目標資料庫的所有資料表再整批匯入）。匯入目標必須以參數指定，例如 `.env` 的 `DATABASE_URL`：
   ```bash
   ./db/import_csv.sh "$(grep '^DATABASE_URL=' .env | cut -d= -f2-)"
   ```
   本機 Docker 的資料庫在首次啟動時已自動匯入（見「本機資料庫」），不需執行這一步。
3. 匯入 MongoDB 使用者行為紀錄並建立索引：
   ```bash
   python nosql/import_user_events.py
   ```

### 資料來源

物品資料取自臺大公開的失物招領公告（校園公佈欄、總圖失物招領系統、學生活動中心、保健中心），經清理後匯入；領回、處分、追蹤與搜尋紀錄等無法公開取得的資料依常理生成。`data/db_csv/` 為 PostgreSQL 各資料表的資料，`data/user_events.jsonl` 為 MongoDB 的使用者行為紀錄。

### NoSQL 分析範例

近 30 天搜尋結果為 0 的熱門關鍵字與種類：

```bash
mongosh "$MONGODB_URI/lost_and_found" nosql/analysis.js
```

## 後端

FastAPI，同時提供 `frontend/` 的靜態頁面與 `/api/*`，前後端同源。

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env               # 填入 DATABASE_URL、JWT_SECRET 與 CLAIM_CODE_SECRET（各為至少 32 bytes 的隨機字串）等設定
uvicorn backend.app.main:app --reload
```

開啟 http://localhost:8000/ 即為前端頁面，API 文件在 http://localhost:8000/docs。

後端啟動後自動執行排程（`api.md` 第 9 節）：每分鐘執行販售排程（`start_sessions`、`end_sessions`、`expire_sales`），每日 00:00 執行 `expire_tracks`、`overdue_items`，每日 18:00 執行 `notify_tracks`；`.env` 設 `SCHEDULER_ENABLED=false` 可關閉。`notify_tracks` 在 `.env` 設定 `SMTP_*` 時寄出通知信，未設定時只把信件內容印在後端 log。Admin 可以 `POST /api/admin/jobs/{job_name}/run` 立即執行一次；`APP_ENV=local` 時可帶 `now` 假設目前時間，例如 demo 付款逾期而不必等 7 天。

### 本機資料庫

`docker-compose.yml` 提供與 Supabase 同版的 PostgreSQL 17，首次啟動時以 `db/schema.sql` 建表並匯入 `data/db_csv/`：

```bash
docker compose up -d --wait
```

| 資料庫 | 用途 |
| --- | --- |
| `lostfound_seed` | 匯入後的範本，不直接連線 |
| `lostfound` | 本機開發，`.env` 的 `DATABASE_URL` 設為 `postgresql://postgres:postgres@localhost:5433/lostfound` |
| `lostfound_test` | 整合測試，每次執行 pytest 時從範本重建 |

- 把 `lostfound` 重設為匯入後的狀態：`./db/local/reset.sh`
- `db/schema.sql` 或 `data/db_csv/` 變動後重新初始化：`docker compose down -v && docker compose up -d --wait`

### 測試

```bash
pytest   # 單元測試；設定 TEST_DATABASE_URL 時另外執行 backend/tests/integration 的整合測試
mypy     # 型別檢查
```

整合測試連本機資料庫，`TEST_DATABASE_URL` 寫在 `.env` 或環境變數，例如 `postgresql://postgres:postgres@localhost:5433/lostfound_test`。只接受本機位址，每次執行會刪除並重建該資料庫。

### 併行預約展示

多個 Member 同時預約同一件物品，只有一人成功（報告 3.4）。先啟動後端，再於另一個終端機執行：

```bash
python -m backend.scripts.concurrency_demo --buyers 20   # 後端不在 http://localhost:8000 時加 --base-url
```

腳本連 `.env` 的 `DATABASE_URL`（須與後端相同，只接受本機），建立進行中的場次與上架物品後同時送出預約請求，檢查 DB 中恰好一筆有效交易，結束時刪除建立的場次、物品與交易；Member 帳號 `race-demo-001@ntu.edu.tw` 起保留並重複使用。另以兩條 DB 連線交錯執行預約的 SQL，對照沒有 `FOR UPDATE` 時產生兩筆有效交易。
