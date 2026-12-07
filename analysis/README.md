# 效能分析（報告 3.3）的重現步驟

| 檔案 | 內容 |
|---|---|
| [`perf_search_items.sql`](perf_search_items.sql) | 所有測量用的查詢（Q01 到 Q21）與寫入成本測試（W1、W2） |
| [`perf_results.md`](perf_results.md) | 報告各表格的原始數字與測試條件 |
| `README.md` | 本檔，重現步驟 |

相關檔案：

- 放大資料的產生程式：[`data/perf_csv/generate_perf_data.py`](../data/perf_csv/generate_perf_data.py)（CSV 約 290 MB，已列入 `.gitignore`，需自行產生）。
- 最終索引：[`docs/LostAndFound_report/assets/code/indexes.sql`](../docs/LostAndFound_report/assets/code/indexes.sql)。

## 需求

- PostgreSQL 18 與 `psql`（以下以本機 `localhost:5432`、使用者 `postgres` 為例，密碼用環境變數 `PGPASSWORD` 提供）。
- Python 3（執行資料產生程式）與 PowerShell。

```powershell
$env:PGPASSWORD = '<你的密碼>'
$env:PGCLIENTENCODING = 'UTF8'
```

## 1. 產生放大資料

在專案根目錄執行（約 40 秒）。亂數種子固定，重跑結果相同。

```powershell
python data\perf_csv\generate_perf_data.py
```

產生四個 CSV（只含新增的列）：`06_item.csv`、`07_item_colors.csv`、`08_item_status.csv`、`09_item_reclaimed.csv`。

## 2. 建立資料庫並匯入

先建立資料庫與資料表，匯入 `data/db_csv`（原始資料，匯入方式見專案根目錄 `README.md` 的 `db/import_csv.sh`），再匯入 `data/perf_csv`（放大資料，CSV 的欄位順序與資料表相同）：

```powershell
psql -U postgres -c "CREATE DATABASE lostfound_1m"
psql -U postgres -d lostfound_1m -f db\schema.sql
# 在這裡匯入 data/db_csv（見上）

psql -U postgres -d lostfound_1m -c "\copy item FROM 'data/perf_csv/06_item.csv' WITH (FORMAT csv, HEADER true)"
psql -U postgres -d lostfound_1m -c "\copy item_colors FROM 'data/perf_csv/07_item_colors.csv' WITH (FORMAT csv, HEADER true)"
psql -U postgres -d lostfound_1m -c "\copy item_status FROM 'data/perf_csv/08_item_status.csv' WITH (FORMAT csv, HEADER true)"
psql -U postgres -d lostfound_1m -c "\copy item_reclaimed FROM 'data/perf_csv/09_item_reclaimed.csv' WITH (FORMAT csv, HEADER true)"
psql -U postgres -d lostfound_1m -c "VACUUM (ANALYZE)"
```

## 3. 建立索引設計

每次只建立一種設計，測完先刪除再換下一種。設計 A 為無索引，不需建立任何東西。

```sql
-- 設計 B：組合索引
CREATE INDEX idx_item_status_record ON item (current_status, record_time DESC, item_id DESC);

-- 設計 C：部分索引
CREATE INDEX idx_item_claiming_record ON item (record_time DESC, item_id DESC) WHERE current_status = 'claiming';

-- 設計 D：C 再加依建築物、依類別的部分索引（C 與 D 的語法也在 indexes.sql）
CREATE INDEX idx_item_claiming_building ON item (found_building_id, record_time DESC, item_id DESC) WHERE current_status = 'claiming';
CREATE INDEX idx_item_claiming_type ON item (type_id, record_time DESC, item_id DESC) WHERE current_status = 'claiming';

-- 每次建立後執行
VACUUM (ANALYZE) item;
```

## 4. 執行測量

### 一次執行全部查詢

```powershell
psql -U postgres -d lostfound_1m -f analysis\perf_search_items.sql
```

每個查詢都以 `EXPLAIN (ANALYZE, BUFFERS)` 執行，輸出最後的 `Execution Time` 即為該次的時間。

### 連續執行 21 次取中位數

報告的數字是每個查詢連續執行 21 次的中位數。以下把檔案依 `-- Qnn`、`-- Wn` 切開，只逐一測量 Q 開頭的查詢（W1、W2 的寫入測試不在其中）：

```powershell
$db = 'lostfound_1m'; $runs = 21
$text = Get-Content analysis\perf_search_items.sql -Raw -Encoding UTF8
$queries = [regex]::Split($text, '(?m)^(?=-- [QW]\d+ )') | Where-Object { $_ -match '^-- Q\d+ ' }

function Measure-Query($query) {
    $file = Join-Path $env:TEMP 'perf_query.sql'
    [IO.File]::WriteAllText($file, $query, (New-Object Text.UTF8Encoding($false)))
    $times = 1..$runs | ForEach-Object {
        $out = psql -U postgres -d $db -At -f $file
        [double]([regex]::Match(($out -join "`n"), 'Execution Time: ([\d.]+) ms').Groups[1].Value)
    }
    ($times | Sort-Object)[[int][math]::Floor($runs / 2)]
}

foreach ($q in $queries) {
    "{0} -> {1} ms" -f ($q -split "`n")[0], (Measure-Query $q)
}
```

### 各查詢要搭配的索引設計

| 查詢 | 要測的索引設計 |
|---|---|
| Q01 到 Q05 | A、B、C |
| Q06 到 Q19 | A、B、C、D |
| Q20、Q21 | 只建立 `idx_item_authority_record` |
| W1、W2（寫入成本） | 沒有索引、只建 B、只建 C，各測 5 次（每次測量前重建索引並 `VACUUM item`） |

W1（新登記物品）與 W2（物品被領回）要在 `psql` 中用 `\timing` 看時間（檔案內已包含），每次都會 `ROLLBACK`，不會留下資料。
