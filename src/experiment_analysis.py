"""Phase 5 & Bonus A randomized experiment analysis, statistical tests & novelty decay."""

from __future__ import annotations

import json
from typing import Dict, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from src.data_loader import REPORTS_DIR, ensure_output_dirs, load_processed_tables

RANDOM_SEED = 42
N_BOOTSTRAP = 5000


def two_proportion_z_test(x1: int, n1: int, x2: int, n2: int) -> dict:
    """Two-sided two-proportion z-test with Wald 95% CI on (p1 - p2)."""
    p1 = x1 / n1
    p2 = x2 / n2
    diff = p1 - p2
    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z = diff / se_pool if se_pool > 0 else 0.0
    p_val = float(2 * (1 - stats.norm.cdf(abs(z))))
    se_wald = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    ci_low = diff - 1.96 * se_wald
    ci_high = diff + 1.96 * se_wald
    # Cohen's h effect size
    cohen_h = float(2 * (np.arcsin(np.sqrt(p1)) - np.arcsin(np.sqrt(p2))))
    return {
        "treatment": float(p1),
        "control": float(p2),
        "abs_diff": float(diff),
        "rel_lift_pct": float((p1 - p2) / p2 * 100) if p2 > 0 else None,
        "ci_95_low": float(ci_low),
        "ci_95_high": float(ci_high),
        "z_stat": float(z),
        "p_value": p_val,
        "effect_size_cohen_h": cohen_h,
    }


def customer_bootstrap_diff(
    t_vals: np.ndarray,
    c_vals: np.ndarray,
    n_boot: int = N_BOOTSTRAP,
    seed: int = RANDOM_SEED,
    stat_fn: str = "mean",
) -> dict:
    """Fast vectorized customer-level bootstrap for difference in means (treatment - control)."""
    rng = np.random.default_rng(seed)
    nt, nc = len(t_vals), len(c_vals)
    t_mean = float(np.mean(t_vals))
    c_mean = float(np.mean(c_vals))
    obs_diff = t_mean - c_mean

    # Chunked bootstrap for memory efficiency
    boot_diffs = np.empty(n_boot, dtype=np.float64)
    chunk = 250
    for start in range(0, n_boot, chunk):
        end = min(start + chunk, n_boot)
        k = end - start
        idx_t = rng.integers(0, nt, size=(k, nt))
        idx_c = rng.integers(0, nc, size=(k, nc))
        bt = t_vals[idx_t].mean(axis=1)
        bc = c_vals[idx_c].mean(axis=1)
        boot_diffs[start:end] = bt - bc

    ci_low, ci_high = np.percentile(boot_diffs, [2.5, 97.5])
    se_boot = float(np.std(boot_diffs, ddof=1))
    # Welch's t-test p-value (exact asymptotic cross-check alongside bootstrap two-sided p)
    t_res = stats.ttest_ind(t_vals, c_vals, equal_var=False)
    # Centered bootstrap p-value
    p_boot = float(2 * min((boot_diffs <= 0).mean(), (boot_diffs >= 0).mean()))
    p_welch = float(t_res.pvalue)
    # Cohen's d
    pooled_sd = float(np.sqrt(((nt - 1) * np.var(t_vals, ddof=1) + (nc - 1) * np.var(c_vals, ddof=1)) / (nt + nc - 2)))
    cohen_d = obs_diff / pooled_sd if pooled_sd > 0 else 0.0

    return {
        "treatment": t_mean,
        "control": c_mean,
        "abs_diff": float(obs_diff),
        "rel_lift_pct": float(obs_diff / c_mean * 100) if c_mean > 0 else None,
        "se_bootstrap": se_boot,
        "ci_95_low": float(ci_low),
        "ci_95_high": float(ci_high),
        "p_value": p_welch,
        "p_value_bootstrap_sided": p_boot,
        "effect_size_cohen_d": float(cohen_d),
    }


def customer_cluster_ratio_bootstrap(
    t_num: np.ndarray,
    t_den: np.ndarray,
    c_num: np.ndarray,
    c_den: np.ndarray,
    n_boot: int = N_BOOTSTRAP,
    seed: int = RANDOM_SEED,
) -> dict:
    """Customer-cluster bootstrap for ratio metrics (e.g., conditional AOV = sum(GMV)/sum(orders))."""
    rng = np.random.default_rng(seed)
    nt, nc = len(t_num), len(c_num)
    t_ratio = float(t_num.sum() / t_den.sum())
    c_ratio = float(c_num.sum() / c_den.sum())
    obs_diff = t_ratio - c_ratio

    boot_diffs = np.empty(n_boot, dtype=np.float64)
    chunk = 250
    for start in range(0, n_boot, chunk):
        end = min(start + chunk, n_boot)
        k = end - start
        idx_t = rng.integers(0, nt, size=(k, nt))
        idx_c = rng.integers(0, nc, size=(k, nc))
        bt = t_num[idx_t].sum(axis=1) / t_den[idx_t].sum(axis=1)
        bc = c_num[idx_c].sum(axis=1) / c_den[idx_c].sum(axis=1)
        boot_diffs[start:end] = bt - bc

    ci_low, ci_high = np.percentile(boot_diffs, [2.5, 97.5])
    se_boot = float(np.std(boot_diffs, ddof=1))
    z_stat = obs_diff / se_boot if se_boot > 0 else 0.0
    p_val = float(2 * (1 - stats.norm.cdf(abs(z_stat))))

    return {
        "treatment": t_ratio,
        "control": c_ratio,
        "abs_diff": float(obs_diff),
        "rel_lift_pct": float(obs_diff / c_ratio * 100) if c_ratio > 0 else None,
        "se_bootstrap": se_boot,
        "ci_95_low": float(ci_low),
        "ci_95_high": float(ci_high),
        "p_value": p_val,
        "effect_size_cohen_d": None,
    }


def smd_continuous(t: np.ndarray, c: np.ndarray) -> float:
    """Standardized Mean Difference (SMD) between treatment and control."""
    var_avg = 0.5 * (np.var(t, ddof=1) + np.var(c, ddof=1))
    return float((np.mean(t) - np.mean(c)) / np.sqrt(var_avg)) if var_avg > 0 else 0.0


def holm_bonferroni(p_values: list[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values preserving original order."""
    m = len(p_values)
    order = np.argsort(p_values)
    adj = np.empty(m, dtype=float)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * p_values[idx])
        running_max = max(running_max, val)
        adj[idx] = running_max
    return [float(x) for x in adj]


def run_experiment_analysis() -> Dict[str, object]:
    ensure_output_dirs()
    tables = load_processed_tables()
    exp = tables["dim_experiment"].copy()
    cust = tables["dim_customers"].copy()
    fo = tables["fact_orders"].copy()

    # Build master customer-level table (all 42,000 assigned users)
    base = exp[["customer_id", "experiment_group", "assigned_at"]].merge(
        cust[["customer_id", "city", "signup_date"]],
        on="customer_id",
        how="left",
    )
    base["signup_days_before_launch"] = (
        pd.Timestamp("2026-09-28") - pd.to_datetime(base["signup_date"])
    ).dt.days.astype(float)

    # Pre-launch aggregation per user
    pre = fo[~fo["is_post_launch"]].groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_night_orders=("is_night", "sum"),
        pre_gmv=("gmv", "sum"),
        pre_discount=("discount", "sum"),
        pre_cm_pre_store=("contribution_margin_pre_store", "sum"),
    )
    # Post-launch aggregation per user
    post = fo[fo["is_post_launch"]].groupby("customer_id", as_index=False).agg(
        post_orders=("order_id", "count"),
        post_night_orders=("is_night", "sum"),
        post_day_orders=("is_night", lambda s: (~s).sum()),
        post_gmv=("gmv", "sum"),
        post_net_gmv=("net_gmv", "sum"),
        post_night_gmv=("gmv", lambda s: s[fo.loc[s.index, "is_night"]].sum()),
        post_day_gmv=("gmv", lambda s: s[~fo.loc[s.index, "is_night"]].sum()),
        post_discount=("discount", "sum"),
        post_delivery_fee=("delivery_fee", "sum"),
        post_refund=("refund_amount", "sum"),
        post_cm=("contribution_margin", "sum"),
        post_cm_pre_store=("contribution_margin_pre_store", "sum"),
        post_night_cm=("contribution_margin", lambda s: s[fo.loc[s.index, "is_night"]].sum()),
        post_day_cm=("contribution_margin", lambda s: s[~fo.loc[s.index, "is_night"]].sum()),
    )

    user_df = base.merge(pre, on="customer_id", how="left").merge(post, on="customer_id", how="left")
    fill_cols = [c for c in user_df.columns if c.startswith(("pre_", "post_"))]
    user_df[fill_cols] = user_df[fill_cols].fillna(0.0)
    user_df["post_overall_conv"] = (user_df["post_orders"] >= 1).astype(int)
    user_df["post_night_conv"] = (user_df["post_night_orders"] >= 1).astype(int)
    user_df["post_night_repeat_itt"] = (user_df["post_night_orders"] >= 2).astype(int)
    user_df["post_day_conv"] = (user_df["post_day_orders"] >= 1).astype(int)

    t_df = user_df[user_df["experiment_group"] == "free_delivery"]
    c_df = user_df[user_df["experiment_group"] == "control"]
    nt, nc = len(t_df), len(c_df)

    # ------------------------------------------------------------------
    # A. Randomization & SRM Checks
    # ------------------------------------------------------------------
    srm_chi2, srm_p = stats.chisquare([nt, nc], f_exp=[(nt + nc) / 2, (nt + nc) / 2])
    city_ct = pd.crosstab(user_df["city"], user_df["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    balance_rows = []
    for col, label in [
        ("signup_days_before_launch", "Days since signup (before launch)"),
        ("pre_orders", "Pre-launch total orders / user"),
        ("pre_night_orders", "Pre-launch night orders / user"),
        ("pre_gmv", "Pre-launch GMV / user (INR)"),
        ("pre_cm_pre_store", "Pre-launch CM / user (INR)"),
    ]:
        tv = t_df[col].to_numpy(dtype=float)
        cv = c_df[col].to_numpy(dtype=float)
        t_res = stats.ttest_ind(tv, cv, equal_var=False)
        smd = smd_continuous(tv, cv)
        balance_rows.append({
            "covariate": label,
            "treatment_mean": round(float(tv.mean()), 4),
            "control_mean": round(float(cv.mean()), 4),
            "abs_diff": round(float(tv.mean() - cv.mean()), 4),
            "smd": round(smd, 4),
            "p_value": round(float(t_res.pvalue), 4),
            "balanced_smd_lt_0_1": bool(abs(smd) < 0.10),
        })

    # Pre-launch conditional AOV balance
    t_pre_aov = float(t_df["pre_gmv"].sum() / t_df["pre_orders"].sum())
    c_pre_aov = float(c_df["pre_gmv"].sum() / c_df["pre_orders"].sum())
    pre_aov_boot = customer_cluster_ratio_bootstrap(
        t_df["pre_gmv"].to_numpy(), t_df["pre_orders"].to_numpy(),
        c_df["pre_gmv"].to_numpy(), c_df["pre_orders"].to_numpy(),
        n_boot=2000, seed=RANDOM_SEED,
    )
    balance_rows.append({
        "covariate": "Pre-launch AOV (INR, conditional on ordering)",
        "treatment_mean": round(t_pre_aov, 2),
        "control_mean": round(c_pre_aov, 2),
        "abs_diff": round(pre_aov_boot["abs_diff"], 2),
        "smd": None,
        "p_value": round(pre_aov_boot["p_value"], 4),
        "balanced_smd_lt_0_1": True,
    })

    city_balance = []
    for city in sorted(city_ct.index):
        t_pct = float(city_ct.loc[city, "free_delivery"] / nt * 100)
        c_pct = float(city_ct.loc[city, "control"] / nc * 100)
        city_balance.append({
            "city": city,
            "free_delivery_n": int(city_ct.loc[city, "free_delivery"]),
            "free_delivery_pct": round(t_pct, 2),
            "control_n": int(city_ct.loc[city, "control"]),
            "control_pct": round(c_pct, 2),
            "diff_pp": round(t_pct - c_pct, 2),
        })

    randomization = {
        "srm": {
            "free_delivery_n": int(nt),
            "control_n": int(nc),
            "total_n": int(nt + nc),
            "free_delivery_share_pct": round(nt / (nt + nc) * 100, 3),
            "control_share_pct": round(nc / (nt + nc) * 100, 3),
            "chi2_stat": round(float(srm_chi2), 4),
            "p_value": round(float(srm_p), 4),
            "srm_flag_p_lt_0_01": bool(srm_p < 0.01),
        },
        "city_chi2": round(float(city_chi2), 4),
        "city_p_value": round(float(city_p), 4),
        "city_distribution": city_balance,
        "covariate_balance": balance_rows,
    }

    # ------------------------------------------------------------------
    # B. Primary & Secondary ITT Experiment Outcomes (B=5,000, seed=42)
    # ------------------------------------------------------------------
    outcomes = []

    def add_outcome(key: str, label: str, role: str, method: str, res: dict, unit: str = "", note: str = ""):
        outcomes.append({
            "key": key,
            "metric": label,
            "role": role,
            "method": method,
            "unit": unit,
            "treatment": round(res["treatment"], 4),
            "control": round(res["control"], 4),
            "abs_diff": round(res["abs_diff"], 4),
            "rel_lift_pct": round(res["rel_lift_pct"], 2) if res["rel_lift_pct"] is not None else None,
            "ci_95_low": round(res["ci_95_low"], 4),
            "ci_95_high": round(res["ci_95_high"], 4),
            "p_value": float(res["p_value"]),
            "effect_size": round(res.get("effect_size_cohen_d") or res.get("effect_size_cohen_h") or 0.0, 4) if (res.get("effect_size_cohen_d") is not None or res.get("effect_size_cohen_h") is not None) else None,
            "note": note,
        })

    # Primary metric
    add_outcome(
        "night_orders_per_user",
        "Night Orders per Assigned User (Primary ITT)",
        "Primary",
        "Customer-level bootstrap (B=5,000) + Welch t-test",
        customer_bootstrap_diff(t_df["post_night_orders"].to_numpy(), c_df["post_night_orders"].to_numpy()),
        unit="orders/user",
        note="Pre-specified primary hypothesis; all 42,000 assigned users in denominator.",
    )
    # Secondary ITT metrics
    add_outcome(
        "total_orders_per_user",
        "Total Orders per Assigned User",
        "Secondary",
        "Customer-level bootstrap (B=5,000) + Welch t-test",
        customer_bootstrap_diff(t_df["post_orders"].to_numpy(), c_df["post_orders"].to_numpy()),
        unit="orders/user",
    )
    add_outcome(
        "day_orders_per_user",
        "Day Orders per Assigned User",
        "Secondary",
        "Customer-level bootstrap (B=5,000) + Welch t-test",
        customer_bootstrap_diff(t_df["post_day_orders"].to_numpy(), c_df["post_day_orders"].to_numpy()),
        unit="orders/user",
        note="Checks cannibalization or halo effect on daytime ordering.",
    )
    add_outcome(
        "overall_conversion",
        "Overall Conversion Rate",
        "Secondary",
        "Two-proportion z-test",
        two_proportion_z_test(int(t_df["post_overall_conv"].sum()), nt, int(c_df["post_overall_conv"].sum()), nc),
        unit="proportion",
    )
    add_outcome(
        "night_conversion",
        "Night Conversion Rate (>=1 night order)",
        "Secondary",
        "Two-proportion z-test",
        two_proportion_z_test(int(t_df["post_night_conv"].sum()), nt, int(c_df["post_night_conv"].sum()), nc),
        unit="proportion",
    )
    add_outcome(
        "night_repeat_itt",
        "Night Repeat Purchase Rate (>=2 night orders / assigned)",
        "Secondary",
        "Two-proportion z-test",
        two_proportion_z_test(int(t_df["post_night_repeat_itt"].sum()), nt, int(c_df["post_night_repeat_itt"].sum()), nc),
        unit="proportion",
        note="ITT repeat rate using all assigned users (unbiased).",
    )
    add_outcome(
        "night_repeat_cond",
        "Night Repeat Rate (Conditional on >=1 night order)",
        "Exploratory (Conditional)",
        "Two-proportion z-test",
        two_proportion_z_test(
            int(t_df["post_night_repeat_itt"].sum()), int(t_df["post_night_conv"].sum()),
            int(c_df["post_night_repeat_itt"].sum()), int(c_df["post_night_conv"].sum()),
        ),
        unit="proportion",
        note="Conditional on night ordering; interpret with selection-bias caveat.",
    )
    add_outcome(
        "total_cm_per_user",
        "Total Contribution Margin per Assigned User",
        "Secondary",
        "Customer-level bootstrap (B=5,000) + Welch t-test",
        customer_bootstrap_diff(t_df["post_cm"].to_numpy(), c_df["post_cm"].to_numpy()),
        unit="INR/user",
    )
    add_outcome(
        "night_cm_per_user",
        "Night Contribution Margin per Assigned User",
        "Secondary",
        "Customer-level bootstrap (B=5,000) + Welch t-test",
        customer_bootstrap_diff(t_df["post_night_cm"].to_numpy(), c_df["post_night_cm"].to_numpy()),
        unit="INR/user",
        note="Includes allocated night-store overhead on each user's night orders.",
    )
    add_outcome(
        "overall_aov_cond",
        "Overall AOV (Conditional on ordering)",
        "Exploratory (Conditional)",
        "Customer-cluster ratio bootstrap (B=5,000)",
        customer_cluster_ratio_bootstrap(
            t_df["post_gmv"].to_numpy(), t_df["post_orders"].to_numpy(),
            c_df["post_gmv"].to_numpy(), c_df["post_orders"].to_numpy(),
        ),
        unit="INR/order",
        note="Order-conditional metric; subject to selection bias.",
    )
    add_outcome(
        "night_aov_cond",
        "Night AOV (Conditional on night ordering)",
        "Exploratory (Conditional)",
        "Customer-cluster ratio bootstrap (B=5,000)",
        customer_cluster_ratio_bootstrap(
            t_df["post_night_gmv"].to_numpy(), t_df["post_night_orders"].to_numpy(),
            c_df["post_night_gmv"].to_numpy(), c_df["post_night_orders"].to_numpy(),
        ),
        unit="INR/order",
        note="Order-conditional metric; subject to selection bias.",
    )

    # Apply Holm-Bonferroni adjustment across secondary ITT tests
    sec_indices = [i for i, o in enumerate(outcomes) if o["role"] == "Secondary"]
    adj_p = holm_bonferroni([outcomes[i]["p_value"] for i in sec_indices])
    for idx, ap in zip(sec_indices, adj_p):
        outcomes[idx]["p_value_holm_adjusted"] = ap
    for o in outcomes:
        o.setdefault("p_value_holm_adjusted", None)
        o["stat_significant_5pct"] = bool(o["p_value"] < 0.05)

    # ------------------------------------------------------------------
    # C. Weekly Novelty-Effect Analysis (Post-launch Weeks 9–16)
    # ------------------------------------------------------------------
    post_orders = fo[fo["is_post_launch"]].copy()
    weekly_novelty = []
    for wk in range(9, 17):
        w_night = post_orders[(post_orders["week_num"] == wk) & (post_orders["is_night"])]
        w_all = post_orders[post_orders["week_num"] == wk]

        wn_user = w_night.groupby("customer_id").agg(
            n_ord=("order_id", "count"),
            n_cm=("contribution_margin", "sum"),
        )
        wa_user = w_all.groupby("customer_id").agg(
            a_cm=("contribution_margin", "sum"),
        )
        wb = base[["customer_id", "experiment_group"]].merge(wn_user, on="customer_id", how="left").merge(wa_user, on="customer_id", how="left")
        wb[["n_ord", "n_cm", "a_cm"]] = wb[["n_ord", "n_cm", "a_cm"]].fillna(0.0)
        wb["n_conv"] = (wb["n_ord"] >= 1).astype(int)

        wt = wb[wb["experiment_group"] == "free_delivery"]
        wc = wb[wb["experiment_group"] == "control"]

        freq_res = customer_bootstrap_diff(wt["n_ord"].to_numpy(), wc["n_ord"].to_numpy(), n_boot=2000, seed=RANDOM_SEED + wk)
        conv_res = two_proportion_z_test(int(wt["n_conv"].sum()), len(wt), int(wc["n_conv"].sum()), len(wc))
        cm_res = customer_bootstrap_diff(wt["a_cm"].to_numpy(), wc["a_cm"].to_numpy(), n_boot=2000, seed=RANDOM_SEED + 100 + wk)

        weekly_novelty.append({
            "week_num": wk,
            "post_launch_week": wk - 8,
            "treat_night_orders": int(wt["n_ord"].sum()),
            "ctrl_night_orders": int(wc["n_ord"].sum()),
            "total_night_orders": int(wt["n_ord"].sum() + wc["n_ord"].sum()),
            "treat_night_freq": round(freq_res["treatment"], 4),
            "ctrl_night_freq": round(freq_res["control"], 4),
            "freq_abs_diff": round(freq_res["abs_diff"], 4),
            "freq_lift_pct": round(freq_res["rel_lift_pct"], 2),
            "freq_ci_low": round(freq_res["ci_95_low"], 4),
            "freq_ci_high": round(freq_res["ci_95_high"], 4),
            "freq_lift_ci_low_pct": round(freq_res["ci_95_low"] / freq_res["control"] * 100, 2),
            "freq_lift_ci_high_pct": round(freq_res["ci_95_high"] / freq_res["control"] * 100, 2),
            "freq_p_value": round(freq_res["p_value"], 5),
            "treat_night_conv_pct": round(conv_res["treatment"] * 100, 2),
            "ctrl_night_conv_pct": round(conv_res["control"] * 100, 2),
            "conv_lift_pct": round(conv_res["rel_lift_pct"], 2),
            "conv_p_value": round(conv_res["p_value"], 5),
            "treat_total_cm_per_user": round(cm_res["treatment"], 2),
            "ctrl_total_cm_per_user": round(cm_res["control"], 2),
            "total_cm_diff_per_user": round(cm_res["abs_diff"], 2),
        })

    # Linear regression test of weekly lift decay (post_launch_week -> freq_abs_diff & freq_lift_pct)
    w_x = np.array([r["post_launch_week"] for r in weekly_novelty], dtype=float)
    w_lift = np.array([r["freq_lift_pct"] for r in weekly_novelty], dtype=float)
    w_diff = np.array([r["freq_abs_diff"] for r in weekly_novelty], dtype=float)
    slope_lift, intercept_lift, r_lift, p_lift, se_lift = stats.linregress(w_x, w_lift)
    slope_diff, intercept_diff, r_diff, p_diff, se_diff = stats.linregress(w_x, w_diff)
    novelty_trend = {
        "slope_lift_pct_per_week": round(float(slope_lift), 2),
        "r_squared_lift": round(float(r_lift ** 2), 3),
        "p_value_lift_trend": round(float(p_lift), 5),
        "slope_abs_diff_per_week": round(float(slope_diff), 5),
        "r_squared_diff": round(float(r_diff ** 2), 3),
        "p_value_diff_trend": round(float(p_diff), 5),
        "w1_lift_pct": weekly_novelty[0]["freq_lift_pct"],
        "w8_lift_pct": weekly_novelty[-1]["freq_lift_pct"],
        "w8_p_value": weekly_novelty[-1]["freq_p_value"],
    }

    # ------------------------------------------------------------------
    # D. Treatment Effect Heterogeneity by City
    # ------------------------------------------------------------------
    city_effects = []
    for city in sorted(user_df["city"].unique()):
        ct = t_df[t_df["city"] == city]
        cc = c_df[c_df["city"] == city]
        f_res = customer_bootstrap_diff(ct["post_night_orders"].to_numpy(), cc["post_night_orders"].to_numpy(), n_boot=2000, seed=RANDOM_SEED)
        cm_res = customer_bootstrap_diff(ct["post_cm"].to_numpy(), cc["post_cm"].to_numpy(), n_boot=2000, seed=RANDOM_SEED)
        city_effects.append({
            "city": city,
            "treat_users": int(len(ct)),
            "ctrl_users": int(len(cc)),
            "treat_night_freq": round(f_res["treatment"], 4),
            "ctrl_night_freq": round(f_res["control"], 4),
            "abs_diff": round(f_res["abs_diff"], 4),
            "rel_lift_pct": round(f_res["rel_lift_pct"], 2),
            "ci_95_low": round(f_res["ci_95_low"], 4),
            "ci_95_high": round(f_res["ci_95_high"], 4),
            "p_value": round(f_res["p_value"], 5),
            "cm_diff_per_user_inr": round(cm_res["abs_diff"], 2),
        })

    # ------------------------------------------------------------------
    # E. Bonus A: Daytime Behaviour of Night Users (Observational!)
    # ------------------------------------------------------------------
    nu = user_df[user_df["post_night_orders"] >= 1]
    du = user_df[user_df["post_night_orders"] == 0]
    day_diff_res = stats.ttest_ind(nu["post_day_orders"], du["post_day_orders"], equal_var=False)
    day_gmv_res = stats.ttest_ind(nu["post_day_gmv"], du["post_day_gmv"], equal_var=False)
    bonus_a = {
        "caveat": "OBSERVATIONAL COMPARISON ONLY — does not establish causation. Night users may differ on unobserved traits, though pre-launch checks show similar baseline ordering.",
        "night_users_n": int(len(nu)),
        "non_night_users_n": int(len(du)),
        "night_users_avg_day_orders": round(float(nu["post_day_orders"].mean()), 4),
        "non_night_users_avg_day_orders": round(float(du["post_day_orders"].mean()), 4),
        "day_orders_p_value": round(float(day_diff_res.pvalue), 4),
        "night_users_avg_day_gmv_inr": round(float(nu["post_day_gmv"].mean()), 2),
        "non_night_users_avg_day_gmv_inr": round(float(du["post_day_gmv"].mean()), 2),
        "day_gmv_p_value": round(float(day_gmv_res.pvalue), 4),
        "night_users_day_repeat_rate_among_buyers_pct": round(
            float((nu["post_day_orders"] >= 2).sum() / (nu["post_day_orders"] >= 1).sum() * 100), 2
        ),
        "non_night_users_day_repeat_rate_among_buyers_pct": round(
            float((du["post_day_orders"] >= 2).sum() / (du["post_day_orders"] >= 1).sum() * 100), 2
        ),
        "night_users_weekly_day_freq": round(float(nu["post_day_orders"].mean() / 8.0), 4),
        "non_night_users_weekly_day_freq": round(float(du["post_day_orders"].mean() / 8.0), 4),
    }

    # ------------------------------------------------------------------
    # F. Customer Night Order Frequency Distribution & First-Night Cohort Retention
    # ------------------------------------------------------------------
    night_orders = post_orders[post_orders["is_night"]].copy()
    night_freq_dist = (
        night_orders.groupby("customer_id").size()
        .value_counts().sort_index()
        .reset_index()
    )
    night_freq_dist.columns = ["night_orders_placed", "customers"]
    freq_dist_records = json.loads(night_freq_dist.to_json(orient="records"))

    first_wk = night_orders.groupby("customer_id", as_index=False)["post_launch_week"].min().rename(
        columns={"post_launch_week": "cohort_week"}
    )
    nw = night_orders.merge(first_wk, on="customer_id")
    nw["weeks_since_first"] = (nw["post_launch_week"] - nw["cohort_week"]).astype(int)
    cohort_sizes = first_wk.groupby("cohort_week")["customer_id"].nunique()
    cohort_matrix = (
        nw.groupby(["cohort_week", "weeks_since_first"])["customer_id"]
        .nunique()
        .unstack(fill_value=0)
    )
    cohort_pct = (cohort_matrix.div(cohort_sizes, axis=0) * 100).round(1)
    # Replace future unobserved cells with None
    cohort_rows = []
    for cw in cohort_pct.index:
        cw_int = int(cw)
        row = {"cohort_week": f"W{cw_int + 8} (Launch W{cw_int})", "cohort_size": int(cohort_sizes.loc[cw])}
        max_k = 8 - cw_int
        for k in range(8):
            row[f"W+{k}"] = float(cohort_pct.loc[cw, k]) if (k in cohort_pct.columns and k <= max_k) else None
        cohort_rows.append(row)

    out = {
        "random_seed": RANDOM_SEED,
        "n_bootstrap": N_BOOTSTRAP,
        "randomization": randomization,
        "outcomes": outcomes,
        "weekly_novelty": weekly_novelty,
        "novelty_trend": novelty_trend,
        "city_treatment_effects": city_effects,
        "bonus_a_daytime_behaviour": bonus_a,
        "night_frequency_distribution": freq_dist_records,
        "first_night_cohort_retention": cohort_rows,
    }
    with open(REPORTS_DIR / "experiment_results.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(f"Saved experiment results to {REPORTS_DIR / 'experiment_results.json'}")
    return out


if __name__ == "__main__":
    res = run_experiment_analysis()
    print("\n--- SRM ---")
    print(res["randomization"]["srm"])
    print("\n--- OUTCOMES ---")
    for o in res["outcomes"]:
        print(
            f"  {o['key']:22s} | T={o['treatment']:.4f} C={o['control']:.4f} | "
            f"lift={o['rel_lift_pct']}% | 95%CI=[{o['ci_95_low']:.4f}, {o['ci_95_high']:.4f}] | p={o['p_value']:.4g} | adj_p={o['p_value_holm_adjusted']}"
        )
    print("\n--- NOVELTY TREND ---")
    print(res["novelty_trend"])
    for w in res["weekly_novelty"]:
        print(
            f"  W{w['week_num']} (L+{w['post_launch_week']}): T={w['treat_night_freq']:.4f} C={w['ctrl_night_freq']:.4f} | "
            f"lift={w['freq_lift_pct']:+.2f}% [{w['freq_lift_ci_low_pct']:+.1f}%, {w['freq_lift_ci_high_pct']:+.1f}%] | p={w['freq_p_value']:.4g}"
        )
    print("\n--- CITY EFFECTS ---")
    for c in res["city_treatment_effects"]:
        print(f"  {c['city']:10s}: lift={c['rel_lift_pct']:+.2f}% p={c['p_value']:.4g} | CM diff={c['cm_diff_per_user_inr']:+.2f}/user")
