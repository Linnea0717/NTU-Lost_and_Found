WITH matched AS (
  SELECT mt.track_id, i.item_id
  FROM member_track AS mt
  JOIN users AS u ON u.user_id = mt.user_id
  JOIN item  AS i ON i.record_time > now() - INTERVAL '1 day'
                 AND i.record_time >= mt.created_at         -- 只通知追蹤建立後登記的物品
  WHERE mt.status = 'active' AND mt.expires_at > now() AND u.status = 'active'
    AND i.current_status = 'claiming'
    -- 四種條件都要符合；子表沒有列代表不限制，有列時符合其中任一值即可
    AND (NOT EXISTS (SELECT 1 FROM track_item_types tt WHERE tt.track_id = mt.track_id)
         OR EXISTS (SELECT 1 FROM track_item_types tt
                    WHERE tt.track_id = mt.track_id AND tt.type_id = i.type_id))
    AND (NOT EXISTS (SELECT 1 FROM track_item_buildings tb WHERE tb.track_id = mt.track_id)
         OR EXISTS (SELECT 1 FROM track_item_buildings tb
                    WHERE tb.track_id = mt.track_id AND tb.building_id = i.found_building_id))
    AND (NOT EXISTS (SELECT 1 FROM track_item_keywords tk WHERE tk.track_id = mt.track_id)
         -- 關鍵字以 position() 做不分大小寫的部分比對，不用 LIKE，% 與 _ 照字面比對
         OR EXISTS (SELECT 1 FROM track_item_keywords tk
                    WHERE tk.track_id = mt.track_id
                      AND (position(lower(tk.keyword) IN lower(i.name)) > 0
                           OR position(lower(tk.keyword) IN lower(i.description)) > 0)))
    AND (NOT EXISTS (SELECT 1 FROM track_item_colors tc WHERE tc.track_id = mt.track_id)
         OR EXISTS (SELECT 1 FROM track_item_colors tc
                    JOIN item_colors ic ON ic.color_id = tc.color_id
                    WHERE tc.track_id = mt.track_id AND ic.item_id = i.item_id))
)
INSERT INTO notification (notification_id, track_id, item_id, notify_date)
SELECT 'NOTI' || lpad((935 + row_number() OVER (ORDER BY track_id, item_id))::text, 6, '0'),
       track_id, item_id, now()          -- 935 為取號時查到的最大流水號
FROM matched
ON CONFLICT (track_id, item_id) DO NOTHING   -- UNIQUE (track_id, item_id)：同一組合只通知一次
RETURNING notification_id, track_id, item_id;
-- 此例回傳 NOTI000936（TRACK0263、ITEM1700470），commit 後寄出通知信。
