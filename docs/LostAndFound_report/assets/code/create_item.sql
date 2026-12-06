BEGIN;
-- 1. 取號：ITEM + 類別編號 + 類別內流水號，同樣以 advisory lock 依序取號
SELECT pg_advisory_xact_lock(hashtext('item.item_id'));
SELECT MAX(substr(item_id, 7)::bigint) FROM item WHERE item_id ~ '^ITEM17[0-9]+$';

-- 2. 物品：保管單位取自登入的 Authority，狀態固定從 claiming 開始
INSERT INTO item (item_id, name, type_id, description, found_time, record_time,
                  found_building_id, found_floor, location_description,
                  authority_id, current_status)
VALUES ('ITEM1700470', '保溫瓶', 'TYPE17', '黑色，瓶身有貼紙', '2026-12-06 14:20+08', now(),
        'BD014', '3F', '三樓自習區靠窗座位', 'USER0049', 'claiming')
RETURNING record_time;

-- 3. 顏色（可多選）與第一筆狀態歷程，與物品在同一個 transaction 內寫入
INSERT INTO item_colors (item_id, color_id)
SELECT 'ITEM1700470', color_id FROM unnest('{COLOR01}'::text[]) AS color_id;
INSERT INTO item_status (item_id, last_update_time, status)
VALUES ('ITEM1700470', now(), 'claiming');
COMMIT;
