// 近 90 天依物品類別與價格區間分析商品瀏覽情形
const since = new Date(Date.now() - 90 * 24 * 60 * 60 * 1000);

db.user_event.aggregate([
  {$match: {
    event_type: "view_listing", 
    ts: { $gte: since },
    "payload.price": { $type: "number" }, "payload.item_id": { $type: "string" },
    "payload.type_id": { $type: "string" },
  }},
  {$group: {
    _id: {
      type_id: "$payload.type_id", 
      type_name: "$payload.type_name",
      price_band: {$switch: {
        branches: [
          {case: {$lt: ["$payload.price", 100]}, then: "0-99"},
          {case: {$lt: ["$payload.price", 200]}, then: "100-199"},
          {case: {$lt: ["$payload.price", 300]}, then: "200-299"},
        ],
        default: "300+",
      }},
    },
    views: {$sum: 1}, 
    item_ids: {$addToSet: "$payload.item_id"},
    avg_price: {$avg: "$payload.price"},
    reserved_views: {$sum: {$cond: ["$payload.already_reserved", 1, 0]}},
  }},
  {$project: {
    _id: 0, 
    type_id: "$_id.type_id", 
    type_name: "$_id.type_name",
    price_band: "$_id.price_band", 
    views: 1,
    unique_items: {$size: "$item_ids"},
    views_per_item: {$round: [{$divide: ["$views", {$size: "$item_ids"}]}, 1]},
    avg_price: {$round: ["$avg_price", 1]},
    reserved_view_percent: {$round: [{$multiply: [
      {$divide: ["$reserved_views", "$views"]}, 100,
    ]}, 1]},
  }},
  {$sort: {views: -1, type_id: 1, price_band: 1}},
]);