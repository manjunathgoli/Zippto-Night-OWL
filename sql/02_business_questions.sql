-- =============================================================================
-- Zippto Night Owl: 02 The 12 Mandatory Business Questions (DuckDB SQL)
-- Definitions:
--   Night = 00:00 <= order_time_ist < 04:00 IST; Day = all other hours
--   Since launch = created_at_ist >= '2026-09-28 00:00:00' (Weeks 9-16)
--   Cleaned delivered orders only (deduplicated, test orders removed, refunds separated)
-- =============================================================================

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS total_delivered_orders_16w,
    SUM(CASE WHEN NOT is_post_launch THEN 1 ELSE 0 END) AS pre_launch_orders_w1_w8,
    SUM(CASE WHEN is_post_launch THEN 1 ELSE 0 END) AS post_launch_orders_w9_w16
FROM fact_orders;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked descending
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(discount), 2) AS total_discounts_inr,
    ROUND(SUM(refund_amount), 2) AS total_refunds_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    ROUND(SUM(net_gmv) * 100.0 / SUM(SUM(net_gmv)) OVER (), 2) AS share_of_net_gmv_pct
FROM fact_orders
WHERE is_post_launch = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3: Share of orders since launch that are night orders (%)
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_delivered_orders,
    SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_delivered_orders,
    COUNT(*) AS total_delivered_orders,
    ROUND(SUM(CASE WHEN is_night THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS night_order_share_pct,
    ROUND(SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS day_order_share_pct
FROM fact_orders
WHERE is_post_launch = TRUE;

-- Q4: Average order value (GMV) of night and day orders since launch
SELECT
    order_type,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gross_gmv_inr,
    ROUND(SUM(gmv) / COUNT(*), 2) AS aov_gross_gmv_inr,
    ROUND(SUM(net_gmv) / COUNT(*), 2) AS avg_net_gmv_inr,
    ROUND(SUM(gmv - discount) / COUNT(*), 2) AS avg_gmv_after_discount_inr
FROM fact_orders
WHERE is_post_launch = TRUE
GROUP BY order_type
ORDER BY order_type DESC;

-- Q5: On-time % (delivered_minutes <= promised_minutes) for night and day since launch
SELECT
    order_type,
    COUNT(*) AS total_delivered_orders,
    SUM(CASE WHEN has_valid_delivery_time THEN 1 ELSE 0 END) AS valid_measured_orders,
    SUM(CASE WHEN NOT has_valid_delivery_time THEN 1 ELSE 0 END) AS excluded_invalid_orders,
    SUM(CASE WHEN has_valid_delivery_time AND delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(
        SUM(CASE WHEN has_valid_delivery_time AND delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN has_valid_delivery_time THEN 1 ELSE 0 END), 0),
        2
    ) AS on_time_pct,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min
FROM fact_orders
WHERE is_post_launch = TRUE
GROUP BY order_type
ORDER BY order_type DESC;

-- Q6: Contribution margin per order for night and day orders since launch
-- Includes full eligible store-night overhead (including zero-order store-nights if any)
WITH store_night_totals AS (
    SELECT SUM(store_night_cost) AS total_store_night_overhead
    FROM fact_store_nights
),
order_agg AS (
    SELECT
        order_type,
        COUNT(*) AS delivered_orders,
        SUM(gmv) AS gross_gmv,
        SUM(discount) AS discounts,
        SUM(refund_amount) AS refunds,
        SUM(delivery_fee) AS delivery_fees,
        SUM(net_goods_margin) AS net_goods_margin_post_refund,
        SUM(gross_margin_before_refund) AS net_goods_margin_pre_refund,
        SUM(net_revenue) AS net_revenue_post_refund,
        SUM(net_revenue_pre_refund) AS net_revenue_pre_refund,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM fact_orders
    WHERE is_post_launch = TRUE
    GROUP BY order_type
)
SELECT
    o.order_type,
    o.delivered_orders,
    ROUND(o.net_revenue_post_refund / o.delivered_orders, 2) AS net_revenue_per_order_inr,
    ROUND(o.rider_cost / o.delivered_orders, 2) AS rider_cost_per_order_inr,
    ROUND(o.packaging_cost / o.delivered_orders, 2) AS packaging_cost_per_order_inr,
    ROUND(
        CASE WHEN o.order_type = 'Night' THEN s.total_store_night_overhead / o.delivered_orders ELSE 0 END,
        2
    ) AS store_night_cost_per_order_inr,
    ROUND(
        (o.net_revenue_post_refund - o.rider_cost - o.packaging_cost
         - CASE WHEN o.order_type = 'Night' THEN s.total_store_night_overhead ELSE 0 END)
        / o.delivered_orders,
        2
    ) AS cm_per_order_post_refund_inr,
    ROUND(
        (o.net_revenue_pre_refund - o.rider_cost - o.packaging_cost
         - CASE WHEN o.order_type = 'Night' THEN s.total_store_night_overhead ELSE 0 END)
        / o.delivered_orders,
        2
    ) AS cm_per_order_pre_refund_sensitivity_inr,
    ROUND(
        o.net_revenue_post_refund - o.rider_cost - o.packaging_cost
        - CASE WHEN o.order_type = 'Night' THEN s.total_store_night_overhead ELSE 0 END,
        2
    ) AS total_cm_post_refund_inr
FROM order_agg o
CROSS JOIN store_night_totals s
ORDER BY o.order_type DESC;

-- Q7: Which city has the most negative contribution margin per night order?
WITH city_overhead AS (
    SELECT city, SUM(store_night_cost) AS city_store_night_overhead, COUNT(*) AS eligible_store_nights
    FROM fact_store_nights
    GROUP BY city
),
city_night AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(gmv) AS gross_gmv,
        SUM(net_revenue) AS net_revenue,
        SUM(net_revenue_pre_refund) AS net_revenue_pre_refund,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM fact_orders
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY city
)
SELECT
    RANK() OVER (
        ORDER BY (n.net_revenue - n.rider_cost - n.packaging_cost - o.city_store_night_overhead) / n.night_orders ASC
    ) AS worst_rank,
    n.city,
    n.night_orders,
    o.eligible_store_nights,
    ROUND(o.city_store_night_overhead, 2) AS store_night_overhead_inr,
    ROUND(o.city_store_night_overhead / n.night_orders, 2) AS overhead_per_order_inr,
    ROUND(n.net_revenue / n.night_orders, 2) AS net_revenue_per_order_inr,
    ROUND(
        (n.net_revenue - n.rider_cost - n.packaging_cost - o.city_store_night_overhead) / n.night_orders,
        2
    ) AS cm_per_night_order_inr,
    ROUND(
        (n.net_revenue_pre_refund - n.rider_cost - n.packaging_cost - o.city_store_night_overhead) / n.night_orders,
        2
    ) AS cm_per_night_order_pre_refund_inr,
    ROUND(
        n.net_revenue - n.rider_cost - n.packaging_cost - o.city_store_night_overhead,
        2
    ) AS total_city_night_cm_inr
FROM city_night n
JOIN city_overhead o ON n.city = o.city
ORDER BY cm_per_night_order_inr ASC;

-- Q8: Night repeat rate (% of customers with >=1 night order since launch who placed >=2)
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM fact_orders
    WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers_1plus,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS night_customers_2plus,
    ROUND(SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS night_repeat_rate_pct,
    ROUND(AVG(night_order_count), 3) AS avg_night_orders_per_night_customer,
    MAX(night_order_count) AS max_night_orders_single_customer
FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of original GMV) for night and day since launch
SELECT
    order_type,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN has_refund THEN 1 ELSE 0 END) AS refunded_orders_count,
    ROUND(SUM(CASE WHEN has_refund THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS order_refund_incidence_pct,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(refund_amount) * 100.0 / SUM(gmv), 2) AS gmv_refund_rate_pct
FROM fact_orders
WHERE is_post_launch = TRUE
GROUP BY order_type
ORDER BY order_type DESC;

-- Q10 & Q11 are raw-data audit counts computed before deduplication/normalization:
-- See audit/pipeline_summary.json and src/data_cleaning.py:
--   Q10 Duplicate order rows removed = 3,702 (3,477 DELIVERED + 123 REFUNDED + 102 CANCELLED)
--   Q11 Raw rows stamped in UTC ('legacy_pos' / 'Z') = 102,224
-- Verification query on distinct raw-source counts preserved in clean delivered table:
SELECT
    COUNT(*) AS clean_delivered_total,
    SUM(CASE WHEN is_utc_raw THEN 1 ELSE 0 END) AS clean_delivered_from_utc_raw,
    SUM(CASE WHEN NOT is_utc_raw THEN 1 ELSE 0 END) AS clean_delivered_from_ist_raw
FROM fact_orders;

-- Q12: Experiment — night orders per assigned user in free_delivery vs control since launch & % lift
WITH user_night AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(COUNT(o.order_id), 0) AS night_orders
    FROM dim_experiment e
    LEFT JOIN fact_orders o
        ON e.customer_id = o.customer_id
        AND o.is_post_launch = TRUE
        AND o.is_night = TRUE
    GROUP BY e.customer_id, e.experiment_group
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        SUM(CASE WHEN night_orders >= 1 THEN 1 ELSE 0 END) AS night_converters,
        SUM(night_orders) * 1.0 / COUNT(*) AS night_orders_per_assigned_user
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    night_converters,
    ROUND(night_converters * 100.0 / assigned_users, 2) AS night_conversion_pct,
    ROUND(night_orders_per_assigned_user, 4) AS night_orders_per_assigned_user,
    ROUND(
        (night_orders_per_assigned_user - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_assigned_user END) OVER ())
        * 100.0
        / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_assigned_user END) OVER (),
        2
    ) AS pct_lift_vs_control
FROM grp
ORDER BY experiment_group DESC;
