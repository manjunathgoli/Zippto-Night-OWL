-- =============================================================================
-- Zippto Night Owl: 04 Experiment Analysis & Customer Behaviour (DuckDB SQL)
-- =============================================================================

-- EXP1: Randomization balance check — pre-launch activity & demographics (all 42,000 assigned users)
WITH pre_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_orders,
        SUM(gmv) AS pre_gmv,
        SUM(discount) AS pre_discount,
        SUM(delivery_fee) AS pre_delivery_fee,
        SUM(contribution_margin_pre_store) AS pre_cm_pre_store
    FROM fact_orders
    WHERE is_post_launch = FALSE
    GROUP BY customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 3) AS share_pct,
    ROUND(AVG(COALESCE(p.pre_orders, 0)), 4) AS avg_pre_orders,
    ROUND(AVG(COALESCE(p.pre_gmv, 0)), 2) AS avg_pre_gmv_inr,
    ROUND(SUM(COALESCE(p.pre_gmv, 0)) / NULLIF(SUM(COALESCE(p.pre_orders, 0)), 0), 2) AS pre_aov_inr,
    ROUND(AVG(COALESCE(p.pre_cm_pre_store, 0)), 2) AS avg_pre_cm_inr
FROM dim_experiment e
LEFT JOIN pre_orders p ON e.customer_id = p.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- EXP2: Intention-to-treat post-launch summary (all 42,000 assigned users)
WITH post_user AS (
    SELECT
        customer_id,
        COUNT(*) AS total_orders,
        SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
        SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
        SUM(gmv) AS total_gmv,
        SUM(CASE WHEN is_night THEN gmv ELSE 0 END) AS night_gmv,
        SUM(discount) AS total_discount,
        SUM(delivery_fee) AS total_delivery_fee,
        SUM(contribution_margin) AS total_cm,
        SUM(contribution_margin_pre_store) AS total_cm_pre_store,
        SUM(CASE WHEN is_night THEN contribution_margin ELSE 0 END) AS night_cm
    FROM fact_orders
    WHERE is_post_launch = TRUE
    GROUP BY customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(CASE WHEN COALESCE(p.total_orders, 0) >= 1 THEN 1 ELSE 0 END) AS overall_converters,
    SUM(CASE WHEN COALESCE(p.night_orders, 0) >= 1 THEN 1 ELSE 0 END) AS night_converters,
    SUM(CASE WHEN COALESCE(p.night_orders, 0) >= 2 THEN 1 ELSE 0 END) AS night_repeaters,
    ROUND(SUM(CASE WHEN COALESCE(p.total_orders, 0) >= 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS overall_conv_pct,
    ROUND(SUM(CASE WHEN COALESCE(p.night_orders, 0) >= 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS night_conv_pct,
    ROUND(SUM(COALESCE(p.total_orders, 0)) * 1.0 / COUNT(*), 4) AS total_orders_per_user,
    ROUND(SUM(COALESCE(p.night_orders, 0)) * 1.0 / COUNT(*), 4) AS night_orders_per_user,
    ROUND(SUM(COALESCE(p.day_orders, 0)) * 1.0 / COUNT(*), 4) AS day_orders_per_user,
    ROUND(SUM(COALESCE(p.total_gmv, 0)) / NULLIF(SUM(COALESCE(p.total_orders, 0)), 0), 2) AS overall_aov_cond_inr,
    ROUND(SUM(COALESCE(p.night_gmv, 0)) / NULLIF(SUM(COALESCE(p.night_orders, 0)), 0), 2) AS night_aov_cond_inr,
    ROUND(SUM(COALESCE(p.total_cm, 0)) / COUNT(*), 2) AS total_cm_per_user_inr,
    ROUND(SUM(COALESCE(p.night_cm, 0)) / COUNT(*), 2) AS night_cm_per_user_inr,
    ROUND(SUM(COALESCE(p.total_cm, 0)), 2) AS total_cm_inr,
    ROUND(SUM(COALESCE(p.night_cm, 0)), 2) AS total_night_cm_inr
FROM dim_experiment e
LEFT JOIN post_user p ON e.customer_id = p.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- EXP3: Weekly novelty effect table (post-launch Weeks 9-16)
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM dim_experiment
    GROUP BY experiment_group
),
wk AS (
    SELECT
        week_num,
        CAST(post_launch_week AS INT) AS post_launch_week,
        experiment_group,
        COUNT(*) AS total_orders,
        SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
        COUNT(DISTINCT CASE WHEN is_night THEN customer_id END) AS night_users,
        SUM(contribution_margin) AS total_cm,
        SUM(CASE WHEN is_night THEN contribution_margin ELSE 0 END) AS night_cm
    FROM fact_orders
    WHERE is_post_launch = TRUE
    GROUP BY week_num, post_launch_week, experiment_group
)
SELECT
    w.week_num,
    w.post_launch_week,
    w.experiment_group,
    a.assigned_users,
    w.night_orders,
    ROUND(w.night_orders * 1.0 / a.assigned_users, 4) AS night_orders_per_user,
    ROUND(w.night_users * 100.0 / a.assigned_users, 2) AS night_conv_pct,
    ROUND(w.total_cm / a.assigned_users, 2) AS total_cm_per_user_inr,
    ROUND(w.night_cm / a.assigned_users, 2) AS night_cm_per_user_inr
FROM wk w
JOIN assigned a ON w.experiment_group = a.experiment_group
ORDER BY w.week_num, w.experiment_group DESC;

-- EXP4: Bonus A — Observational comparison: Do night users order more during the day?
WITH user_post AS (
    SELECT
        c.customer_id,
        c.city,
        c.experiment_group,
        COUNT(CASE WHEN o.is_night THEN 1 END) AS night_orders,
        COUNT(CASE WHEN NOT o.is_night THEN 1 END) AS day_orders,
        COALESCE(SUM(CASE WHEN NOT o.is_night THEN o.gmv ELSE 0 END), 0) AS day_gmv
    FROM dim_customers c
    LEFT JOIN fact_orders o
        ON c.customer_id = o.customer_id
        AND o.is_post_launch = TRUE
    GROUP BY c.customer_id, c.city, c.experiment_group
)
SELECT
    CASE WHEN night_orders >= 1 THEN 'Night User (>=1 night order)' ELSE 'Day-Only / Non-Night User' END AS customer_segment,
    COUNT(*) AS customer_count,
    ROUND(AVG(day_orders), 4) AS avg_day_orders_per_customer,
    ROUND(AVG(day_gmv), 2) AS avg_day_gmv_per_customer_inr,
    ROUND(SUM(CASE WHEN day_orders >= 2 THEN 1 ELSE 0 END) * 100.0 / NULLIF(SUM(CASE WHEN day_orders >= 1 THEN 1 ELSE 0 END), 0), 2) AS day_repeat_rate_among_day_buyers_pct,
    ROUND(AVG(day_orders) / 8.0, 4) AS weekly_day_order_freq
FROM user_post
GROUP BY 1
ORDER BY 1 DESC;
