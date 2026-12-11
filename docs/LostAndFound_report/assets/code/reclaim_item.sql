BEGIN;
-- 1. 鎖住物品並確認是自己保管、仍為 claiming
SELECT item_id, authority_id, current_status FROM item
WHERE item_id = 'ITEM1700470' FOR UPDATE;

-- 2. 認領碼每 10 分鐘更換，由後端以 HMAC 驗證（不存入 DB），再確認會員帳號仍在使用中
SELECT 1 FROM users WHERE user_id = 'USER1001' AND role = 'member' AND status = 'active';

-- 3. 領回紀錄（PK 為 item_id，每件物品最多一筆）與狀態變更
INSERT INTO item_reclaimed (item_id, claimant_user_id, claimant_student_id, claimant_name,
                            claimant_phone_number, claimant_id_last4, reclaimed_time)
VALUES ('ITEM1700470', 'USER1001', 'B12705001', '陳冠宇', '0912345678', NULL, now());
INSERT INTO item_status (item_id, last_update_time, status)
SELECT 'ITEM1700470', GREATEST(clock_timestamp(), MAX(last_update_time) + INTERVAL '1 microsecond'),
       'reclaimed'
FROM item_status WHERE item_id = 'ITEM1700470';
UPDATE item SET current_status = 'reclaimed' WHERE item_id = 'ITEM1700470';

-- 4. 該會員符合此物品的追蹤轉為 found
SELECT track_id FROM member_track
WHERE user_id = 'USER1001' AND status IN ('active', 'paused')
ORDER BY track_id FOR UPDATE;
UPDATE member_track AS mt SET status = 'found'
FROM item AS i
WHERE i.item_id = 'ITEM1700470' AND mt.user_id = 'USER1001'
  AND mt.status IN ('active', 'paused') AND mt.expires_at > now()
  AND <物品符合追蹤的類別、建築物、關鍵字、顏色條件>;
COMMIT;
-- 執行後 TRACK0263 轉為 found，不再收到通知；分析「失物追蹤成效」的「找回」依此定義
