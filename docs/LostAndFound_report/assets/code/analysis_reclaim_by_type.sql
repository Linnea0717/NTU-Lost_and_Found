WITH closed AS (         -- 認領期已結束的物品：已領回，或狀態已離開 claiming
  SELECT i.type_id, r.reclaimed_time,
         extract(epoch FROM r.reclaimed_time - i.record_time) / 86400 AS days
  FROM item i LEFT JOIN item_reclaimed r USING (item_id)
  WHERE i.current_status <> 'claiming'
)
SELECT t.name                                                  AS type_name,
       count(*)                                                AS items,
       count(c.reclaimed_time)                                 AS reclaimed,
       round(100.0 * count(c.reclaimed_time) / count(*), 1)    AS reclaim_pct,
       round(avg(c.days)::numeric, 1)                          AS avg_days,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY c.days)::numeric, 1)
                                                               AS median_days,
       round(100.0 * count(*) FILTER (WHERE c.days <= 7)
             / nullif(count(c.reclaimed_time), 0), 1)          AS within_7d_pct,
       rank() OVER (ORDER BY count(c.reclaimed_time)::numeric / count(*) DESC)
                                                               AS rk
FROM closed c JOIN type t USING (type_id)
GROUP BY t.name
ORDER BY rk;
