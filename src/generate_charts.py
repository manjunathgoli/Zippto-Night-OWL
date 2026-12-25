"""Generates publication-grade high-DPI charts for final_report.pdf and cfo_memo.pdf."""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parent.parent / "reports" / ".mplcache"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

from src.data_loader import AUDIT_DIR, FIGURES_DIR, REPORTS_DIR, ensure_output_dirs, load_processed_tables

# Cohesive executive styling
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "axes.grid": True,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

NAVY = "#0F172A"
BLUE = "#2563EB"
VIOLET = "#7C3AED"
EMERALD = "#059669"
CRIMSON = "#DC2626"
AMBER = "#D97706"
SLATE = "#64748B"

CITY_COLORS = {
    "Bengaluru": BLUE,
    "Mumbai": VIOLET,
    "Gurugram": AMBER,
    "Hyderabad": CRIMSON,
}


def generate_all_charts() -> dict[str, Path]:
    ensure_output_dirs()
    tables = load_processed_tables()
    fo = tables["fact_orders"]
    post = fo[fo["is_post_launch"]]
    night = post[post["is_night"]]

    with open(AUDIT_DIR / "pipeline_summary.json", "r", encoding="utf-8") as fh:
        ps = json.load(fh)
    with open(REPORTS_DIR / "unit_economics_results.json", "r", encoding="utf-8") as fh:
        ue = json.load(fh)
    with open(REPORTS_DIR / "experiment_results.json", "r", encoding="utf-8") as fh:
        exp = json.load(fh)
    with open(REPORTS_DIR / "forecast_results.json", "r", encoding="utf-8") as fh:
        fc = json.load(fh)

    saved: dict[str, Path] = {}

    # 1. Night Margin Waterfall (Per Order)
    po = ue["financial_summary"]["night"]["per_order"]
    labels = ["Net Goods\nMargin", "Delivery\nFee", "Net\nRevenue", "Rider\nCost", "Packaging\nCost", "Pre-OH\nCM", "Store-Night\nOverhead", "Final CM\n/ Order"]
    heights = [
        po["net_goods_margin_inr"],
        po["delivery_fee_inr"],
        po["net_revenue_inr"],
        -po["rider_cost_inr"],
        -po["packaging_cost_inr"],
        po["cm_pre_store_inr"],
        -po["store_night_overhead_inr"],
        po["cm_inr"],
    ]
    bottoms = [
        0,
        po["net_goods_margin_inr"],
        0,
        po["net_revenue_inr"] - po["rider_cost_inr"],
        po["net_revenue_inr"] - po["rider_cost_inr"] - po["packaging_cost_inr"],
        0,
        po["cm_pre_store_inr"] - po["store_night_overhead_inr"],
        0,
    ]
    colors = [EMERALD, EMERALD, BLUE, CRIMSON, CRIMSON, "#0EA5E9", CRIMSON, CRIMSON]
    vals_disp = [
        f"₹{po['net_goods_margin_inr']:.1f}",
        f"+₹{po['delivery_fee_inr']:.1f}",
        f"₹{po['net_revenue_inr']:.1f}",
        f"-₹{po['rider_cost_inr']:.1f}",
        f"-₹{po['packaging_cost_inr']:.1f}",
        f"+₹{po['cm_pre_store_inr']:.1f}",
        f"-₹{po['store_night_overhead_inr']:.1f}",
        f"-₹{abs(po['cm_inr']):.2f}",
    ]

    fig, ax = plt.subplots(figsize=(9.2, 4.0), dpi=200)
    x = np.arange(len(labels))
    bars = ax.bar(x, [abs(h) for h in heights], bottom=[min(b, b + h) if h < 0 and b == 0 else b for b, h in zip(bottoms, heights)],
                  color=colors, width=0.62, zorder=3, edgecolor="white", linewidth=0.5)
    # Fix bottom for negative final bar
    bars[-1].set_y(po["cm_inr"])
    bars[-1].set_height(abs(po["cm_inr"]))
    bars[6].set_y(po["cm_inr"])
    bars[6].set_height(po["store_night_overhead_inr"])

    for i, (txt, h, b) in enumerate(zip(vals_disp, heights, bottoms)):
        if i == 7:
            y_pos = po["cm_inr"] - 7
            va = "top"
        elif i == 6:
            y_pos = po["cm_pre_store_inr"] + 3
            va = "bottom"
        elif h >= 0:
            y_pos = b + h + 3
            va = "bottom"
        else:
            y_pos = b + abs(h) + 3
            va = "bottom"
        ax.text(i, y_pos, txt, ha="center", va=va, fontsize=8.3, fontweight="bold", color=NAVY)

    ax.axhline(0, color=NAVY, linewidth=0.9, zorder=4)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.2)
    ax.set_ylabel("INR per Night Order")
    ax.set_ylim(-48, 136)
    ax.set_title("Night Order Contribution Margin Waterfall (Post-Launch, n = 29,343 Orders)", pad=12, color=NAVY)
    fig.tight_layout()
    p = FIGURES_DIR / "fig1_night_waterfall.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["waterfall"] = p

    # 2. City Night CM per Order & Orders/Store-Night vs Break-Even
    city_df = pd.DataFrame(ue["city_night_ue"]).sort_values("cm_per_order_inr")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.8), dpi=200)
    yc = np.arange(len(city_df))
    c_colors = [CRIMSON if v < -20 else AMBER for v in city_df["cm_per_order_inr"]]
    ax1.barh(yc, city_df["cm_per_order_inr"], color=c_colors, height=0.55, zorder=3)
    for i, (_, r) in enumerate(city_df.iterrows()):
        ax1.text(r["cm_per_order_inr"] - 1.5, i, f"₹{r['cm_per_order_inr']:.2f}\n({r['total_cm_inr']/1e5:.2f}L)",
                 va="center", ha="right", fontsize=7.8, fontweight="bold", color=NAVY)
    ax1.axvline(0, color=NAVY, linewidth=0.9)
    ax1.set_yticks(yc)
    ax1.set_yticklabels(city_df["city"], fontweight="bold")
    ax1.set_xlim(-78, 8)
    ax1.set_xlabel("CM per Night Order (INR)")
    ax1.set_title("Night CM / Order by City (Actual Mix)")

    w = 0.35
    ax2.bar(yc - w / 2, city_df["orders_per_store_night"], width=w, color=VIOLET, label="Actual Ord / Store-Night", zorder=3)
    ax2.axhline(ue["breakeven"]["current_mix_breakeven_orders_per_sn"], color=CRIMSON, linestyle="--", linewidth=1.4, label="Break-even (Mix: 50.1)")
    ax2.axhline(ue["breakeven"]["fee25_breakeven_orders_per_sn"], color=EMERALD, linestyle=":", linewidth=1.6, label="Break-even (₹25 Fee: 38.9)")
    for i, (_, r) in enumerate(city_df.iterrows()):
        ax2.text(i - w / 2, r["orders_per_store_night"] + 1.2, f"{r['orders_per_store_night']:.1f}", ha="center", fontsize=8, fontweight="bold", color=NAVY)
    ax2.set_xticks(yc)
    ax2.set_xticklabels(city_df["city"], fontweight="bold")
    ax2.set_ylabel("Orders per Store-Night")
    ax2.set_ylim(0, 62)
    ax2.set_title("Volume vs Break-Even Threshold")
    ax2.legend(fontsize=7.3, loc="upper left")
    fig.tight_layout()
    p = FIGURES_DIR / "fig2_city_economics.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["city_ue"] = p

    # 3. Hourly CM per Order across all 24 IST hours
    hr = post.groupby(["order_hour", "order_type"], as_index=False)["contribution_margin"].mean()
    fig, ax = plt.subplots(figsize=(9.2, 3.5), dpi=200)
    bar_cols = [VIOLET if t == "Night" else BLUE for t in hr["order_type"]]
    ax.bar(hr["order_hour"], hr["contribution_margin"], color=bar_cols, width=0.72, zorder=3)
    ax.axhline(0, color=NAVY, linewidth=0.9)
    ax.axvspan(-0.5, 3.5, color="#EDE9FE", alpha=0.45, zorder=0, label="Night Window (00:00–03:59 IST)")
    ax.set_xticks(range(0, 24))
    ax.set_xlabel("Hour of Day (IST)")
    ax.set_ylabel("Contribution Margin / Order (INR)")
    ax.set_title("Contribution Margin per Order by IST Hour (Night vs Day, Post-Launch)", color=NAVY)
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    p = FIGURES_DIR / "fig3_hourly_cm.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["hourly_cm"] = p

    # 4. Weekly Novelty Decay (TWO PANEL: absolute frequency + % lift with 95% CI)
    nov = pd.DataFrame(exp["weekly_novelty"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.7), dpi=200)
    xw = nov["post_launch_week"]
    ax1.plot(xw, nov["treat_night_freq"], marker="o", linewidth=2.4, color=VIOLET, label="Free Delivery (₹0)")
    ax1.plot(xw, nov["ctrl_night_freq"], marker="s", linewidth=2.2, linestyle="--", color=SLATE, label="Control (₹25)")
    ax1.fill_between(xw, nov["ctrl_night_freq"], nov["treat_night_freq"],
                     where=nov["treat_night_freq"] >= nov["ctrl_night_freq"], color=VIOLET, alpha=0.14)
    ax1.set_xticks(xw)
    ax1.set_xticklabels([f"W{w+8}\n(L+{w})" for w in xw], fontsize=7.8)
    ax1.set_ylabel("Night Orders / Assigned User")
    ax1.set_title("Weekly Night Order Frequency (ITT)")
    ax1.legend(fontsize=8)

    yerr_lo = nov["freq_lift_pct"] - nov["freq_lift_ci_low_pct"]
    yerr_hi = nov["freq_lift_ci_high_pct"] - nov["freq_lift_pct"]
    ax2.errorbar(xw, nov["freq_lift_pct"], yerr=[yerr_lo, yerr_hi], fmt="o-", color=CRIMSON,
                 linewidth=2.2, capsize=3.5, markersize=5.5, label="Weekly % Lift ± 95% CI")
    # Linear trend line
    z = np.polyfit(xw, nov["freq_lift_pct"], 1)
    ax2.plot(xw, np.polyval(z, xw), linestyle=":", color=NAVY, linewidth=1.6,
             label=f"Trend: {z[0]:.2f} pp/wk (R²={exp['novelty_trend']['r_squared_lift']:.2f})")
    ax2.axhline(0, color=NAVY, linewidth=0.9, linestyle="--")
    ax2.set_xticks(xw)
    ax2.set_xticklabels([f"W{w+8}\n(L+{w})" for w in xw], fontsize=7.8)
    ax2.set_ylabel("Relative Lift vs Control (%)")
    ax2.set_title("Novelty Decay: +36.6% (W1) → -0.03% (W8)")
    ax2.legend(fontsize=7.6)
    fig.tight_layout()
    p = FIGURES_DIR / "fig4_novelty_decay.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["novelty"] = p

    # 5. Control vs Free Delivery Night Unit Economics + Total CM/User Impact
    eg = pd.DataFrame(ue["night_by_experiment_group"]).sort_values("experiment_group")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.5), dpi=200)
    xg = np.arange(len(eg))
    w = 0.34
    ax1.bar(xg - w / 2, eg["avg_cm_pre_store_inr"], width=w, color=EMERALD, label="Pre-Overhead CM / Ord", zorder=3)
    ax1.bar(xg + w / 2, eg["avg_cm_inr"], width=w, color=CRIMSON, label="Final CM / Ord (incl. OH)", zorder=3)
    for i, r in eg.iterrows():
        pos = list(eg.index).index(i)
        ax1.text(pos - w / 2, r["avg_cm_pre_store_inr"] + 2, f"₹{r['avg_cm_pre_store_inr']:.1f}", ha="center", fontsize=8, fontweight="bold")
        ax1.text(pos + w / 2, r["avg_cm_inr"] - 3.5, f"-₹{abs(r['avg_cm_inr']):.1f}", ha="center", va="top", fontsize=8, fontweight="bold", color=CRIMSON)
    ax1.axhline(0, color=NAVY, linewidth=0.9)
    ax1.set_xticks(xg)
    ax1.set_xticklabels(["Control\n(₹25 Fee)", "Free Delivery\n(₹0 Fee)"], fontweight="bold")
    ax1.set_ylim(-50, 74)
    ax1.set_ylabel("INR per Night Order")
    ax1.set_title("Night Unit Economics by Arm")
    ax1.legend(fontsize=7.5)

    # Total CM by Arm (Night Loss)
    ax2.bar(xg, eg["total_cm_inr"] / 1e5, color=[AMBER, CRIMSON], width=0.52, zorder=3)
    for pos, (_, r) in enumerate(eg.iterrows()):
        ax2.text(pos, r["total_cm_inr"] / 1e5 - 0.3, f"-₹{abs(r['total_cm_inr'])/1e5:.2f} L",
                 ha="center", va="top", fontsize=9, fontweight="bold", color=NAVY)
    ax2.axhline(0, color=NAVY, linewidth=0.9)
    ax2.set_xticks(xg)
    ax2.set_xticklabels(["Control\n(13,589 orders)", "Free Delivery\n(15,754 orders)"], fontweight="bold")
    ax2.set_ylim(-7.0, 0.6)
    ax2.set_ylabel("Total 8-Week Night CM (₹ Lakh)")
    ax2.set_title("79% of Night CM Loss Comes from Free Delivery")
    fig.tight_layout()
    p = FIGURES_DIR / "fig5_experiment_economics.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["exp_ue"] = p

    # 6. Weekly Order Volume Trend (All 16 Weeks)
    wk = post_all = fo.groupby(["week_num", "order_type"], as_index=False)["order_id"].count()
    wp = wk.pivot(index="week_num", columns="order_type", values="order_id").fillna(0)
    fig, ax = plt.subplots(figsize=(9.2, 3.3), dpi=200)
    ax.bar(wp.index, wp.get("Day", 0), color=BLUE, label="Day (04:00–23:59 IST)", zorder=3)
    ax.bar(wp.index, wp.get("Night", 0), bottom=wp.get("Day", 0), color=VIOLET, label="Night (00:00–03:59 IST)", zorder=3)
    ax.axvline(8.5, color=CRIMSON, linestyle="--", linewidth=1.4, label="Night Launch (28 Sep 2026)")
    ax.set_xticks(range(1, 17))
    ax.set_ylabel("Delivered Orders")
    ax.set_xlabel("Week Number (W1 = 3 Aug 2026, W16 = 16–22 Nov 2026)")
    ax.set_title("16-Week Clean Delivered Order Volume (n = 316,981 Orders)", color=NAVY)
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    p = FIGURES_DIR / "fig6_weekly_orders_16w.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["weekly_16w"] = p

    # 7. Cohort Retention Heatmap + Frequency Distribution
    coh_df = pd.DataFrame(exp["first_night_cohort_retention"])
    z_cols = [f"W+{i}" for i in range(8)]
    z_vals = coh_df[z_cols].to_numpy(dtype=float)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.5), dpi=200, gridspec_kw={"width_ratios": [1.35, 1]})
    cmap = plt.cm.Blues.copy()
    cmap.set_bad("#F8FAFC")
    im = ax1.imshow(np.ma.masked_invalid(z_vals), aspect="auto", cmap=cmap, vmin=0, vmax=100)
    for i in range(z_vals.shape[0]):
        for j in range(z_vals.shape[1]):
            if not np.isnan(z_vals[i, j]):
                txt_col = "white" if z_vals[i, j] > 55 else NAVY
                ax1.text(j, i, f"{z_vals[i, j]:.0f}%", ha="center", va="center", fontsize=6.7, color=txt_col, fontweight="bold")
    ax1.set_xticks(range(8))
    ax1.set_xticklabels(z_cols, fontsize=7.5)
    ax1.set_yticks(range(len(coh_df)))
    ax1.set_yticklabels([r.replace(" (Launch ", "\n(") for r in coh_df["cohort_week"]], fontsize=6.8)
    ax1.set_title("First-Night Cohort Retention (%)")

    freq_df = pd.DataFrame(exp["night_frequency_distribution"])
    ax2.bar(freq_df["night_orders_placed"], freq_df["customers"], color=VIOLET, zorder=3)
    ax2.set_xticks(freq_df["night_orders_placed"])
    ax2.set_xlabel("Night Orders Placed (8 Weeks)")
    ax2.set_ylabel("Unique Customers")
    ax2.set_title("Night Order Frequency (85.7% Repeat)")
    fig.tight_layout()
    p = FIGURES_DIR / "fig7_cohorts_and_frequency.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["cohorts"] = p

    # 8. 4-Week Night Demand Forecast
    hd = pd.DataFrame(fc["historical_daily"])
    hd["order_date"] = pd.to_datetime(hd["order_date"])
    fd = pd.DataFrame(fc["forecast_daily"])
    fd["order_date"] = pd.to_datetime(fd["order_date"])
    fig, ax = plt.subplots(figsize=(9.2, 3.4), dpi=200)
    ax.plot(hd["order_date"], hd["actual_orders"], color=NAVY, linewidth=1.8, marker="o", markersize=2.8, label="Actual Night Orders")
    ax.fill_between(fd["order_date"], fd["lo_95"], fd["hi_95"], color=VIOLET, alpha=0.14, label="95% Prediction Interval")
    ax.fill_between(fd["order_date"], fd["lo_80"], fd["hi_80"], color=VIOLET, alpha=0.28, label="80% Prediction Interval")
    ax.plot(fd["order_date"], fd["forecast"], color=VIOLET, linewidth=2.2, linestyle="--", label=f"Forecast ({fc['best_model']})")
    ax.axvline(pd.Timestamp("2026-11-22"), color=CRIMSON, linestyle=":", linewidth=1.2)
    ax.set_ylabel("Daily Night Orders")
    ax.set_title("4-Week Daily Night Demand Forecast (~3,533 Orders / Week, Holdout MAPE = 3.15%)", color=NAVY)
    ax.legend(fontsize=8, loc="upper right")
    fig.autofmt_xdate()
    fig.tight_layout()
    p = FIGURES_DIR / "fig8_forecast.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["forecast"] = p

    # 9. Sensitivity Tornado / Scenario Bars (Explicitly Hypothetical)
    sc_df = pd.DataFrame(ue["sensitivity_scenarios"]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9.2, 4.1), dpi=200)
    ys = np.arange(len(sc_df))
    s_cols = [EMERALD if v >= 0 else (BLUE if "Baseline" in n else CRIMSON) for v, n in zip(sc_df["est_cm_inr"], sc_df["scenario"])]
    ax.barh(ys, sc_df["est_cm_inr"] / 1e5, color=s_cols, height=0.64, zorder=3)
    for i, (_, r) in enumerate(sc_df.iterrows()):
        val_l = r["est_cm_inr"] / 1e5
        ha = "left" if val_l >= 0 else "right"
        pad = 0.25 if val_l >= 0 else -0.25
        ax.text(val_l + pad, i, f"₹{val_l:+.2f}L (₹{r['est_cm_per_order_inr']:+.1f}/ord)",
                va="center", ha=ha, fontsize=7.2, fontweight="bold", color=NAVY)
    ax.axvline(0, color=NAVY, linewidth=1.0)
    ax.set_yticks(ys)
    ax.set_yticklabels(sc_df["scenario"], fontsize=7.5)
    ax.set_xlim(-19.5, 13.5)
    ax.set_xlabel("Estimated 8-Week Night Contribution Margin (₹ Lakh)")
    ax.set_title("Hypothetical Sensitivity Scenarios (Not Observed Results)", color=NAVY)
    fig.tight_layout()
    p = FIGURES_DIR / "fig9_sensitivity.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    saved["sensitivity"] = p

    print(f"Generated {len(saved)} high-DPI charts in {FIGURES_DIR}")
    return saved


if __name__ == "__main__":
    generate_all_charts()
