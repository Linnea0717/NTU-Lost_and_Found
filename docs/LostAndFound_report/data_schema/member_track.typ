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
      ("user_id", "user_name", "phone_number", "email"),
      pk: "user_id"),

    relation("Type",
      ("type_id", "name"),
      pk: "type_id"),

    relation("Building",
      ("building_id", "name", "department"),
      pk: "building_id"),

     relation("Item",
      ("item_id", "name", "type_id", "color", "description",
       "found_time", "record_time", "found_building_id",
       "found_floor", "location_description", "authority_id",
       "current_status"),
      pk: "item_id"),

    relation("Member_track",
      ("track_id", "user_id", "type_id", "building_id",
       "keyword", "color", "created_at", "expires_at", "status"),
      pk: "track_id"),

    relation("Notification",
      ("notification_id", "track_id", "item_id", "notify_date"),
      pk: "notification_id"),

    fk("item.type_id", "type.type_id"),
    fk("item.found_building_id", "building.building_id"),

    fk("member_track.user_id", "user.user_id"),
    fk("member_track.type_id", "type.type_id"),
    fk("member_track.building_id", "building.building_id"),

    fk("notification.track_id", "member_track.track_id"),
    fk("notification.item_id", "item.item_id"),
  )
