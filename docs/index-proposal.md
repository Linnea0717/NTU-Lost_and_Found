# 後端查詢需要的 index（待與 DB 組討論）

2026-12-02 依 `backend-plan.md` 的 API 整理。目前 schema 除 PK 與 UNIQUE 外沒有 index（`db-schema.md`）。下表每列寫出對應的查詢，方便 DB 組以 `EXPLAIN ANALYZE` 驗證，並挑選報告 3.3 的比較對象。

## 正確性：防止重複有效預約

```sql
CREATE UNIQUE INDEX sales_one_active_per_item
  ON sales (item_id)
  WHERE status IN ('pending_payment', 'completed');
```

- 用途：同一件物品在任一時刻最多一筆 `pending_payment` 或 `completed` 交易。物品可同時上架多個場次，因此以 `item_id` 為單位，不能用 `(item_id, session_id)`。
- 已加入 `db/schema.sql`。後端預約時以 `SELECT ... FROM item WHERE item_id = %s FOR UPDATE` 保證，此 index 是 DB 層的最後防線：`backend/scripts/concurrency_demo.py` 的對照組在沒有 row lock 時，第二筆交易的 INSERT 由此 index 擋下。
- 後端以 index 名稱 `sales_one_active_per_item` 辨識此違反並回 `409 ITEM_ALREADY_RESERVED`。

## 效能：遺失物查詢

| index | 對應查詢 |
| --- | --- |
| `item (current_status, record_time DESC, item_id DESC)` | `GET /api/items` 預設條件：`claiming`，依登錄時間新到舊 |
| `item (current_status, found_time DESC, item_id DESC)` | `GET /api/items?sort=found_time_desc` |
| `item (found_building_id, current_status)` | 地圖點建築物；`GET /api/buildings/claiming-counts` |
| `item (type_id, current_status)` | 依類別篩選；`GET /api/types/claiming-counts` |
| `item_colors (color_id, item_id)` | 顏色篩選（PK 是 `(item_id, color_id)`，無法以顏色開頭查） |
| `pg_trgm` GIN：`item.name`、`item.description`、`item.location_description` | 關鍵字 `ILIKE '%傘%'`。中文關鍵字常只有 1～2 字，`pg_trgm` 對 3 字以下幾乎無效，可與 `pg_bigm` 比較 |

查詢的 SQL 由 `backend/app/item_search.py` 組成：`SUMMARY_COLUMNS`、`ITEM_FROM` 加上 `where_clause()` 產生的條件，再由 `pagination.fetch_page()` 執行 COUNT 與分頁兩句。以前端預設條件（`status=claiming`、依登錄時間排序、第 1 頁）為例：

```sql
-- 分頁的總筆數，最多數到 1001
SELECT COUNT(*) AS n FROM (
  SELECT 1
  FROM item AS i
  LEFT JOIN type AS t ON t.type_id = i.type_id
  LEFT JOIN building AS fb ON fb.building_id = i.found_building_id
  LEFT JOIN authorities AS a ON a.user_id = i.authority_id
  LEFT JOIN users AS au ON au.user_id = i.authority_id
  LEFT JOIN building AS ab ON ab.building_id = a.building_id
  WHERE i.current_status = ANY('{claiming}')
  LIMIT 1001
) AS t;

-- 一頁的 ItemSummary
SELECT i.item_id, i.name,
       i.type_id, t.name AS type_name,
       ARRAY(
         SELECT c.color_name
         FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
         WHERE ic.item_id = i.item_id
         ORDER BY c.color_id
       ) AS colors,
       i.found_time, i.record_time,
       i.found_building_id, fb.name AS found_building_name, i.found_floor,
       i.authority_id, au.user_name AS authority_name,
       a.building_id AS authority_building_id, ab.name AS authority_building_name,
       i.current_status,
       (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei')
        + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei' AS claim_deadline
FROM item AS i
LEFT JOIN type AS t ON t.type_id = i.type_id
LEFT JOIN building AS fb ON fb.building_id = i.found_building_id
LEFT JOIN authorities AS a ON a.user_id = i.authority_id
LEFT JOIN users AS au ON au.user_id = i.authority_id
LEFT JOIN building AS ab ON ab.building_id = a.building_id
WHERE i.current_status = ANY('{claiming}')
ORDER BY i.record_time DESC, i.item_id DESC
LIMIT 20 OFFSET 0;
```

其他條件依序以 `AND` 加在 `WHERE` 之後：

| 參數 | 條件 |
| --- | --- |
| `q` | `(i.name ILIKE $1 OR i.description ILIKE $1 OR i.location_description ILIKE $1 OR t.name ILIKE $1)`，`$1` 為跳脫後的 `'%關鍵字%'` |
| `type_id` | `i.type_id = ANY($1)` |
| `building_id` | `i.found_building_id = ANY($1)` |
| `status` | `i.current_status = ANY($1)` |
| `floor` | `upper(i.found_floor) = upper($1)` |
| `found_from` | `i.found_time >= $1`，`$1` 為該日臺北時間 00:00 |
| `found_to` | `i.found_time < $1`，`$1` 為隔日臺北時間 00:00 |
| `color` | `EXISTS (SELECT 1 FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id WHERE ic.item_id = i.item_id AND c.color_name = ANY($1))` |

2026-12-02 在本機資料庫（17,152 件，無上表 index）以 `EXPLAIN ANALYZE` 觀察：

- 分頁的 COUNT：`ITEM_FROM` 以 `LEFT JOIN` 連接 `type`、`building`、`authorities`、`users`。WHERE 沒有用到的表，planner 會移除其 JOIN，COUNT 只掃描 `item`；帶 `q` 時另外保留 `type`（比對 `type.name`）。
- `item` 一律 Seq Scan；排序以 top-N heapsort 在篩選後的全部列上進行，取 20 筆前先完成五張表的 JOIN。建立 `(current_status, record_time DESC, item_id DESC)` 後應可依 index 順序讀取、取滿 20 筆即停止，尚待建立後以 `EXPLAIN` 驗證。
- 顏色篩選以 `EXISTS` 寫成，planner 改寫為 semi join：掃描全部 `item_colors` 後以 `item_pkey` 回查物品，`item_colors (color_id, item_id)` 可省去全表掃描。
- 三種條件組合（`claiming`；`claiming` 加關鍵字；`claiming` 加建築物與顏色）執行時間皆在 15 ms 以內。

## 效能：Authority 管理

| index | 對應查詢 |
| --- | --- |
| `item (authority_id, current_status, record_time DESC)` | `GET /api/authority/items`、`GET /api/authority/overdue` |
| `selling_item (session_id)` | 場次詳情的商品列表（PK 是 `(item_id, session_id)`，只能以 `item_id` 開頭查） |
| `selling_session (authority_id, start_time)` | `GET /api/authority/sessions` |
| `sales (session_id, status)` | `GET /api/authority/sales`、`SessionSummary.sold_count` |

## 效能：Member

| index | 對應查詢 |
| --- | --- |
| `sales (buyer_user_id, order_time DESC)` | `GET /api/me/sales` |
| `member_track (user_id, created_at DESC)` | `GET /api/me/tracks` |
| `notification (track_id, notify_date DESC)` | `GET /api/me/tracks/{id}/notifications`、`Track.recent_notifications` |
| `item_reclaimed (claimant_user_id)` | `GET /api/me/reclaimed` |

## 效能：排程

| index | 對應 job |
| --- | --- |
| `selling_session (start_time)`、`selling_session (end_time)` | `start_sessions`、`end_sessions`（每分鐘） |
| `sales (order_time) WHERE status = 'pending_payment'` | `expire_sales`（每分鐘） |
| `member_track (expires_at) WHERE status IN ('active', 'paused')` | `expire_tracks` |
| `item (record_time) WHERE current_status = 'claiming'` | `overdue_items`、`notify_tracks`（當日新登記物品） |

## 效能：Admin 系統紀錄

`GET /api/admin/logs` 以 `UNION ALL` 合併五張表後依時間排序，各子查詢依時間倒序取前 n 筆（n 為該頁最後一筆的位置，最多 1000）。index 的欄位順序與子查詢的 `ORDER BY` 相同，讀到 n 筆即可停止：

| index | 子查詢 |
| --- | --- |
| `item_status (last_update_time DESC, item_id DESC)` | 物品狀態變更（約 4.5 萬筆，最大的一段） |
| `sales (order_time DESC, sale_id DESC)` | 預約 |
| `sales (pickup_time DESC, sale_id DESC) WHERE pickup_time IS NOT NULL` | 取貨 |
| `item_reclaimed (reclaimed_time DESC, item_id DESC)` | 領回 |
| `member_track (created_at DESC, track_id DESC)`、`notification (notify_date DESC, notification_id DESC)` | 追蹤建立、寄送通知 |

此查詢跨五張表、資料量最大，可作為報告 3.3「最複雜、執行時間最長的查詢」的候選。

查詢的 SQL 由 `backend/app/logs.py` 組成：`SOURCES` 為各來源的子查詢，`search_logs()` 合併後分頁。不帶 `type`、第 1 頁時（`n = 20`）：

```sql
SELECT l.time, l.type, l.event, l.item_id, it.name AS item_name,
       l.sale_id, l.track_id, l.status, l.claimant_name,
       u.user_id AS actor_id, u.user_name AS actor_name
FROM (
  SELECT * FROM (
    (SELECT st.last_update_time, 'item', 'item_status',
            st.item_id, NULL, NULL, st.status,
            NULL, NULL, st.item_id
     FROM item_status AS st
     ORDER BY st.last_update_time DESC, st.item_id DESC
     LIMIT 20)
    UNION ALL
    (SELECT sa.order_time, 'sale', 'sale_ordered',
            sa.item_id, sa.sale_id, NULL, NULL,
            NULL, sa.buyer_user_id, sa.sale_id
     FROM sales AS sa
     ORDER BY sa.order_time DESC, sa.sale_id DESC
     LIMIT 20)
    UNION ALL
    (SELECT sa.pickup_time, 'sale', 'sale_picked_up',
            sa.item_id, sa.sale_id, NULL, NULL,
            NULL, ss.authority_id, sa.sale_id
     FROM sales AS sa
     JOIN selling_session AS ss ON ss.session_id = sa.session_id
     WHERE sa.pickup_time IS NOT NULL
     ORDER BY sa.pickup_time DESC, sa.sale_id DESC
     LIMIT 20)
    UNION ALL
    (SELECT r.reclaimed_time, 'reclaim', 'reclaimed',
            r.item_id, NULL, NULL, NULL,
            r.claimant_name, NULL, r.item_id
     FROM item_reclaimed AS r
     ORDER BY r.reclaimed_time DESC, r.item_id DESC
     LIMIT 20)
    UNION ALL
    (SELECT mt.created_at, 'track', 'track_created',
            NULL, NULL, mt.track_id, NULL,
            NULL, mt.user_id, mt.track_id
     FROM member_track AS mt
     ORDER BY mt.created_at DESC, mt.track_id DESC
     LIMIT 20)
    UNION ALL
    (SELECT n.notify_date, 'track', 'notification_sent',
            n.item_id, NULL, n.track_id, NULL,
            NULL, mt.user_id, n.notification_id
     FROM notification AS n
     JOIN member_track AS mt ON mt.track_id = n.track_id
     ORDER BY n.notify_date DESC, n.notification_id DESC
     LIMIT 20)
  ) AS merged (time, type, event, item_id, sale_id, track_id, status, claimant_name, actor_id, sort_key)
  ORDER BY time DESC, event, sort_key DESC
  LIMIT 20 OFFSET 0
) AS l
LEFT JOIN item AS it ON it.item_id = l.item_id
JOIN users AS u ON u.user_id = COALESCE(l.actor_id, it.authority_id)
ORDER BY time DESC, event, sort_key DESC;
```

- 合併後的前 n 筆，在各自的來源中也一定在前 n 筆，因此各子查詢只需取前 n 筆，不必排序整張表。
- `sort_key` 為各來源內唯一的鍵；同一時間的紀錄依 `event`、`sort_key` 排序，分頁結果固定。
- 物品狀態變更與領回的 actor 為物品的保管單位。這兩段不在子查詢內 JOIN `item`，分頁後才連接：在子查詢內 JOIN 時，planner 先以 Hash Join 連接 `item_status` 全部 4.5 萬筆再排序，該段由 5.4 ms 增為 13.5 ms。
- `type_counts` 以 `SELECT COUNT(*) FROM (... LIMIT 1001)` 分別數各類型，四項合計 0.3 ms。

2026-12-02 在本機資料庫（`item_status` 44,644 筆、`item_reclaimed` 8,066 筆）以 `EXPLAIN ANALYZE` 量測分頁查詢，各 15 次取中位數：

| 條件 | 無上表 index | 建立 `item_status`、`item_reclaimed` 兩個 index 後 |
| --- | ---: | ---: |
| 全部，第 1 頁 | 10.9 ms | 0.9 ms |
| 全部，第 50 頁（n = 1000） | 13.8 ms | 2.9 ms |
| `type=item`，第 1 頁 | 8.6 ms | 0.1 ms |
| `type=track`，第 1 頁 | 0.9 ms | — |

- 無 index 時，`item_status` 一律 Seq Scan 全表後以 top-N heapsort 取前 n 筆，佔執行時間的大部分。
- 建立 index 後改為 Index Scan，讀到 n 筆即停止（第 1 頁實際只讀 20 筆）。
- 其餘來源的資料量小，`sales`、`member_track`、`notification` 的 index 在目前資料量下影響不大。

## 待討論

- 哪些 index 實際建立，以 `EXPLAIN ANALYZE` 比較建立前後；資料量小的表（`sales`、`selling_session`）建了可能也不會被使用。
- 效能分析在本機灌大量資料時，以同一份 index 定義建立。
