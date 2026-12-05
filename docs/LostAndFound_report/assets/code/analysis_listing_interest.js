// 近 90 天各物品類別的商品瀏覽熱度與瀏覽時已預約比例
const since = new Date(Date.now() - 90 * 24 * 60 * 60 * 1000);

printjson(db.user_event.aggregate([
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
      items: { $addToSet: "$payload.item_id" },
      avg_price: { $avg: "$payload.price" },
      reserved_views: {
        $sum: {
          $cond: ["$payload.already_reserved", 1, 0],
        },
      },
    },
  },
  {
    $project: {
      _id: 0,
      type_id: "$_id.type_id",
      type_name: "$_id.type_name",
      views: 1,
      unique_items: { $size: "$items" },
      avg_views_per_item: {
        $round: [{ $divide: ["$views", { $size: "$items" }] }, 1],
      },
      avg_price: { $round: ["$avg_price", 0] },
      reserved_view_pct: {
        $round: [
          { $multiply: [{ $divide: ["$reserved_views", "$views"] }, 100] },
          1,
        ],
      },
    },
  },
  { $sort: { views: -1 } },
]).toArray());
