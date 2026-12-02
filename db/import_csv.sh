#!/usr/bin/env bash
# 把 data/db_csv/*.csv 匯入 PostgreSQL（會先清空所有資料表再整批匯入，全部在同一個 transaction）
#
# 用法：./db/import_csv.sh <DATABASE_URL>
#   匯入目標必須明確指定，避免誤清其他資料庫。例如匯入 repo 根目錄 .env 的 DATABASE_URL：
#   ./db/import_csv.sh "$(grep '^DATABASE_URL=' .env | cut -d= -f2-)"
set -euo pipefail

if [[ $# -ne 1 || -z "$1" ]]; then
  echo "用法：$0 <DATABASE_URL>" >&2
  exit 1
fi
TARGET="$1"

cd "$(dirname "$0")"
CSV_DIR="../data/db_csv"

# 依 FK 相依順序排列：被參考的表在前
TABLES=(users building authorities type sell_rule color
        item item_colors item_status item_reclaimed
        member_track track_item_types track_item_buildings track_item_keywords track_item_colors notification
        selling_session selling_item sales)

# 每張表對應一個 NN_<表名>.csv
FILES=()
for t in "${TABLES[@]}"; do
  matches=("$CSV_DIR"/[0-9][0-9]_"$t".csv)
  if [[ ${#matches[@]} -ne 1 || ! -f "${matches[0]}" ]]; then
    echo "$t 必須恰好對應一個 CSV（$CSV_DIR/NN_$t.csv），找到：${matches[*]}" >&2
    exit 1
  fi
  FILES+=("${matches[0]}")
done

{
  echo "BEGIN;"
  echo "TRUNCATE $(IFS=,; echo "${TABLES[*]}");"
  echo "SET LOCAL timezone = 'Asia/Taipei';"
  for i in "${!TABLES[@]}"; do
    cols=$(head -1 "${FILES[$i]}")
    echo "\\copy ${TABLES[$i]}($cols) FROM '${FILES[$i]}' WITH (FORMAT csv, HEADER true)"
  done
  echo "COMMIT;"
} | psql "$TARGET" -v ON_ERROR_STOP=1
