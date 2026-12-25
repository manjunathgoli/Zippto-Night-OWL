-- =============================================================================
-- Zippto Night Owl: 01 Data Quality & Reconciliation Audit SQL (DuckDB)
-- =============================================================================

-- DQ1: Final table row counts and distinct business keys
SELECT 'fact_orders' AS table_name, COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS distinct_keys FROM fact_orders
UNION ALL
SELECT 'fact_refunds', COUNT(*), COUNT(DISTINCT refund_id) FROM fact_refunds
UNION ALL
SELECT 'fact_cancelled', COUNT(*), COUNT(DISTINCT order_id) FROM fact_cancelled
UNION ALL
SELECT 'fact_store_nights', COUNT(*), COUNT(DISTINCT store_id || '|' || order_date_str) FROM fact_store_nights
UNION ALL
SELECT 'dim_customers', COUNT(*), COUNT(DISTINCT customer_id) FROM dim_customers
UNION ALL
SELECT 'dim_stores', COUNT(*), COUNT(DISTINCT store_id) FROM dim_stores
UNION ALL
SELECT 'dim_riders', COUNT(*), COUNT(DISTINCT rider_id) FROM dim_riders
UNION ALL
SELECT 'dim_experiment', COUNT(*), COUNT(DISTINCT customer_id) FROM dim_experiment;

-- DQ2: Raw timestamp source convention breakdown on clean delivered orders
SELECT
    source_system,
    is_utc_raw,
    COUNT(*) AS delivered_orders,
    MIN(created_at_ist_str) AS min_ist,
    MAX(created_at_ist_str) AS max_ist
FROM fact_orders
GROUP BY 1, 2
ORDER BY 1, 2;

-- DQ3: Check canonical city values & referential integrity
SELECT
    city,
    COUNT(*) AS delivered_orders,
    COUNT(DISTINCT store_id) AS stores_used,
    COUNT(DISTINCT rider_id) AS riders_used,
    COUNT(DISTINCT customer_id) AS customers_ordering
FROM fact_orders
GROUP BY 1
ORDER BY delivered_orders DESC;

-- DQ4: Refund linkage & cross-boundary verification
SELECT
    COUNT(*) AS total_refund_rows,
    COUNT(DISTINCT original_order_id) AS unique_refunded_orders,
    SUM(CASE WHEN original_city IS NULL THEN 1 ELSE 0 END) AS orphan_refunds,
    SUM(CASE WHEN original_is_night <> (EXTRACT(HOUR FROM created_at_ist) < 4) THEN 1 ELSE 0 END) AS cross_night_day_refunds,
    ROUND(SUM(refund_amount), 2) AS total_refund_amount_inr
FROM fact_refunds;

-- DQ5: Store-night calendar completeness (16 night-enabled stores x 56 nights = 896)
SELECT
    city,
    COUNT(*) AS eligible_store_nights,
    SUM(CASE WHEN is_zero_order_night THEN 1 ELSE 0 END) AS zero_order_nights,
    MIN(night_orders) AS min_orders_per_night,
    ROUND(AVG(night_orders), 2) AS avg_orders_per_night,
    MAX(night_orders) AS max_orders_per_night,
    ROUND(SUM(store_night_cost), 2) AS total_overhead_inr
FROM fact_store_nights
GROUP BY 1
ORDER BY city;

-- DQ6: Remaining data anomalies check on fact_orders (expected all zeros)
SELECT
    SUM(CASE WHEN discount > gmv THEN 1 ELSE 0 END) AS discount_gt_gmv,
    SUM(CASE WHEN discount < 0 THEN 1 ELSE 0 END) AS negative_discount,
    SUM(CASE WHEN gmv <= 0 THEN 1 ELSE 0 END) AS non_positive_gmv,
    SUM(CASE WHEN delivery_fee < 0 THEN 1 ELSE 0 END) AS negative_delivery_fee,
    SUM(CASE WHEN delivered_minutes IS NULL OR delivered_minutes <= 0 THEN 1 ELSE 0 END) AS invalid_delivered_min,
    SUM(CASE WHEN promised_minutes IS NULL OR promised_minutes <= 0 THEN 1 ELSE 0 END) AS invalid_promised_min,
    SUM(CASE WHEN experiment_group IS NULL THEN 1 ELSE 0 END) AS missing_experiment_group
FROM fact_orders;
