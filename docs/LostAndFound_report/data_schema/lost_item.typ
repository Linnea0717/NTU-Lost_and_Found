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

    relation("Item_Status",
      ("item_id", "last_update_time", "status"),
      pk: ("item_id", "last_update_time")),

    relation("Item_reclaimed",
      ("item_id", "claimant_student_id", "claimant_name",
       "claimant_phone_number", "claimant_id_last4", "reclaimed_time"),
      pk: "item_id"),

    fk("authorities.user_id", "user.user_id"),
    fk("authorities.building_id", "building.building_id"),

    fk("sell_rule.type_id", "type.type_id"),

    fk("item.type_id", "type.type_id"),
    fk("item.found_building_id", "building.building_id"),
    fk("item.authority_id", "authorities.user_id"),

    fk("item_status.item_id", "item.item_id"),
    fk("item_reclaimed.item_id", "item.item_id"),
  )
