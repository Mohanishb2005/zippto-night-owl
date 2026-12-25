-- Zippto Night Owl: cleaning. Run by run.py (DuckDB). {data} = folder with the raw CSVs.
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('{data}/orders.csv', header=true, all_varchar=true);

CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('{data}/stores.csv', header=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('{data}/customers.csv', header=true);
CREATE OR REPLACE TABLE assignment AS SELECT * FROM read_csv('{data}/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('{data}/cost_rider_by_hour.csv', header=true);

-- Step 1: one time zone (IST) and one spelling per city.
-- legacy_pos stamps end in Z (UTC); app stamps are already IST.
CREATE OR REPLACE TABLE typed AS
SELECT order_id, customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
       THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL '330 minutes'
       ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS ts_ist,
  status,
  CAST(gmv AS DOUBLE) AS gmv, CAST(discount AS DOUBLE) AS discount,
  CAST(delivery_fee AS DOUBLE) AS delivery_fee, NULLIF(promo_code,'') AS promo_code,
  CAST(promised_minutes AS INT) AS promised_minutes,
  TRY_CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
  lower(is_test) = 'true' AS is_test
FROM raw_orders;

-- Step 2: remove duplicates AFTER normalising, so app/legacy copies of one order match.
CREATE OR REPLACE TABLE dedup AS SELECT DISTINCT * FROM typed;

-- Step 3: drop test orders.
CREATE OR REPLACE TABLE clean_rows AS SELECT * FROM dedup WHERE NOT is_test;

-- Step 4: fold each refund row into its original order.
-- A refund takes the original order's time, so it stays in the same day/night and launch window.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id, '-R$', '') AS order_id, -SUM(gmv) AS refund
FROM clean_rows WHERE status = 'REFUNDED' GROUP BY 1;

-- One row per delivered order, with margin parts.
CREATE OR REPLACE TABLE base AS
SELECT o.*, COALESCE(r.refund, 0) AS refund,
  hour(o.ts_ist) AS hr,
  CASE WHEN hour(o.ts_ist) < 4 THEN 'night' ELSE 'day' END AS daypart,
  o.ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
  CAST(date_trunc('week', o.ts_ist) AS DATE) AS week_start,
  COALESCE(a.experiment_group, 'unassigned') AS experiment_group,
  0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
  c.rider_cost_per_order AS rider_cost,
  7.0 AS packaging_cost
FROM clean_rows o
LEFT JOIN refunds r USING (order_id)
LEFT JOIN rider_cost c ON c.hour = hour(o.ts_ist)
LEFT JOIN assignment a USING (customer_id)
WHERE o.status = 'DELIVERED';

-- Night store cost: every night-enabled store, every night since launch, orders or not.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(d.d AS DATE) AS night_date, 2300.0 AS cost
FROM stores s
CROSS JOIN (SELECT unnest(generate_series(TIMESTAMP '2026-09-28',
            (SELECT date_trunc('day', max(ts_ist)) FROM base), INTERVAL 1 DAY)) AS d) d
WHERE s.night_enabled;

-- Cost sheet: each store-night's cost is spread over that store-night's orders.
-- A store-night with zero orders would still be paid: its cost goes to the city's other night orders.
CREATE OR REPLACE TABLE store_night_orders AS
SELECT n.store_id, n.city, n.night_date, n.cost, COUNT(b.order_id) AS orders
FROM store_nights n
LEFT JOIN base b ON b.store_id=n.store_id AND CAST(b.ts_ist AS DATE)=n.night_date AND b.daypart='night'
GROUP BY ALL;

CREATE OR REPLACE TABLE empty_night_share AS
SELECT city, COALESCE(SUM(cost) FILTER (WHERE orders=0),0) / NULLIF(SUM(orders),0) AS extra
FROM store_night_orders GROUP BY city;

CREATE OR REPLACE TABLE orders_clean AS
SELECT b.*, COALESCE(s.cost / s.orders + e.extra, 0) AS store_cost,
  b.net_revenue - b.rider_cost - b.packaging_cost - COALESCE(s.cost / s.orders + e.extra, 0) AS cm
FROM base b
LEFT JOIN store_night_orders s
  ON b.daypart='night' AND b.since_launch AND s.store_id=b.store_id AND s.night_date=CAST(b.ts_ist AS DATE)
LEFT JOIN empty_night_share e ON e.city=s.city;
