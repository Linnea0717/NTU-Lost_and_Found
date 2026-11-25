// mongosh "$MONGODB_URI/lost_and_found" nosql/analysis.js
// 分析：近 30 天「搜不到」的熱門需求（依 keyword_norm 分組，以 session 數排序）
const since = new Date(Date.now() - 30 * 24 * 3600 * 1000);
printjson(db.user_event.aggregate([
  { $match: { event_type: "search", ts: { $gte: since },
              "payload.result_count": 0, "payload.keyword_norm": { $ne: null } } },
  { $group: { _id: "$payload.keyword_norm",
              searches: { $sum: 1 },
              sessions: { $addToSet: "$session_key" },
              type_ids: { $addToSet: "$payload.filters.type_id" } } },
  { $project: { _id: 0, keyword: "$_id", searches: 1, sessions: { $size: "$sessions" }, type_ids: 1 } },
  { $sort: { sessions: -1, searches: -1 } },
  { $limit: 15 }
]).toArray());
