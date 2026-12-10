// 近 90 天各物品類別的商品瀏覽次數排行
const since = new Date(Date.now() - 90 * 24 * 60 * 60 * 1000);

db.user_event.aggregate([
  {
    $match: {
      event_type: "view_listing",
      ts: { $gte: since },
    },
  },
  {
    $group: {
      _id: {
        type_id: "$payload.type_id",
        type_name: "$payload.type_name",
      },
      views: { $sum: 1 },
    },
  },
  {
    $project: {
      _id: 0,
      type_id: "$_id.type_id",
      type_name: "$_id.type_name",
      views: 1,
    },
  },
  {
    $sort: {
      views: -1,
    },
  },
]).toArray();