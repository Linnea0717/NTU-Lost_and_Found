# NTU-Lost_and_Found

NTU Lost & Found：臺大整合式失物招領平台（資料庫管理 115-1 期末專案，第一組）。

## 資料庫

- 關聯式資料庫：PostgreSQL（Supabase），schema 在 `db/schema.sql`
- NoSQL：MongoDB Atlas，資料庫 `lost_and_found`，collection `user_event`（使用者行為紀錄：`search` 搜尋、`view_listing` 瀏覽販售商品）

### 建置

```bash
pip install -r requirements.txt   # 匯入 PostgreSQL 另需 psql
cp db/.env.example db/.env   # 填入 DATABASE_URL 與 MONGODB_URI
```

1. 在 PostgreSQL 執行 `db/schema.sql` 建表
2. 匯入資料（備份檔即 `data/db_csv/`，會先清空所有資料表再整批匯入）：
   ```bash
   ./db/import_csv.sh
   ```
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
cp .env.example .env               # 填入 DATABASE_URL 等設定
uvicorn backend.app.main:app --reload
```

開啟 http://localhost:8000/ 即為前端頁面，API 文件在 http://localhost:8000/docs。

測試與型別檢查（repo 根目錄）：

```bash
pytest
mypy
```
