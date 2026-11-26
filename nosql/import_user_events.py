"""
把 data/user_events.jsonl 匯入 MongoDB（lost_and_found.user_event），會先清空再匯入並建立索引。
連線字串放在 db/.env 的 MONGODB_URI。
"""
import os
from pathlib import Path

from bson import json_util
from pymongo import ASCENDING, DESCENDING, MongoClient

ROOT = Path(__file__).resolve().parent.parent


def read_env(path):
    if not path.exists():
        return {}
    return {k.strip(): v.strip().strip('"').strip("'") for k, v in
            (l.split("=", 1) for l in path.read_text().splitlines() if "=" in l and not l.startswith("#"))}


# 優先用 db/.env 的 MONGODB_URI；沒有的話用 Atlas onboarding 產生的 atlas-credentials.env
env = read_env(ROOT / "db" / ".env")
if "MONGODB_URI" in env:
    client = MongoClient(env["MONGODB_URI"])
else:
    env = read_env(ROOT / "atlas-credentials.env")
    # 環境變數 MONGODB_URI 可覆寫主機（帳密仍讀檔案）
    client = MongoClient(os.environ.get("MONGODB_URI", env["MONGODB_URI"]), username=env.get("MONGODB_USERNAME"),
                         password=env.get("MONGODB_PASSWORD"))
db = client["lost_and_found"]
col = db["user_event"]

docs = [json_util.loads(l) for l in (ROOT / "data" / "user_events.jsonl").open()]
col.drop()
for i in range(0, len(docs), 5000):
    col.insert_many(docs[i:i + 5000], ordered=False)
col.create_index([("event_type", ASCENDING), ("ts", DESCENDING)])
col.create_index([("user_id", ASCENDING), ("ts", DESCENDING)])
col.create_index([("payload.keyword_norm", ASCENDING)])
col.create_index([("payload.item_id", ASCENDING), ("ts", DESCENDING)])
db.drop_collection("search_logs")  # 舊版設計，已改用 user_event
print("user_event:", col.count_documents({}), "筆",
      {t: col.count_documents({"event_type": t}) for t in col.distinct("event_type")},
      "；索引：", [i["name"] for i in col.list_indexes()])
