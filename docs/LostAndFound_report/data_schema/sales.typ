#import "../typst 模板/erd.typ": *
#import "../assets/common.typ": diag-font


#schema(
    font: diag-font,
    text-size: 9pt,
    cell-inset: (x: 4pt, y: 3pt),
    row-gap: 12pt,
    lane: 7pt,
    lane-step: 2pt,
    channel-gap: 4pt,
    title-gap: 2pt,
    fit: true,

    relation("User",
      ("user_id", "user_name", "phone_number", "role"),
      pk: "user_id"),

    relation("authorities",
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

    relation("Item",
      ("item_id", "name", "type_id", "color", "description",
       "found_time", "record_time", "found_building_id",
       "found_floor", "location_description", "authority_id",
       "current_status"),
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

    fk("authorities.user_id", "user.user_id"),
    fk("authorities.building_id", "building.building_id"),

    fk("sell_rule.type_id", "type.type_id"),

    fk("item.type_id", "type.type_id"),
    fk("item.found_building_id", "building.building_id"),
    fk("item.authority_id", "authorities.user_id"),

    fk("selling_session.authority_id", "authorities.user_id"),

    fk("selling_item.item_id", "item.item_id"),
    fk("selling_item.session_id", "selling_session.session_id"),

    fk("sales.item_id", "selling_item.item_id"),
    fk("sales.session_id", "selling_item.session_id"),
    fk("sales.buyer_user_id", "user.user_id"),
  )
