-- =============================================================================
-- Zippto Night Owl: 03 Unit Economics & Financial Reconciliation (DuckDB SQL)
-- =============================================================================

-- UE1: Full P&L / Financial Reconciliation Table (Post-launch Night vs Day vs Total)
SELECT
    COALESCE(order_type, 'TOTAL') AS segment,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(discount), 2) AS discounts_inr,
    ROUND(SUM(refund_amount), 2) AS refunds_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    ROUND(SUM(net_goods_margin), 2) AS net_goods_margin_inr,
    ROUND(SUM(delivery_fee), 2) AS delivery_fee_revenue_inr,
    ROUND(SUM(net_revenue), 2) AS net_revenue_inr,
    ROUND(SUM(rider_cost), 2) AS rider_cost_inr,
    ROUND(SUM(packaging_cost), 2) AS packaging_cost_inr,
    ROUND(SUM(store_night_cost), 2) AS store_night_overhead_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr,
    ROUND(SUM(contribution_margin) / COUNT(*), 2) AS cm_per_order_inr,
    ROUND(SUM(contribution_margin_after_refund), 2) AS total_cm_after_refund_inr,
    ROUND(SUM(contribution_margin_after_refund) / COUNT(*), 2) AS cm_per_order_after_refund_inr
FROM fact_orders
WHERE is_post_launch = TRUE
GROUP BY ROLLUP (order_type)
ORDER BY CASE WHEN order_type = 'Night' THEN 1 WHEN order_type = 'Day' THEN 2 ELSE 3 END;

-- UE2: Hourly unit economics across all 24 IST hours (post-launch)
SELECT
    order_hour,
    order_type,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv) / COUNT(*), 2) AS aov_inr,
    ROUND(SUM(discount) / COUNT(*), 2) AS avg_discount_inr,
    ROUND(SUM(delivery_fee) / COUNT(*), 2) AS avg_delivery_fee_inr,
    ROUND(SUM(net_revenue) / COUNT(*), 2) AS net_rev_per_order_inr,
    ROUND(SUM(rider_cost) / COUNT(*), 2) AS rider_cost_per_order_inr,
    ROUND(SUM(packaging_cost) / COUNT(*), 2) AS packaging_cost_per_order_inr,
    ROUND(SUM(store_night_cost) / COUNT(*), 2) AS store_night_cost_per_order_inr,
    ROUND(SUM(contribution_margin) / COUNT(*), 2) AS cm_per_order_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM fact_orders
WHERE is_post_launch = TRUE
GROUP BY order_hour, order_type
ORDER BY order_hour;

-- UE3: City x Hour-band profitability matrix (Night hours 00-03 split by 00-01 vs 02-03 + key Day bands)
SELECT
    city,
    hour_band,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(net_revenue) / COUNT(*), 2) AS net_rev_per_order_inr,
    ROUND(SUM(rider_cost) / COUNT(*), 2) AS rider_cost_per_order_inr,
    ROUND(SUM(store_night_cost) / COUNT(*), 2) AS store_overhead_per_order_inr,
    ROUND(SUM(contribution_margin) / COUNT(*), 2) AS cm_per_order_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM fact_orders
WHERE is_post_launch = TRUE
GROUP BY city, hour_band
ORDER BY city, hour_band;

-- UE4: Store-level night economics (16 night-enabled stores)
WITH store_oh AS (
    SELECT store_id, city, COUNT(*) AS eligible_nights, SUM(store_night_cost) AS overhead_inr,
           SUM(CASE WHEN is_zero_order_night THEN 1 ELSE 0 END) AS zero_order_nights
    FROM fact_store_nights
    GROUP BY store_id, city
),
store_ord AS (
    SELECT
        store_id,
        COUNT(*) AS night_orders,
        SUM(gmv) AS gross_gmv_inr,
        SUM(net_revenue) AS net_revenue_inr,
        SUM(rider_cost) AS rider_cost_inr,
        SUM(packaging_cost) AS packaging_cost_inr,
        SUM(contribution_margin_pre_store) AS cm_before_overhead_inr
    FROM fact_orders
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY store_id
)
SELECT
    oh.store_id,
    oh.city,
    oh.eligible_nights,
    oh.zero_order_nights,
    COALESCE(o.night_orders, 0) AS night_orders,
    ROUND(COALESCE(o.night_orders, 0) * 1.0 / oh.eligible_nights, 2) AS orders_per_store_night,
    ROUND(COALESCE(o.cm_before_overhead_inr, 0), 2) AS cm_before_overhead_inr,
    ROUND(oh.overhead_inr, 2) AS store_night_overhead_inr,
    ROUND(COALESCE(o.cm_before_overhead_inr, 0) - oh.overhead_inr, 2) AS total_store_night_cm_inr,
    ROUND((COALESCE(o.cm_before_overhead_inr, 0) - oh.overhead_inr) / NULLIF(o.night_orders, 0), 2) AS cm_per_order_inr
FROM store_oh oh
LEFT JOIN store_ord o ON oh.store_id = o.store_id
ORDER BY total_store_night_cm_inr ASC;

-- UE5: Weekly Night vs Day CM trend (Weeks 9-16)
SELECT
    week_num,
    CAST(post_launch_week AS INT) AS post_launch_week,
    order_type,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(net_revenue) / COUNT(*), 2) AS net_rev_per_order_inr,
    ROUND(SUM(contribution_margin_pre_store) / COUNT(*), 2) AS cm_pre_store_per_order_inr,
    ROUND(SUM(store_night_cost) / COUNT(*), 2) AS overhead_per_order_inr,
    ROUND(SUM(contribution_margin) / COUNT(*), 2) AS cm_per_order_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM fact_orders
WHERE is_post_launch = TRUE
GROUP BY week_num, post_launch_week, order_type
ORDER BY week_num, order_type DESC;

-- UE6: Overhead allocation reconciliation (must equal 2,060,800.00 exactly)
SELECT
    (SELECT ROUND(SUM(store_night_cost), 2) FROM fact_store_nights) AS calendar_total_overhead_inr,
    (SELECT ROUND(SUM(store_night_cost), 2) FROM fact_orders WHERE is_post_launch = TRUE AND is_night = TRUE) AS allocated_order_overhead_inr,
    (SELECT ROUND(SUM(store_night_cost), 2) FROM fact_orders WHERE is_post_launch = TRUE AND is_night = FALSE) AS day_overhead_must_be_zero,
    (SELECT ROUND(SUM(stranded_overhead), 2) FROM fact_store_nights) AS stranded_zero_order_overhead_inr;
