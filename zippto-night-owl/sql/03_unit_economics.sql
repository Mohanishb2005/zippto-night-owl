-- Margin per order by hour band and city, since launch (run after 01_clean.sql).
SELECT city,
  CASE WHEN hr<4 THEN '00-04' WHEN hr<6 THEN '04-06' WHEN hr<12 THEN '06-12'
       WHEN hr<18 THEN '12-18' WHEN hr<22 THEN '18-22' ELSE '22-24' END AS hour_band,
  COUNT(*) AS orders, AVG(gmv) AS gmv, AVG(discount) AS discount,
  AVG(net_revenue) AS net_revenue, AVG(rider_cost) AS rider_cost,
  AVG(packaging_cost) AS packaging, AVG(store_cost) AS night_store_cost,
  AVG(cm) AS margin_per_order, AVG(cm - refund) AS margin_after_full_refunds
FROM orders_clean WHERE since_launch
GROUP BY ALL ORDER BY ALL;
