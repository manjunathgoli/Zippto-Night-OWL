"""Safe, template-based natural-language 'Ask the Data' SQL query layer (Bonus C).

Executes ONLY predefined, validated DuckDB SQL templates — never unrestricted arbitrary SQL.
Works 100% offline with zero API credentials required.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

import duckdb
import pandas as pd

from src.data_loader import DATA_PROCESSED_DIR

# Predefined, safe analytical templates
TEMPLATES: List[Dict[str, str]] = [
    {
        "id": "worst_city_cm",
        "title": "Worst city by night contribution margin",
        "keywords": "worst city negative loss contribution margin night city unprofitable least profitable",
        "summary": "Ranks all 4 cities by post-launch night contribution margin per order (including full store-night overhead).",
        "sql": """
            WITH oh AS (SELECT city, SUM(store_night_cost) AS overhead FROM fact_store_nights GROUP BY city),
            n AS (SELECT city, COUNT(*) AS night_orders, SUM(net_revenue) AS net_rev,
                         SUM(rider_cost) AS rider, SUM(packaging_cost) AS pkg
                  FROM fact_orders WHERE is_post_launch AND is_night GROUP BY city)
            SELECT n.city, n.night_orders,
                   ROUND(oh.overhead, 2) AS overhead_inr,
                   ROUND((n.net_rev - n.rider - n.pkg - oh.overhead) / n.night_orders, 2) AS cm_per_order_inr,
                   ROUND(n.net_rev - n.rider - n.pkg - oh.overhead, 2) AS total_cm_inr
            FROM n JOIN oh ON n.city = oh.city
            ORDER BY cm_per_order_inr ASC
        """,
    },
    {
        "id": "night_order_share",
        "title": "Night order share since launch",
        "keywords": "share percentage night orders proportion how many night day split",
        "summary": "Share of post-launch delivered orders placed between 00:00 and 04:00 IST.",
        "sql": """
            SELECT
                SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
                SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
                COUNT(*) AS total_orders,
                ROUND(SUM(CASE WHEN is_night THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS night_share_pct
            FROM fact_orders WHERE is_post_launch
        """,
    },
    {
        "id": "free_delivery_effect",
        "title": "Free delivery experiment effect on night orders",
        "keywords": "free delivery experiment lift treatment control assigned user effect impact",
        "summary": "ITT comparison of night orders per assigned user across treatment (free_delivery) and control.",
        "sql": """
            WITH u AS (
                SELECT e.customer_id, e.experiment_group, COUNT(o.order_id) AS night_orders
                FROM dim_experiment e
                LEFT JOIN fact_orders o ON e.customer_id = o.customer_id AND o.is_post_launch AND o.is_night
                GROUP BY e.customer_id, e.experiment_group
            )
            SELECT experiment_group, COUNT(*) AS assigned_users,
                   SUM(night_orders) AS total_night_orders,
                   ROUND(SUM(night_orders) * 1.0 / COUNT(*), 4) AS night_orders_per_user
            FROM u GROUP BY experiment_group ORDER BY experiment_group DESC
        """,
    },
    {
        "id": "least_profitable_hour",
        "title": "Least profitable IST hours",
        "keywords": "hour least profitable worst hour midnight 0 1 2 3 time band",
        "summary": "Hourly contribution margin per order for all 24 IST hours since launch (sorted worst first).",
        "sql": """
            SELECT order_hour, order_type, COUNT(*) AS orders,
                   ROUND(SUM(net_revenue) / COUNT(*), 2) AS net_rev_per_ord,
                   ROUND(SUM(rider_cost) / COUNT(*), 2) AS rider_per_ord,
                   ROUND(SUM(store_night_cost) / COUNT(*), 2) AS overhead_per_ord,
                   ROUND(SUM(contribution_margin) / COUNT(*), 2) AS cm_per_order_inr
            FROM fact_orders WHERE is_post_launch
            GROUP BY order_hour, order_type
            ORDER BY cm_per_order_inr ASC
            LIMIT 8
        """,
    },
    {
        "id": "repeat_rate",
        "title": "Night customer repeat rate",
        "keywords": "repeat rate retention habit loyal customers 2 or more",
        "summary": "Percentage of customers with >=1 post-launch night order who placed 2 or more night orders.",
        "sql": """
            WITH c AS (SELECT customer_id, COUNT(*) AS n_ord FROM fact_orders WHERE is_post_launch AND is_night GROUP BY customer_id)
            SELECT COUNT(*) AS night_customers,
                   SUM(CASE WHEN n_ord >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
                   ROUND(SUM(CASE WHEN n_ord >= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS repeat_rate_pct,
                   ROUND(AVG(n_ord), 3) AS avg_night_orders
            FROM c
        """,
    },
    {
        "id": "refund_rate",
        "title": "Refund rate: Night vs Day",
        "keywords": "refund rate refunds refunded gmv return",
        "summary": "GMV refund rate (refunded GMV / original gross GMV) attributed to original order cohort.",
        "sql": """
            SELECT order_type, COUNT(*) AS orders,
                   ROUND(SUM(gmv), 2) AS gross_gmv_inr,
                   ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
                   ROUND(SUM(refund_amount) * 100.0 / SUM(gmv), 2) AS refund_rate_pct
            FROM fact_orders WHERE is_post_launch
            GROUP BY order_type ORDER BY order_type DESC
        """,
    },
    {
        "id": "on_time_pct",
        "title": "On-time delivery %: Night vs Day",
        "keywords": "on-time on time sla delivery minutes promised late speed",
        "summary": "On-time % (delivered_minutes <= promised_minutes) since launch.",
        "sql": """
            SELECT order_type, COUNT(*) AS orders,
                   ROUND(SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS on_time_pct,
                   ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
                   ROUND(AVG(promised_minutes), 2) AS avg_promised_min
            FROM fact_orders WHERE is_post_launch AND has_valid_delivery_time
            GROUP BY order_type ORDER BY order_type DESC
        """,
    },
    {
        "id": "weekly_novelty",
        "title": "Weekly experiment lift (novelty decay)",
        "keywords": "novelty week weekly decay fade persist trend over time",
        "summary": "Weekly night orders per assigned user for free_delivery vs control across Weeks 9–16.",
        "sql": """
            WITH a AS (SELECT experiment_group, COUNT(*) AS users FROM dim_experiment GROUP BY experiment_group),
            w AS (SELECT CAST(post_launch_week AS INT) AS launch_week, experiment_group, COUNT(*) AS night_orders
                  FROM fact_orders WHERE is_post_launch AND is_night GROUP BY 1, 2)
            SELECT w.launch_week,
                   ROUND(MAX(CASE WHEN w.experiment_group='free_delivery' THEN w.night_orders * 1.0 / a.users END), 4) AS treat_freq,
                   ROUND(MAX(CASE WHEN w.experiment_group='control' THEN w.night_orders * 1.0 / a.users END), 4) AS ctrl_freq,
                   ROUND((MAX(CASE WHEN w.experiment_group='free_delivery' THEN w.night_orders * 1.0 / a.users END)
                          - MAX(CASE WHEN w.experiment_group='control' THEN w.night_orders * 1.0 / a.users END)) * 100.0
                         / MAX(CASE WHEN w.experiment_group='control' THEN w.night_orders * 1.0 / a.users END), 2) AS lift_pct
            FROM w JOIN a ON w.experiment_group = a.experiment_group
            GROUP BY w.launch_week ORDER BY w.launch_week
        """,
    },
    {
        "id": "store_ranking",
        "title": "Store-level night profitability",
        "keywords": "store stores dark store best worst sben smum sgur shyd",
        "summary": "All 16 night-enabled stores ranked by total night contribution margin.",
        "sql": """
            WITH oh AS (SELECT store_id, city, SUM(store_night_cost) AS overhead FROM fact_store_nights GROUP BY 1, 2),
            o AS (SELECT store_id, COUNT(*) AS night_orders, SUM(contribution_margin_pre_store) AS cm_pre
                  FROM fact_orders WHERE is_post_launch AND is_night GROUP BY 1)
            SELECT oh.store_id, oh.city, COALESCE(o.night_orders, 0) AS night_orders,
                   ROUND(COALESCE(o.night_orders, 0) / 56.0, 1) AS orders_per_night,
                   ROUND(COALESCE(o.cm_pre, 0) - oh.overhead, 2) AS total_cm_inr,
                   ROUND((COALESCE(o.cm_pre, 0) - oh.overhead) / NULLIF(o.night_orders, 0), 2) AS cm_per_order_inr
            FROM oh LEFT JOIN o ON oh.store_id = o.store_id
            ORDER BY total_cm_inr ASC
        """,
    },
]


def match_template(question: str) -> Dict[str, str] | None:
    """Match a natural-language question to the best predefined safe SQL template."""
    q_tokens = set(re.findall(r"[a-z0-9]+", question.lower()))
    if not q_tokens:
        return None
    best_score = 0
    best_tpl = None
    for tpl in TEMPLATES:
        kw_tokens = set(re.findall(r"[a-z0-9]+", tpl["keywords"] + " " + tpl["title"].lower()))
        score = len(q_tokens & kw_tokens)
        if score > best_score:
            best_score = score
            best_tpl = tpl
    return best_tpl if best_score >= 1 else None


def answer_question(question: str) -> Tuple[Dict[str, str] | None, pd.DataFrame | None]:
    """Safely answer a user question via validated DuckDB SQL templates."""
    tpl = match_template(question)
    if tpl is None:
        return None, None
    # Query the committed parquet files through in-memory views: the .duckdb file is
    # not in the repository, so it does not exist on the deployed app.
    con = duckdb.connect(":memory:")
    try:
        for f in DATA_PROCESSED_DIR.glob("*.parquet"):
            con.execute(f"CREATE VIEW {f.stem} AS SELECT * FROM read_parquet('{f.as_posix()}')")
        df = con.execute(tpl["sql"]).df()
    finally:
        con.close()
    return tpl, df
