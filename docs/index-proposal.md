# 後端查詢需要的 index（待與 DB 組討論）

2026-12-02 依 `backend-plan.md` 的 API 整理。目前 schema 除 PK 與 UNIQUE 外沒有 index（`db-schema.md`）。下表每列寫出對應的查詢，方便 DB 組以 `EXPLAIN ANALYZE` 驗證，並挑選報告 3.3 的比較對象。

## 正確性：防止重複有效預約

```sql
CREATE UNIQUE INDEX sales_one_active_per_item
  ON sales (item_id)
  WHERE status IN ('pending_payment', 'completed');
```

- 用途：同一件物品在任一時刻最多一筆 `pending_payment` 或 `completed` 交易。物品可同時上架多個場次，因此以 `item_id` 為單位，不能用 `(item_id, session_id)`。
- 後端目前只以 `SELECT ... FROM item WHERE item_id = %s FOR UPDATE` 保證；此 index 是 DB 層的最後防線，建立後報告 3.4 可同時說明 row lock 與 constraint 兩種機制。
- 建立前先確認既有資料沒有違反（目前 `sales` 只有 1 筆）。

## 效能：遺失物查詢

| index | 對應查詢 |
| --- | --- |
| `item (current_status, record_time DESC, item_id DESC)` | `GET /api/items` 預設條件：`claiming`，依登錄時間新到舊 |
| `item (current_status, found_time DESC, item_id DESC)` | `GET /api/items?sort=found_time_desc` |
| `item (found_building_id, current_status)` | 地圖點建築物；`GET /api/buildings/claiming-counts` |
| `item (type_id, current_status)` | 依類別篩選；`GET /api/types/claiming-counts` |
| `item_colors (color_id, item_id)` | 顏色篩選（PK 是 `(item_id, color_id)`，無法以顏色開頭查） |
| `pg_trgm` GIN：`item.name`、`item.description`、`item.location_description` | 關鍵字 `ILIKE '%傘%'`。中文關鍵字常只有 1～2 字，`pg_trgm` 對 3 字以下幾乎無效，可與 `pg_bigm` 比較 |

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

`GET /api/admin/logs` 以 `UNION ALL` 合併五張表後依時間排序，各子查詢需能依時間倒序取前 1000 筆：

| index | 子查詢 |
| --- | --- |
| `item_status (last_update_time DESC)` | 物品狀態變更（約 4.5 萬筆，最大的一段） |
| `sales (order_time DESC)` | 預約 |
| `sales (pickup_time DESC) WHERE pickup_time IS NOT NULL` | 取貨 |
| `item_reclaimed (reclaimed_time DESC)` | 領回 |
| `member_track (created_at DESC)`、`notification (notify_date DESC)` | 追蹤建立、寄送通知 |

此查詢跨五張表、資料量最大，可作為報告 3.3「最複雜、執行時間最長的查詢」的候選。

## 待討論

- 哪些 index 實際建立，以 `EXPLAIN ANALYZE` 比較建立前後；資料量小的表（`sales`、`selling_session`）建了可能也不會被使用。
- 效能分析在本機灌大量資料時，以同一份 index 定義建立。
