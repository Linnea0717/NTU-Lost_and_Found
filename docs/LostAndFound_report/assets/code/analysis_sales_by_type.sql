WITH listing AS (        -- 每一次上架，與該次上架完成付款的交易
  SELECT i.type_id, si.price, ss.start_time, s.order_time AS sold_time
  FROM selling_item si
  JOIN item i             ON i.item_id = si.item_id
  JOIN selling_session ss ON ss.session_id = si.session_id
  LEFT JOIN sales s       ON s.item_id = si.item_id
                         AND s.session_id = si.session_id
                         AND s.status = 'completed'
)
SELECT coalesce(t.name, '全部')                                AS type_name,
       count(*)                                                AS listings,
       count(l.sold_time)                                      AS sold,
       round(100.0 * count(l.sold_time) / count(*), 1)         AS sold_pct,
       round(avg(l.price))                                     AS avg_list_price,
       round(avg(l.price) FILTER (WHERE l.sold_time IS NOT NULL))
                                                               AS avg_sold_price,
       coalesce(sum(l.price) FILTER (WHERE l.sold_time IS NOT NULL), 0)
                                                               AS revenue,
       round(avg(extract(epoch FROM l.sold_time - l.start_time))
             / 3600, 1)                                        AS avg_hours_to_sell
FROM listing l JOIN type t USING (type_id)
GROUP BY ROLLUP (t.name)
ORDER BY GROUPING(t.name), revenue DESC, sold_pct DESC;
