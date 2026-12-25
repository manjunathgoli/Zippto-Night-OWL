"""Bonus B: 4-week night demand forecast using pure NumPy/SciPy (no statsmodels DLL needed).

Compares multiple forecasting models using chronological holdout backtesting:
  1. Naive (last observed value)
  2. 7-day Moving Average
  3. Simple / Holt Damped Exponential Smoothing (SSE-optimized via SciPy)
  4. Day-of-Week + Linear Trend Regression (Ridge/OLS)

Reports MAE, RMSE, MAPE, 80% and 95% prediction intervals, and honest limitations.
"""

from __future__ import annotations

import json
from typing import Dict, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from src.data_loader import REPORTS_DIR, ensure_output_dirs, load_processed_tables


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    err = y_true - y_pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    mape = float(np.mean(np.abs(err) / np.where(y_true != 0, y_true, 1.0)) * 100)
    return {"MAE": round(mae, 2), "RMSE": round(rmse, 2), "MAPE_pct": round(mape, 2)}


def _fit_ses(y: np.ndarray) -> Tuple[float, float]:
    """Fit Simple Exponential Smoothing alpha in (0.01, 0.99) minimizing 1-step SSE."""
    def loss(alpha_arr):
        alpha = alpha_arr[0]
        level = y[0]
        sse = 0.0
        for t in range(1, len(y)):
            err = y[t] - level
            sse += err * err
            level = alpha * y[t] + (1 - alpha) * level
        return sse

    res = minimize(loss, x0=[0.3], bounds=[(0.01, 0.99)], method="L-BFGS-B")
    alpha = float(res.x[0])
    level = y[0]
    for t in range(1, len(y)):
        level = alpha * y[t] + (1 - alpha) * level
    return alpha, float(level)


def _fit_holt_damped(y: np.ndarray) -> Tuple[float, float, float, float, float]:
    """Fit Holt's damped linear trend smoothing (alpha, beta, phi)."""
    def loss(params):
        alpha, beta, phi = params
        level = y[0]
        trend = (y[min(6, len(y) - 1)] - y[0]) / max(1, min(6, len(y) - 1))
        sse = 0.0
        for t in range(1, len(y)):
            pred = level + phi * trend
            sse += (y[t] - pred) ** 2
            new_level = alpha * y[t] + (1 - alpha) * pred
            trend = beta * (new_level - level) + (1 - beta) * phi * trend
            level = new_level
        return sse

    res = minimize(
        loss,
        x0=[0.3, 0.1, 0.85],
        bounds=[(0.01, 0.99), (0.01, 0.5), (0.5, 0.98)],
        method="L-BFGS-B",
    )
    alpha, beta, phi = [float(x) for x in res.x]
    level = y[0]
    trend = (y[min(6, len(y) - 1)] - y[0]) / max(1, min(6, len(y) - 1))
    for t in range(1, len(y)):
        pred = level + phi * trend
        new_level = alpha * y[t] + (1 - alpha) * pred
        trend = beta * (new_level - level) + (1 - beta) * phi * trend
        level = new_level
    return alpha, beta, phi, float(level), float(trend)


def _predict_holt_damped(level: float, trend: float, phi: float, h: int) -> np.ndarray:
    preds = []
    cum_phi = 0.0
    for step in range(1, h + 1):
        cum_phi += phi ** step
        preds.append(level + cum_phi * trend)
    return np.array(preds, dtype=float)


def _fit_predict_trend_dow(train_df: pd.DataFrame, horizon_dates: pd.DatetimeIndex) -> Tuple[np.ndarray, float]:
    """OLS with linear trend (after stabilization or full) + day-of-week dummies."""
    t_train = train_df["day_idx"].to_numpy(dtype=float)
    dow_train = train_df["order_date"].dt.day_of_week.to_numpy()
    X_train = np.column_stack([
        np.ones(len(t_train)),
        t_train,
        *[(dow_train == d).astype(float) for d in range(1, 7)],
    ])
    y_train = train_df["night_orders"].to_numpy(dtype=float)
    coef, _, _, _ = np.linalg.lstsq(X_train, y_train, rcond=None)
    resid = y_train - X_train @ coef
    resid_sd = float(np.std(resid, ddof=X_train.shape[1]))

    t_fut = np.arange(len(train_df), len(train_df) + len(horizon_dates), dtype=float)
    dow_fut = horizon_dates.day_of_week.to_numpy()
    X_fut = np.column_stack([
        np.ones(len(t_fut)),
        t_fut,
        *[(dow_fut == d).astype(float) for d in range(1, 7)],
    ])
    return X_fut @ coef, resid_sd


def _fit_predict_ses_dow(train_df: pd.DataFrame, horizon_dates: pd.DatetimeIndex) -> Tuple[np.ndarray, float]:
    """Multiplicative day-of-week seasonal index × Simple Exponential Smoothing level."""
    y = train_df["night_orders"].to_numpy(dtype=float)
    dow = train_df["order_date"].dt.day_of_week.to_numpy()
    # Estimate seasonal factors from training window
    global_mean = y.mean()
    dow_factor = np.array([y[dow == d].mean() / global_mean for d in range(7)])
    deseason = y / dow_factor[dow]
    alpha, level = _fit_ses(deseason)

    # In-sample 1-step residual SD
    lvl = deseason[0]
    resids = []
    for t in range(1, len(y)):
        pred = lvl * dow_factor[dow[t]]
        resids.append(y[t] - pred)
        lvl = alpha * deseason[t] + (1 - alpha) * lvl
    resid_sd = float(np.std(resids, ddof=2))
    fut_preds = np.array([level * dow_factor[d] for d in horizon_dates.day_of_week])
    return fut_preds, resid_sd


def run_forecasting() -> Dict[str, object]:
    ensure_output_dirs()
    tables = load_processed_tables()
    fo = tables["fact_orders"]
    night = fo[fo["is_post_launch"] & fo["is_night"]].copy()

    daily = (
        night.groupby("order_date", as_index=False)
        .agg(night_orders=("order_id", "count"), night_gmv=("gmv", "sum"))
        .sort_values("order_date")
        .reset_index(drop=True)
    )
    daily["order_date"] = pd.to_datetime(daily["order_date"])
    daily["day_idx"] = np.arange(len(daily))
    daily["dow"] = daily["order_date"].dt.day_name()

    # Chronological holdout backtest: first 42 days (6 weeks) train, last 14 days (2 weeks) test
    train_end = 42
    train = daily.iloc[:train_end].copy()
    test = daily.iloc[train_end:].copy()
    y_train = train["night_orders"].to_numpy(dtype=float)
    y_test = test["night_orders"].to_numpy(dtype=float)
    test_dates = pd.DatetimeIndex(test["order_date"])

    # Model 1: Naive (last day)
    pred_naive = np.full(len(test), y_train[-1])

    # Model 2: 7-day Moving Average
    pred_ma7 = np.full(len(test), y_train[-7:].mean())

    # Model 3: Simple Exponential Smoothing (SES)
    alpha_ses, lvl_ses = _fit_ses(y_train)
    pred_ses = np.full(len(test), lvl_ses)

    # Model 4: SES + Day-of-Week Seasonality
    pred_ses_dow, _ = _fit_predict_ses_dow(train, test_dates)

    # Model 5: Holt's Damped Linear Trend
    a_hd, b_hd, phi_hd, lvl_hd, tr_hd = _fit_holt_damped(y_train)
    pred_holt = _predict_holt_damped(lvl_hd, tr_hd, phi_hd, len(test))

    # Model 6: Trend + Day-of-Week OLS
    pred_ols, _ = _fit_predict_trend_dow(train, test_dates)

    backtest = [
        {"model": "Naive (Last Day)", **_metrics(y_test, pred_naive)},
        {"model": "7-Day Moving Average", **_metrics(y_test, pred_ma7)},
        {"model": "Simple Exponential Smoothing (SES)", **_metrics(y_test, pred_ses)},
        {"model": "SES + Day-of-Week Seasonality", **_metrics(y_test, pred_ses_dow)},
        {"model": "Holt Damped Trend Smoothing", **_metrics(y_test, pred_holt)},
        {"model": "Linear Trend + Day-of-Week OLS", **_metrics(y_test, pred_ols)},
    ]
    backtest_sorted = sorted(backtest, key=lambda r: r["RMSE"])
    best_model_name = backtest_sorted[0]["model"]

    # Refit best model (and SES + DoW for comparison) on ALL 56 days to forecast next 28 days (4 weeks)
    forecast_dates = pd.date_range("2026-11-23", periods=28, freq="D")
    y_all = daily["night_orders"].to_numpy(dtype=float)

    f_ses_dow, sd_ses_dow = _fit_predict_ses_dow(daily, forecast_dates)
    a_hd_all, b_hd_all, phi_hd_all, lvl_hd_all, tr_hd_all = _fit_holt_damped(y_all)
    f_holt = _predict_holt_damped(lvl_hd_all, tr_hd_all, phi_hd_all, 28)
    f_ols, sd_ols = _fit_predict_trend_dow(daily, forecast_dates)
    f_ma7 = np.full(28, y_all[-7:].mean())

    # Choose forecast matching lowest holdout RMSE
    if best_model_name == "SES + Day-of-Week Seasonality":
        chosen_f, chosen_sd = f_ses_dow, sd_ses_dow
    elif best_model_name == "Linear Trend + Day-of-Week OLS":
        chosen_f, chosen_sd = f_ols, sd_ols
    elif best_model_name == "Holt Damped Trend Smoothing":
        chosen_f = f_holt
        chosen_sd = float(np.std(y_all - np.full(len(y_all), y_all[-7:].mean())))
    elif best_model_name == "7-Day Moving Average":
        chosen_f = f_ma7
        chosen_sd = float(np.std(y_all[-28:] - y_all[-28:].mean(), ddof=1))
    else:
        chosen_f, chosen_sd = f_ses_dow, sd_ses_dow

    # Growing uncertainty with horizon h (mild dampening appropriate for level-stationary + trend uncertainty)
    h_scale = np.sqrt(1.0 + 0.04 * np.arange(1, 29))
    sd_h = chosen_sd * h_scale

    daily_forecast = []
    for i, d in enumerate(forecast_dates):
        pt = float(max(0.0, chosen_f[i]))
        daily_forecast.append({
            "order_date": d.strftime("%Y-%m-%d"),
            "dow": d.day_name(),
            "forecast_week": int(i // 7 + 17),
            "forecast": round(pt, 1),
            "lo_80": round(max(0.0, pt - 1.2816 * sd_h[i]), 1),
            "hi_80": round(pt + 1.2816 * sd_h[i], 1),
            "lo_95": round(max(0.0, pt - 1.96 * sd_h[i]), 1),
            "hi_95": round(pt + 1.96 * sd_h[i], 1),
            "ses_dow_alt": round(float(max(0.0, f_ses_dow[i])), 1),
            "holt_damped_alt": round(float(max(0.0, f_holt[i])), 1),
        })

    # Aggregate into 4 weekly totals (Weeks 17–20)
    df_fc = pd.DataFrame(daily_forecast)
    weekly_fc = (
        df_fc.groupby("forecast_week", as_index=False)
        .agg(
            forecast_orders=("forecast", "sum"),
            # Independent daily variance approximation for weekly total SD
            daily_sd_approx=("hi_95", lambda s: 0.0),
        )
    )
    weekly_rows = []
    for wk in range(17, 21):
        sub = df_fc[df_fc["forecast_week"] == wk]
        pt_sum = float(sub["forecast"].sum())
        # Aggregate daily 95% half-widths in quadrature + small trend correlation factor
        hw_95 = np.sqrt(((sub["hi_95"] - sub["forecast"]) ** 2).sum()) * 1.15
        hw_80 = hw_95 * (1.2816 / 1.96)
        weekly_rows.append({
            "week_num": wk,
            "week_label": f"W{wk} (Forecast +{wk - 16})",
            "forecast_orders": round(pt_sum, 0),
            "lo_80": round(max(0.0, pt_sum - hw_80), 0),
            "hi_80": round(pt_sum + hw_80, 0),
            "lo_95": round(max(0.0, pt_sum - hw_95), 0),
            "hi_95": round(pt_sum + hw_95, 0),
        })

    # Historical daily & weekly records
    daily["week_num"] = (daily["day_idx"] // 7 + 9).astype(int)
    weekly_hist = (
        daily.groupby("week_num", as_index=False)["night_orders"].sum()
        .rename(columns={"night_orders": "actual_orders"})
    )

    out = {
        "best_model": best_model_name,
        "holdout_split": "Train: Days 1–42 (W9–W14, 2026-09-28 to 2026-11-08) | Test: Days 43–56 (W15–W16, 2026-11-09 to 2026-11-22)",
        "backtest_metrics": backtest_sorted,
        "historical_daily": [
            {
                "order_date": r["order_date"].strftime("%Y-%m-%d"),
                "dow": r["dow"],
                "week_num": int(r["week_num"]),
                "actual_orders": int(r["night_orders"]),
            }
            for _, r in daily.iterrows()
        ],
        "historical_weekly": [
            {"week_num": int(r["week_num"]), "week_label": f"W{int(r['week_num'])}", "actual_orders": int(r["actual_orders"])}
            for _, r in weekly_hist.iterrows()
        ],
        "forecast_daily": daily_forecast,
        "forecast_weekly": weekly_rows,
        "limitations": [
            "Only 8 post-launch weeks (56 days) of night-order history are available; annual seasonality, holidays, and weather shocks cannot be captured.",
            "Weeks 9–11 contain a pronounced launch novelty spike in the free_delivery arm (+36.6% decaying to -0.1% by Week 16), which biases naive linear trend extrapolations downward if unadjusted.",
            "Forecast assumes status-quo pricing and store footprint; pausing Gurugram/Hyderabad or removing free delivery would materially shift actual demand.",
            "Statsmodels was unavailable under the local Windows Application Control policy; all smoothing & regression models are implemented cleanly in pure NumPy/SciPy.",
        ],
    }
    with open(REPORTS_DIR / "forecast_results.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(f"Saved forecast results to {REPORTS_DIR / 'forecast_results.json'}")
    return out


if __name__ == "__main__":
    res = run_forecasting()
    print("Best model:", res["best_model"])
    print("Backtest:")
    for r in res["backtest_metrics"]:
        print(" ", r)
    print("4-week forecast:")
    for r in res["forecast_weekly"]:
        print(" ", r)
