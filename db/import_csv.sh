#!/usr/bin/env bash
# 把 data/db_csv/*.csv 匯入 Supabase（會先清空所有資料表再整批匯入，全部在同一個 transaction）
# 連線字串放在 db/.env：DATABASE_URL=postgresql://...（Supabase Dashboard → Connect → Session pooler）
set -euo pipefail
cd "$(dirname "$0")"
source .env
CSV_DIR="../data/db_csv"
TABLES=(users building authorities type sell_rule item item_colors item_status item_reclaimed
        member_track track_item_types track_item_buildings track_item_keywords track_item_colors notification)

{
  echo "BEGIN;"
  echo "TRUNCATE notification, track_item_colors, track_item_keywords, track_item_buildings, track_item_types, member_track,"
  echo "         sales, selling_item, selling_session, item_reclaimed, item_status, item_colors, item,"
  echo "         sell_rule, type, authorities, building, users;"
  echo "SET LOCAL timezone = 'Asia/Taipei';"
  for f in "$CSV_DIR"/*.csv; do
    n=$(basename "$f" .csv); n=${n#*_}
    cols=$(head -1 "$f")
    echo "\\copy $n($cols) FROM '$f' WITH (FORMAT csv, HEADER true)"
  done
  echo "COMMIT;"
} | psql "$DATABASE_URL" -v ON_ERROR_STOP=1
