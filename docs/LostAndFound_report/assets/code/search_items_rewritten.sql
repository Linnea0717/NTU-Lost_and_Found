-- 各條件皆可省略，類別、顏色、建築物與狀態可複選；後端只組合有填寫的條件。
SELECT i.item_id, i.name, t.name AS type_name,
       ARRAY(SELECT c.color_name
             FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
             WHERE ic.item_id = i.item_id ORDER BY c.color_id) AS colors,
       i.found_time, fb.name AS found_building_name, au.user_name AS authority_name,
       i.current_status,
       -- 招領期限：登記日（臺北時間）隔天起算 max_claim_days 天，期滿隔日 00:00 到期
       (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei')
        + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei'
                                                       AS claim_deadline
FROM item AS i
LEFT JOIN type AS t         ON t.type_id = i.type_id
LEFT JOIN building AS fb    ON fb.building_id = i.found_building_id
LEFT JOIN users AS au       ON au.user_id = i.authority_id
WHERE (i.name ILIKE '%保溫%' OR i.description ILIKE '%保溫%'
       OR i.location_description ILIKE '%保溫%'
       -- 類別名稱先在 TYPE 找出類別代碼，四個條件都只用到 ITEM
       OR i.type_id = ANY(ARRAY(SELECT type_id FROM type WHERE name ILIKE '%保溫%')))
  AND i.current_status = 'claiming'
  AND EXISTS (SELECT 1                     -- 物品有多個符合的顏色時也只出現一次
              FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
              WHERE ic.item_id = i.item_id AND c.color_name = ANY('{黑色}'))
ORDER BY i.record_time DESC, i.item_id DESC
LIMIT 20 OFFSET 0;
-- 分頁另以 SELECT COUNT(*) FROM (SELECT 1 ... LIMIT 1001) 計算總筆數，最多數到 1,001 筆
