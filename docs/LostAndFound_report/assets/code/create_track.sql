BEGIN;
-- 1. 取號：advisory lock 讓同時建立追蹤的 transaction 依序取號，commit 時釋放
SELECT pg_advisory_xact_lock(hashtext('member_track.track_id'));
SELECT MAX(substr(track_id, 6)::bigint) FROM member_track WHERE track_id ~ '^TRACK[0-9]+$';

-- 2. 追蹤本身：追蹤 30 天，從建立日（臺北時間）隔天起算，期滿隔日 00:00 到期
INSERT INTO member_track (track_id, user_id, created_at, expires_at, status)
VALUES ('TRACK0263', 'USER1001', now(),
        (date_trunc('day', now() AT TIME ZONE 'Asia/Taipei')
         + make_interval(days => 30 + 1)) AT TIME ZONE 'Asia/Taipei',
        'active');

-- 3. 條件：每種條件一張子表，可多選；沒有填的條件（此例為 keywords）不寫入，代表不限制
INSERT INTO track_item_types (track_id, type_id)
SELECT 'TRACK0263', type_id FROM unnest('{TYPE17}'::text[]) AS type_id;
INSERT INTO track_item_buildings (track_id, building_id)
SELECT 'TRACK0263', building_id FROM unnest('{BD014}'::text[]) AS building_id;
INSERT INTO track_item_colors (track_id, color_id)
SELECT 'TRACK0263', color_id FROM unnest('{COLOR01}'::text[]) AS color_id;
COMMIT;
