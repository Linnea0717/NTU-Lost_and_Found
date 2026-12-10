#!/usr/bin/env bash
# MongoDB 容器第一次啟動時執行（docker-compose.yml 掛到 /docker-entrypoint-initdb.d/）：
# 匯入 data/user_events.jsonl 到 lost_and_found.user_event，並建立與 import_user_events.py 相同的索引。
set -euo pipefail

mongoimport --db lost_and_found --collection user_event --drop --file /repo/data/user_events.jsonl

mongosh --quiet lost_and_found --eval '
  db.user_event.createIndex({ event_type: 1, ts: -1 });
  db.user_event.createIndex({ user_id: 1, ts: -1 });
  db.user_event.createIndex({ "payload.keyword_norm": 1 });
  db.user_event.createIndex({ "payload.item_id": 1, ts: -1 });
  print("user_event：" + db.user_event.countDocuments() + " 筆");
'
