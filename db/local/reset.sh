#!/usr/bin/env bash
# 把本機開發用的 lostfound 資料庫重設為匯入 data/db_csv/ 後的狀態（需先 docker compose up -d）。
# schema.sql 或 CSV 有變動時，改用 docker compose down -v && docker compose up -d 重新初始化。
set -euo pipefail
cd "$(dirname "$0")/../.."

docker compose exec -T postgres psql -U postgres -v ON_ERROR_STOP=1 -d postgres \
  -c "DROP DATABASE IF EXISTS lostfound WITH (FORCE)" \
  -c "CREATE DATABASE lostfound TEMPLATE lostfound_seed"
