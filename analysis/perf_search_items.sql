-- 效能分析（報告 3.3）的測量用查詢。
--
-- 資料庫：lostfound_1m（data/db_csv 加 data/perf_csv，ITEM 共 1,000,000 筆）；建立步驟見 analysis/README.md。
-- 每個查詢以 `-- Qnn` 開頭，皆以 EXPLAIN (ANALYZE, BUFFERS) 執行；報告取輸出中的
-- "Execution Time" 連續執行 21 次的中位數。數字見 analysis/perf_results.md。
-- 索引設計 A（無索引）、B、C、D 的建立方式見 README；每種設計都先刪除其他索引，只單獨建立該設計的索引。
--
-- 整個檔案可以一次執行：psql -d lostfound_1m -f analysis/perf_search_items.sql
-- 最後的 W1、W2 是寫入成本測試，都在交易中處理 20,000 筆後 ROLLBACK，不會留下資料。


-- Q01 表 2：搜尋指令，原寫法（改寫前，報告 assets/code/search_items.sql）
EXPLAIN (ANALYZE, BUFFERS)
SELECT i.item_id, i.name, t.name AS type_name,
       ARRAY(SELECT c.color_name
             FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
             WHERE ic.item_id = i.item_id ORDER BY c.color_id) AS colors,
       i.found_time, fb.name AS found_building_name, au.user_name AS authority_name,
       i.current_status,
       (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei')
        + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei' AS claim_deadline
FROM item AS i
LEFT JOIN type AS t         ON t.type_id = i.type_id
LEFT JOIN building AS fb    ON fb.building_id = i.found_building_id
LEFT JOIN users AS au       ON au.user_id = i.authority_id
WHERE (i.name ILIKE '%保溫%' OR i.description ILIKE '%保溫%' OR i.location_description ILIKE '%保溫%' OR t.name ILIKE '%保溫%')
  AND i.current_status = ANY('{claiming}')
  AND EXISTS (SELECT 1 FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
              WHERE ic.item_id = i.item_id AND c.color_name = ANY('{黑色}'))
ORDER BY i.record_time DESC, i.item_id DESC
LIMIT 20 OFFSET 0;


-- Q02 表 2：只改寫關鍵字比對（t.name 改為 type_id = ANY(ARRAY(子查詢))），狀態仍用 ANY
EXPLAIN (ANALYZE, BUFFERS)
SELECT i.item_id, i.name, t.name AS type_name,
       ARRAY(SELECT c.color_name
             FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
             WHERE ic.item_id = i.item_id ORDER BY c.color_id) AS colors,
       i.found_time, fb.name AS found_building_name, au.user_name AS authority_name,
       i.current_status,
       (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei')
        + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei' AS claim_deadline
FROM item AS i
LEFT JOIN type AS t         ON t.type_id = i.type_id
LEFT JOIN building AS fb    ON fb.building_id = i.found_building_id
LEFT JOIN users AS au       ON au.user_id = i.authority_id
WHERE (i.name ILIKE '%保溫%' OR i.description ILIKE '%保溫%' OR i.location_description ILIKE '%保溫%' OR i.type_id = ANY(ARRAY(SELECT type_id FROM type WHERE name ILIKE '%保溫%')))
  AND i.current_status = ANY('{claiming}')
  AND EXISTS (SELECT 1 FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
              WHERE ic.item_id = i.item_id AND c.color_name = ANY('{黑色}'))
ORDER BY i.record_time DESC, i.item_id DESC
LIMIT 20 OFFSET 0;


-- Q03 表 2：關鍵字比對與狀態比對都改寫（狀態用 =）
EXPLAIN (ANALYZE, BUFFERS)
SELECT i.item_id, i.name, t.name AS type_name,
       ARRAY(SELECT c.color_name
             FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
             WHERE ic.item_id = i.item_id ORDER BY c.color_id) AS colors,
       i.found_time, fb.name AS found_building_name, au.user_name AS authority_name,
       i.current_status,
       (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei')
        + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei' AS claim_deadline
FROM item AS i
LEFT JOIN type AS t         ON t.type_id = i.type_id
LEFT JOIN building AS fb    ON fb.building_id = i.found_building_id
LEFT JOIN users AS au       ON au.user_id = i.authority_id
WHERE (i.name ILIKE '%保溫%' OR i.description ILIKE '%保溫%' OR i.location_description ILIKE '%保溫%' OR i.type_id = ANY(ARRAY(SELECT type_id FROM type WHERE name ILIKE '%保溫%')))
  AND i.current_status = 'claiming'
  AND EXISTS (SELECT 1 FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id
              WHERE ic.item_id = i.item_id AND c.color_name = ANY('{黑色}'))
ORDER BY i.record_time DESC, i.item_id DESC
LIMIT 20 OFFSET 0;


-- Q04 分頁總筆數：原寫法（COUNT … LIMIT 1001）
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) AS n FROM (SELECT 1 FROM item AS i LEFT JOIN type AS t ON t.type_id = i.type_id
WHERE (i.name ILIKE '%保溫%' OR i.description ILIKE '%保溫%' OR i.location_description ILIKE '%保溫%' OR t.name ILIKE '%保溫%') AND i.current_status = ANY('{claiming}')
  AND EXISTS (SELECT 1 FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id WHERE ic.item_id = i.item_id AND c.color_name = ANY('{黑色}'))
LIMIT 1001) AS t;


-- Q05 分頁總筆數：先在招領中的物品上篩選關鍵字，再判斷顏色
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) AS n FROM (SELECT 1 FROM (SELECT i.item_id FROM item AS i WHERE i.current_status = 'claiming' AND (i.name ILIKE '%保溫%' OR i.description ILIKE '%保溫%' OR i.location_description ILIKE '%保溫%' OR i.type_id = ANY(ARRAY(SELECT type_id FROM type WHERE name ILIKE '%保溫%'))) OFFSET 0) AS m WHERE EXISTS (SELECT 1 FROM item_colors AS ic JOIN color AS c ON c.color_id = ic.color_id WHERE ic.item_id = m.item_id AND c.color_name = ANY('{黑色}')) LIMIT 1001) AS t;


-- Q06 表 3：各建築物招領數（後端 GET /api/buildings/claiming-counts 的 SQL）
EXPLAIN (ANALYZE, BUFFERS)
SELECT found_building_id AS id, COUNT(*) AS n FROM item WHERE current_status = 'claiming' GROUP BY found_building_id ORDER BY found_building_id;


-- Q07 表 3：各類別招領數（後端 GET /api/types/claiming-counts 的 SQL）
EXPLAIN (ANALYZE, BUFFERS)
SELECT type_id AS id, COUNT(*) AS n FROM item WHERE current_status = 'claiming' GROUP BY type_id ORDER BY type_id;


-- Q08 表 3：建築物列表，熱門 BD014（用 =）
EXPLAIN (ANALYZE, BUFFERS)
SELECT i.item_id, i.name, i.type_id, t.name AS type_name,
  ARRAY(SELECT c.color_name FROM item_colors ic JOIN color c ON c.color_id=ic.color_id WHERE ic.item_id=i.item_id ORDER BY c.color_id) AS colors,
  i.found_time, i.record_time, i.found_building_id, fb.name AS fbn, i.found_floor,
  i.authority_id, au.user_name, a.building_id, ab.name, i.current_status,
  (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei') + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei' AS claim_deadline
FROM item i
LEFT JOIN type t ON t.type_id=i.type_id
LEFT JOIN building fb ON fb.building_id=i.found_building_id
LEFT JOIN authorities a ON a.user_id=i.authority_id
LEFT JOIN users au ON au.user_id=i.authority_id
LEFT JOIN building ab ON ab.building_id=a.building_id WHERE i.current_status = 'claiming' AND i.found_building_id = 'BD014' ORDER BY i.record_time DESC, i.item_id DESC LIMIT 20;


-- Q09 表 3：建築物列表，冷門 BD612（用 =）
EXPLAIN (ANALYZE, BUFFERS)
SELECT i.item_id, i.name, i.type_id, t.name AS type_name,
  ARRAY(SELECT c.color_name FROM item_colors ic JOIN color c ON c.color_id=ic.color_id WHERE ic.item_id=i.item_id ORDER BY c.color_id) AS colors,
  i.found_time, i.record_time, i.found_building_id, fb.name AS fbn, i.found_floor,
  i.authority_id, au.user_name, a.building_id, ab.name, i.current_status,
  (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei') + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei' AS claim_deadline
FROM item i
LEFT JOIN type t ON t.type_id=i.type_id
LEFT JOIN building fb ON fb.building_id=i.found_building_id
LEFT JOIN authorities a ON a.user_id=i.authority_id
LEFT JOIN users au ON au.user_id=i.authority_id
LEFT JOIN building ab ON ab.building_id=a.building_id WHERE i.current_status = 'claiming' AND i.found_building_id = 'BD612' ORDER BY i.record_time DESC, i.item_id DESC LIMIT 20;


-- Q10 表 3：類別列表，熱門 TYPE12（用 =）
EXPLAIN (ANALYZE, BUFFERS)
SELECT i.item_id, i.name, i.type_id, t.name AS type_name,
  ARRAY(SELECT c.color_name FROM item_colors ic JOIN color c ON c.color_id=ic.color_id WHERE ic.item_id=i.item_id ORDER BY c.color_id) AS colors,
  i.found_time, i.record_time, i.found_building_id, fb.name AS fbn, i.found_floor,
  i.authority_id, au.user_name, a.building_id, ab.name, i.current_status,
  (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei') + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei' AS claim_deadline
FROM item i
LEFT JOIN type t ON t.type_id=i.type_id
LEFT JOIN building fb ON fb.building_id=i.found_building_id
LEFT JOIN authorities a ON a.user_id=i.authority_id
LEFT JOIN users au ON au.user_id=i.authority_id
LEFT JOIN building ab ON ab.building_id=a.building_id WHERE i.current_status = 'claiming' AND i.type_id = 'TYPE12' ORDER BY i.record_time DESC, i.item_id DESC LIMIT 20;


-- Q11 表 3：類別列表，冷門 TYPE06（用 =）
EXPLAIN (ANALYZE, BUFFERS)
SELECT i.item_id, i.name, i.type_id, t.name AS type_name,
  ARRAY(SELECT c.color_name FROM item_colors ic JOIN color c ON c.color_id=ic.color_id WHERE ic.item_id=i.item_id ORDER BY c.color_id) AS colors,
  i.found_time, i.record_time, i.found_building_id, fb.name AS fbn, i.found_floor,
  i.authority_id, au.user_name, a.building_id, ab.name, i.current_status,
  (date_trunc('day', i.record_time AT TIME ZONE 'Asia/Taipei') + make_interval(days => t.max_claim_days + 1)) AT TIME ZONE 'Asia/Taipei' AS claim_deadline
FROM item i
LEFT JOIN type t ON t.type_id=i.type_id
LEFT JOIN building fb ON fb.building_id=i.found_building_id
LEFT JOIN authorities a ON a.user_id=i.authority_id
LEFT JOIN users au ON au.user_id=i.authority_id
LEFT JOIN building ab ON ab.building_id=a.building_id WHERE i.current_status = 'claiming' AND i.type_id = 'TYPE06' ORDER BY i.record_time DESC, i.item_id DESC LIMIT 20;


-- Q12 總筆數（LIMIT 1001）：熱門建築物 BD014，用 ANY
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM (SELECT 1 FROM item i WHERE i.current_status = ANY('{claiming}') AND i.found_building_id = ANY('{BD014}') LIMIT 1001) x;


-- Q13 總筆數（LIMIT 1001）：熱門建築物 BD014，用 =
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM (SELECT 1 FROM item i WHERE i.current_status = 'claiming' AND i.found_building_id = 'BD014' LIMIT 1001) x;


-- Q14 總筆數（LIMIT 1001）：冷門建築物 BD612，用 ANY
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM (SELECT 1 FROM item i WHERE i.current_status = ANY('{claiming}') AND i.found_building_id = ANY('{BD612}') LIMIT 1001) x;


-- Q15 總筆數（LIMIT 1001）：冷門建築物 BD612，用 =
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM (SELECT 1 FROM item i WHERE i.current_status = 'claiming' AND i.found_building_id = 'BD612' LIMIT 1001) x;


-- Q16 總筆數（LIMIT 1001）：熱門類別 TYPE12，用 ANY
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM (SELECT 1 FROM item i WHERE i.current_status = ANY('{claiming}') AND i.type_id = ANY('{TYPE12}') LIMIT 1001) x;


-- Q17 總筆數（LIMIT 1001）：熱門類別 TYPE12，用 =
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM (SELECT 1 FROM item i WHERE i.current_status = 'claiming' AND i.type_id = 'TYPE12' LIMIT 1001) x;


-- Q18 總筆數（LIMIT 1001）：冷門類別 TYPE06，用 ANY
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM (SELECT 1 FROM item i WHERE i.current_status = ANY('{claiming}') AND i.type_id = ANY('{TYPE06}') LIMIT 1001) x;


-- Q19 總筆數（LIMIT 1001）：冷門類別 TYPE06，用 =
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*) FROM (SELECT 1 FROM item i WHERE i.current_status = 'claiming' AND i.type_id = 'TYPE06' LIMIT 1001) x;



-- W1 寫入成本：新登記 20,000 筆物品（新登記的物品一開始都是招領中），在交易中插入後 ROLLBACK。
-- W2 寫入成本：把 20,000 筆招領中的物品改為已領回，在交易中更新後 ROLLBACK（要更新的 id 事先挑好，不計入時間）。
--    兩者皆取該指令的執行時間（psql 可用 \timing）；三種設計（無索引、只建 B、只建 C）輪流測 9 輪取中位數，
--    每次測量前先刪除所有索引、重建要測的設計並執行 VACUUM item。
\timing on
BEGIN;
INSERT INTO item (item_id, name, type_id, description, found_time, record_time, found_building_id,
                  found_floor, location_description, authority_id, current_status)
SELECT 'ITEM9' || lpad(row_number() OVER ()::text, 6, '0'), name, type_id, description, found_time, record_time,
       found_building_id, found_floor, location_description, authority_id, 'claiming'
FROM item LIMIT 20000;
ROLLBACK;

BEGIN;
CREATE TEMP TABLE ids ON COMMIT DROP AS
    SELECT item_id FROM item WHERE current_status = 'claiming' ORDER BY item_id LIMIT 20000;
UPDATE item SET current_status = 'reclaimed' FROM ids WHERE item.item_id = ids.item_id;
ROLLBACK;
\timing off
