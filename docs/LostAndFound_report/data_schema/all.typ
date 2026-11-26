#import "../typst 模板/erd.typ": *
#import "../assets/common.typ": diag-font

#schema(
    font: diag-font,
    text-size: 9pt,
    cell-inset: (x: 4pt, y: 3pt),
    row-gap: 12pt,
    lane: 7pt,
    lane-step: 3pt,
    channel-gap: 4pt,
    title-gap: 2pt,
    fit: true,
    compact: true,

    relation("Users",
      ("user_id", "user_name", "passwd", "phone_number", "email", "role", "status"),
      pk: "user_id"),

    relation("Authorities",
      ("user_id", "building_id"),
      pk: "user_id"),

    relation("Building",
      ("building_id", "name", "department"),
      pk: "building_id"),

    relation("Type",
      ("type_id", "name", "max_claim_days", "overdue_action"),
      pk: "type_id"),

    relation("Sell_rule",
      ("type_id", "max_preserve_days"),
      pk: "type_id"),

    relation("Color",
      ("color_id", "color_name"),
      pk: "color_id"),

    relation("Item",
      ("item_id", "name", "type_id", "description",
       "found_time", "record_time", "found_building_id",
       "found_floor", "location_description", "authority_id",
       "current_status"),
      pk: "item_id"),

    relation("Item_Colors",
      ("item_id", "color_id"),
      pk: ("item_id", "color_id")),

    relation("Item_Status",
      ("item_id", "last_update_time", "status"),
      pk: ("item_id", "last_update_time")),

    relation("Item_reclaimed",
      ("item_id", "claimant_user_id", "claimant_student_id", "claimant_name",
       "claimant_phone_number", "claimant_id_last4", "reclaimed_time"),
      pk: "item_id"),

    relation("Selling_session",
      ("session_id", "authority_id", "start_time", "end_time"),
      pk: "session_id"),

    relation("Selling_Item",
      ("item_id", "session_id", "selling_name", "photo_url", "price"),
      pk: ("item_id", "session_id")),

    relation("Sales",
      ("sale_id", "item_id", "session_id", "buyer_user_id",
       "order_time", "pickup_time", "status"),
      pk: "sale_id"),

    relation("Member_track",
      ("track_id", "user_id",
       "created_at", "expires_at", "status"),
      pk: "track_id"),

    relation("Track_Item_Types",
      ("track_id", "type_id"),
      pk: ("track_id", "type_id")),

    relation("Track_Item_Buildings",
      ("track_id", "building_id"),
      pk: ("track_id", "building_id")),

    relation("Track_Item_Keywords",
      ("track_id", "keyword"),
      pk: ("track_id", "keyword")),

    relation("Track_Item_Colors",
      ("track_id", "color_id"),
      pk: ("track_id", "color_id")),

    relation("Notification",
      ("notification_id", "track_id", "item_id", "notify_date"),
      pk: "notification_id"),

    // Users and building
    fk("authorities.user_id", "users.user_id"),
    fk("authorities.building_id", "building.building_id"),

    // Type and selling rule
    fk("sell_rule.type_id", "type.type_id"),

    // Item
    fk("item.type_id", "type.type_id"),
    fk("item.found_building_id", "building.building_id"),
    fk("item.authority_id", "authorities.user_id"),

    // Item colors
    fk("item_colors.item_id", "item.item_id"),
    fk("item_colors.color_id", "color.color_id"),

    // Item history and reclaim
    fk("item_status.item_id", "item.item_id"),
    fk("item_reclaimed.item_id", "item.item_id"),
    fk("item_reclaimed.claimant_user_id", "users.user_id"),

    // Selling
    fk("selling_session.authority_id", "authorities.user_id"),
    fk("selling_item.item_id", "item.item_id"),
    fk("selling_item.session_id", "selling_session.session_id"),

    // Sales
    fk("sales.item_id", "selling_item.item_id"),
    fk("sales.session_id", "selling_item.session_id"),
    fk("sales.buyer_user_id", "users.user_id"),

    // Member tracking
    fk("member_track.user_id", "users.user_id"),

    // Member tracking multi-valued attributes
    fk("track_item_types.track_id", "member_track.track_id"),
    fk("track_item_types.type_id", "type.type_id"),
    fk("track_item_colors.track_id", "member_track.track_id"),
    fk("track_item_colors.color_id", "color.color_id"),
    fk("track_item_keywords.track_id", "member_track.track_id"),
    fk("track_item_buildings.track_id", "member_track.track_id"),
    fk("track_item_buildings.building_id", "building.building_id"),

    // Notification
    fk("notification.track_id", "member_track.track_id"),
    fk("notification.item_id", "item.item_id"),
  )