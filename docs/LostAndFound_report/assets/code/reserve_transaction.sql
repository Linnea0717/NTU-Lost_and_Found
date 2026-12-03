BEGIN;  -- READ COMMITTED（PostgreSQL 預設）

-- 1. 鎖住物品：同一物品的其他預約、取消、確認付款與排程都在此等待
SELECT item_id, authority_id, current_status
FROM item WHERE item_id = 'ITEM1800424'
FOR UPDATE;

-- 2. 場次是否進行中、物品是否上架在此場次
SELECT now() >= s.start_time AS started,
       now() >= s.end_time   AS ended,
       EXISTS (SELECT 1 FROM selling_item AS si
               WHERE si.session_id = s.session_id
                 AND si.item_id = 'ITEM1800424') AS listed
FROM selling_session AS s
WHERE s.session_id = 'SESSION49002';

-- 3. 依有效交易、上架場次與保存期限重新判斷物品狀態，結果不是 selling 時回 409
--    （有 pending_payment → pending_payment；有 completed → sold；有進行中的場次 → selling）
SELECT i.current_status,
       EXISTS (SELECT 1 FROM sales AS sa WHERE sa.item_id = i.item_id
                 AND sa.status = 'pending_payment') AS has_pending_payment,
       EXISTS (SELECT 1 FROM sales AS sa WHERE sa.item_id = i.item_id
                 AND sa.status = 'completed')       AS has_completed,
       i.record_time + sr.max_preserve_days * INTERVAL '1 day' AS preserve_deadline,
       now() AS now
FROM item AS i
LEFT JOIN sell_rule AS sr ON sr.type_id = i.type_id
WHERE i.item_id = 'ITEM1800424';

SELECT s.start_time, s.end_time
FROM selling_item AS si
JOIN selling_session AS s ON s.session_id = si.session_id
WHERE si.item_id = 'ITEM1800424';

-- 4. 產生 sale_id：advisory lock 讓同時新增交易的 transaction 依序取號
SELECT pg_advisory_xact_lock(hashtext('sales.sale_id'));
SELECT MAX(substr(sale_id, 5)::bigint) FROM sales WHERE sale_id ~ '^SALE[0-9]+$';

-- 5. 寫入交易，物品轉為 pending_payment（狀態歷程與 current_status 一起更新）
INSERT INTO sales (sale_id, item_id, session_id, buyer_user_id, order_time, status)
VALUES ('SALE49002', 'ITEM1800424', 'SESSION49002', 'USER7779',
        clock_timestamp(), 'pending_payment');
INSERT INTO item_status (item_id, last_update_time, status)
SELECT 'ITEM1800424',
       GREATEST(clock_timestamp(), MAX(last_update_time) + INTERVAL '1 microsecond'),
       'pending_payment'
FROM item_status WHERE item_id = 'ITEM1800424';
UPDATE item SET current_status = 'pending_payment' WHERE item_id = 'ITEM1800424';

COMMIT;  -- 釋放 row lock 與 advisory lock，等待中的下一個請求讀到 pending_payment
