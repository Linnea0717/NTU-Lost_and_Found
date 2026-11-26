WITH track_stat AS (     -- 每筆追蹤設定了幾種條件、收到幾則通知
  SELECT mt.track_id, mt.user_id, mt.created_at,
         (EXISTS (SELECT 1 FROM track_item_types t
                  WHERE t.track_id = mt.track_id))::int
           + (EXISTS (SELECT 1 FROM track_item_buildings b
                      WHERE b.track_id = mt.track_id))::int
           + (EXISTS (SELECT 1 FROM track_item_keywords k
                      WHERE k.track_id = mt.track_id))::int
           + (EXISTS (SELECT 1 FROM track_item_colors c
                      WHERE c.track_id = mt.track_id))::int AS n_cond,
         (SELECT count(*) FROM notification n
          WHERE n.track_id = mt.track_id) AS n_noti
  FROM member_track mt
), found AS (            -- 通知過的物品由會員本人領回（出示認領碼）
  SELECT n.track_id, min(r.reclaimed_time) AS reclaimed_time
  FROM notification n
  JOIN member_track mt  ON mt.track_id = n.track_id
  JOIN item_reclaimed r ON r.item_id = n.item_id
                       AND r.claimant_user_id = mt.user_id
  GROUP BY n.track_id
)
SELECT s.n_cond,
       count(*)                                        AS tracks,
       round(avg(s.n_noti), 1)                         AS avg_noti,
       round(100.0 * avg((s.n_noti > 0)::int), 1)      AS notified_pct,
       round(100.0 * count(f.track_id) / count(*), 1)  AS found_pct,
       round(100.0 * count(f.track_id)
             / nullif(sum(s.n_noti), 0), 1)            AS hit_rate,
       round(avg(extract(epoch FROM f.reclaimed_time - s.created_at))
             / 86400, 1)                               AS days_to_found
FROM track_stat s LEFT JOIN found f USING (track_id)
GROUP BY ROLLUP (s.n_cond)
ORDER BY s.n_cond;
