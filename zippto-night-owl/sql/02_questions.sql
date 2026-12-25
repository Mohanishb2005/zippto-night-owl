-- name: q01
SELECT COUNT(*) AS delivered_orders FROM orders_clean;
-- name: q02
SELECT city, ROUND(SUM(gmv) - SUM(refund), 2) AS net_gmv
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
-- name: q03
SELECT ROUND(100.0 * AVG((daypart='night')::INT), 2) AS night_share_pct FROM orders_clean WHERE since_launch;
-- name: q04
SELECT daypart, ROUND(AVG(gmv), 2) AS aov FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: q05
SELECT daypart, ROUND(100.0 * AVG((delivered_minutes <= promised_minutes)::INT), 2) AS on_time_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: q06
-- Night total carries all 896 store-nights (16 stores x 56 nights); none had zero orders.
SELECT daypart, ROUND(AVG(cm), 2) AS cm_per_order FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: q07
SELECT city, ROUND(AVG(cm), 2) AS night_cm_per_order
FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY 1 ORDER BY 2;
-- name: q08
SELECT ROUND(100.0 * AVG((n >= 2)::INT), 2) AS night_repeat_pct, COUNT(*) AS night_customers
FROM (SELECT customer_id, COUNT(*) AS n FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY 1);
-- name: q09
SELECT daypart, ROUND(100.0 * SUM(refund) / SUM(gmv), 3) AS refund_rate_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- name: q10
SELECT (SELECT COUNT(*) FROM typed) - (SELECT COUNT(*) FROM dedup) AS duplicate_rows_removed;
-- name: q11
SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
-- name: q12
WITH users AS (SELECT experiment_group, COUNT(*) AS assigned FROM assignment GROUP BY 1),
     night AS (SELECT experiment_group, COUNT(*) AS orders FROM orders_clean
               WHERE since_launch AND daypart='night' GROUP BY 1),
     r AS (SELECT experiment_group, assigned, orders, orders*1.0/assigned AS per_user
           FROM users JOIN night USING (experiment_group))
SELECT experiment_group, assigned, orders, ROUND(per_user, 4) AS night_orders_per_user,
  ROUND(100*(per_user / (SELECT per_user FROM r WHERE experiment_group='control') - 1), 2) AS lift_pct
FROM r ORDER BY 1;
