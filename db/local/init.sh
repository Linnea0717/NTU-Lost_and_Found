#!/usr/bin/env bash
# docker compose 首次啟動時執行（掛在 /docker-entrypoint-initdb.d）。
#   lostfound_seed：db/schema.sql 建表並匯入 data/db_csv/，作為範本，不直接連線使用
#   lostfound     ：從範本複製，給本機開發的後端使用
# 測試資料庫由 pytest 從範本複製（backend/tests/integration/conftest.py）。
set -euo pipefail

psql -v ON_ERROR_STOP=1 -d postgres -c "CREATE DATABASE lostfound_seed"
psql -v ON_ERROR_STOP=1 -q -d lostfound_seed -f /repo/db/schema.sql
/repo/db/import_csv.sh "dbname=lostfound_seed"
psql -v ON_ERROR_STOP=1 -d postgres -c "CREATE DATABASE lostfound TEMPLATE lostfound_seed"
