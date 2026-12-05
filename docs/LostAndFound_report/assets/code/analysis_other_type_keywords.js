// 近 90 天選取「其他」類別時常見的搜尋關鍵字
const since = new Date(Date.now() - 90 * 24 * 60 * 60 * 1000);

printjson(db.user_event.aggregate([
  {
    $match: {
      event_type: "search",
      ts: { $gte: since },
      "payload.filters.type_ids": "TYPE23",
      "payload.keyword_norm": { $type: "string", $ne: "" },
    },
  },
  {
    $group: {
      _id: "$payload.keyword_norm",
      searches: { $sum: 1 },
      avg_results: { $avg: "$payload.result_count" },
      zero_result_searches: {
        $sum: {
          $cond: [{ $eq: ["$payload.result_count", 0] }, 1, 0],
        },
      },
      example_keywords: { $addToSet: "$payload.keyword" },
    },
  },
  {
    $project: {
      _id: 0,
      keyword_norm: "$_id",
      searches: 1,
      avg_results: { $round: ["$avg_results", 1] },
      zero_result_searches: 1,
      example_keywords: { $slice: ["$example_keywords", 3] },
    },
  },
  { $sort: { searches: -1, keyword_norm: 1 } },
  { $limit: 20 },
]).toArray());
