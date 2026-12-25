"""Package 3 — Predictive BI: 30-Day Revenue & Trip Forecasting + Daily Anomaly Detection.

Trains lightweight, transparent scikit-learn models on the 731-day NYC Yellow Taxi
time series (2024-01-01 -> 2025-12-31) for Citywide (ALL) and the 5 NYC Boroughs:
  1. Time-Series Backtest (Train: 2024-01-01..2025-09-30, Test: Q4/2025 2025-10-01..2025-12-31):
     Ridge regression over calendar seasonality (day-of-week, month harmonics, weekend, US holiday,
     linear trend) + autoregressive lags (lag 1, 7, 14, 28, rolling 7-day & 28-day mean).
     Reports exact holdout MAPE (%), RMSE, and MAE for both Net Revenue and Trip Count.
  2. 30-Day Recursive Forecast (2026-01-01 -> 2026-01-30) with an approximate 90% band of
     +/- 1.645 * RMSE of the 30-day recursive holdout (2025-12-02 -> 2025-12-31).
  3. Daily Anomaly Detection (2024-01-01 -> 2025-12-31):
     Combines IsolationForest + seasonal residual Z-score (|z| >= 2.2). Labels state only what the data
     supports (US holiday / year-end); other days are marked as having no identified cause.
  Revenue flagged by DQ rule F04_EXTREME_TOTAL is removed before training and detection; the exported
  actual_revenue_usd column stays Net revenue so it still reconciles with the warehouse.

Outputs:
  - ai/artifacts/ai_daily_forecast_anomaly.parquet (also copied to data/exports/parquet/ if present)
  - ai/artifacts/forecast_metrics.json

Usage:
    python ai/forecast_and_anomaly.py
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ai.data_bridge import (  # noqa: E402
    BOROUGH_EN_TO_VI,
    US_FEDERAL_HOLIDAYS,
    get_ai_artifacts_dir,
    get_daily_series_for_ml,
    get_export_dir,
)

FORECAST_HORIZON_DAYS = 30
BACKTEST_SPLIT_DATE = pd.Timestamp("2025-10-01")
SERIES_START_DATE = pd.Timestamp("2024-01-01")
SERIES_END_DATE = pd.Timestamp("2025-12-31")


def _calendar_features(dt: pd.Timestamp) -> dict[str, float]:
    doy = dt.dayofyear
    dow = dt.dayofweek
    day_idx = float((dt - SERIES_START_DATE).days)
    feats: dict[str, float] = {
        "trend_days": day_idx,
        "sin_y1": float(np.sin(2.0 * np.pi * doy / 365.25)),
        "cos_y1": float(np.cos(2.0 * np.pi * doy / 365.25)),
        "sin_y2": float(np.sin(4.0 * np.pi * doy / 365.25)),
        "cos_y2": float(np.cos(4.0 * np.pi * doy / 365.25)),
        "is_weekend": 1.0 if dow >= 5 else 0.0,
        "is_holiday": 1.0 if dt.date() in US_FEDERAL_HOLIDAYS else 0.0,
        "is_dec": 1.0 if dt.month == 12 else 0.0,
        "is_jan": 1.0 if dt.month == 1 else 0.0,
    }
    for d in range(7):
        feats[f"dow_{d}"] = 1.0 if dow == d else 0.0
    return feats


def _build_supervised_frame(dates: pd.DatetimeIndex, y: np.ndarray) -> tuple[pd.DataFrame, np.ndarray, pd.DatetimeIndex]:
    rows = []
    targets = []
    valid_dates = []
    for i in range(28, len(dates)):
        f = _calendar_features(dates[i])
        f["lag_1"] = float(y[i - 1])
        f["lag_7"] = float(y[i - 7])
        f["lag_14"] = float(y[i - 14])
        f["lag_28"] = float(y[i - 28])
        f["roll_7"] = float(np.mean(y[i - 7 : i]))
        f["roll_28"] = float(np.mean(y[i - 28 : i]))
        rows.append(f)
        targets.append(float(y[i]))
        valid_dates.append(dates[i])
    return pd.DataFrame(rows), np.array(targets, dtype=float), pd.DatetimeIndex(valid_dates)


def _fit_and_forecast_target(dates: pd.DatetimeIndex, y: np.ndarray) -> dict[str, Any]:
    X, target, vdates = _build_supervised_frame(dates, y)
    train_mask = vdates < BACKTEST_SPLIT_DATE
    test_mask = vdates >= BACKTEST_SPLIT_DATE

    # 1. Backtest on Q4/2025 holdout (1-step-ahead: reports both MAPE and wMAPE for low-volume robustness)
    bt_model = make_pipeline(StandardScaler(), Ridge(alpha=15.0))
    bt_model.fit(X.loc[train_mask], target[train_mask])
    bt_pred = np.clip(bt_model.predict(X.loc[test_mask]), a_min=0.0, a_max=None)
    y_test = target[test_mask]

    nonzero = y_test > 0
    mape = float(np.mean(np.abs((y_test[nonzero] - bt_pred[nonzero]) / y_test[nonzero])) * 100.0) if np.any(nonzero) else 0.0
    wmape = float(np.sum(np.abs(y_test - bt_pred)) / np.sum(y_test) * 100.0) if float(np.sum(y_test)) > 0 else 0.0
    rmse = float(root_mean_squared_error(y_test, bt_pred))
    mae = float(mean_absolute_error(y_test, bt_pred))

    # 1b. True 30-day recursive holdout check on the final 30 days of 2025 (2025-12-02 -> 2025-12-31)
    rec_split = pd.Timestamp("2025-12-02")
    rec_train_mask = vdates < rec_split
    rec_model = make_pipeline(StandardScaler(), Ridge(alpha=15.0))
    rec_model.fit(X.loc[rec_train_mask], target[rec_train_mask])
    rec_start_idx = int(np.searchsorted(dates, rec_split))
    rec_hist = list(y[:rec_start_idx].astype(float))
    rec_preds = []
    for rdt in dates[rec_start_idx:]:
        rf = _calendar_features(rdt)
        rf["lag_1"] = rec_hist[-1]
        rf["lag_7"] = rec_hist[-7]
        rf["lag_14"] = rec_hist[-14]
        rf["lag_28"] = rec_hist[-28]
        rf["roll_7"] = float(np.mean(rec_hist[-7:]))
        rf["roll_28"] = float(np.mean(rec_hist[-28:]))
        ryhat = float(max(0.0, rec_model.predict(pd.DataFrame([rf]))[0]))
        rec_preds.append(ryhat)
        rec_hist.append(ryhat)
    rec_actual = y[rec_start_idx:]
    rec_preds_arr = np.array(rec_preds, dtype=float)
    rec_rmse = float(root_mean_squared_error(rec_actual, rec_preds_arr))
    rec_wmape = (
        float(np.sum(np.abs(rec_actual - rec_preds_arr)) / np.sum(rec_actual) * 100.0)
        if float(np.sum(rec_actual)) > 0
        else 0.0
    )

    # 2. Refit on full 2024-2025 history for in-sample seasonal residuals + 30-day 2026 forecast
    full_model = make_pipeline(StandardScaler(), Ridge(alpha=15.0))
    full_model.fit(X, target)
    in_sample_pred = np.clip(full_model.predict(X), a_min=0.0, a_max=None)

    pred_full = np.full(len(dates), np.nan, dtype=float)
    pred_full[28:] = in_sample_pred
    pred_full[:28] = y[:28]

    # 3. Recursive 30-day forecast (2026-01-01 -> 2026-01-30)
    history = list(y.astype(float))
    future_dates = pd.date_range(SERIES_END_DATE + timedelta(days=1), periods=FORECAST_HORIZON_DAYS, freq="D")
    future_preds = []
    for fdt in future_dates:
        f = _calendar_features(fdt)
        f["lag_1"] = history[-1]
        f["lag_7"] = history[-7]
        f["lag_14"] = history[-14]
        f["lag_28"] = history[-28]
        f["roll_7"] = float(np.mean(history[-7:]))
        f["roll_28"] = float(np.mean(history[-28:]))
        yhat = float(max(0.0, full_model.predict(pd.DataFrame([f]))[0]))
        future_preds.append(yhat)
        history.append(yhat)

    return {
        "mape_pct": round(mape, 2),
        "wmape_pct": round(wmape, 2),
        "dec_30d_recursive_wmape_pct": round(rec_wmape, 2),
        "rmse": round(rmse, 2),
        "mae": round(mae, 2),
        "recursive_rmse": rec_rmse,
        "in_sample_pred": pred_full,
        "future_dates": future_dates,
        "future_preds": np.array(future_preds, dtype=float),
    }


def _detect_daily_anomalies(
    dates: pd.DatetimeIndex,
    rev_actual: np.ndarray,
    rev_expected: np.ndarray,
    trips_actual: np.ndarray,
    trips_expected: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    rev_resid = rev_actual - rev_expected
    trip_resid = trips_actual - trips_expected
    rev_z = (rev_resid - np.mean(rev_resid)) / (np.std(rev_resid) + 1e-9)
    trip_z = (trip_resid - np.mean(trip_resid)) / (np.std(trip_resid) + 1e-9)

    # Combine IsolationForest on standardized residuals with |Z| >= 2.2 guard
    feat_mat = np.column_stack([rev_z, trip_z, np.abs(rev_z)])
    iso = IsolationForest(n_estimators=200, contamination=0.03, random_state=42)
    iso_pred = iso.fit_predict(feat_mat)
    iso_score = -iso.decision_function(feat_mat)

    is_anom = (iso_pred == -1) & ((np.abs(rev_z) >= 2.2) | (np.abs(trip_z) >= 2.2))
    reasons: list[str] = []
    for idx, flag in enumerate(is_anom):
        if not flag:
            reasons.append("Bình thường")
            continue
        dt = dates[idx]
        direction = "Tăng đột biến" if rev_z[idx] > 0 else "Giảm đột biến"
        if dt.date() in US_FEDERAL_HOLIDAYS:
            reasons.append(f"{direction} (Ngày lễ Mỹ · Z={rev_z[idx]:+.2f})")
        elif dt.month == 12 and dt.day >= 24:
            reasons.append(f"{direction} (Mùa lễ Giáng sinh/Cuối năm · Z={rev_z[idx]:+.2f})")
        else:
            reasons.append(f"{direction} (Chưa xác định nguyên nhân từ dữ liệu · Z={rev_z[idx]:+.2f})")
    return is_anom, np.round(rev_z, 2), reasons


def run_forecast_and_anomaly(export_dir: Path | None = None, *, artifact_dir: Path | None = None) -> tuple[Path, Path]:
    t0 = time.perf_counter()
    daily_df = get_daily_series_for_ml(export_dir)

    all_rows: list[dict[str, Any]] = []
    metrics_summary: dict[str, Any] = {
        "model": "Ridge Regression (Seasonal Harmonics + AR Lags 1/7/14/28) + IsolationForest",
        "backtest_window": "2025-10-01 -> 2025-12-31 (Q4/2025 1-step-ahead holdout) + 2025-12-02 -> 2025-12-31 (30-day recursive holdout)",
        "forecast_window": "2026-01-01 -> 2026-01-30 (30 days recursive)",
        "borough_metrics": {},
    }

    full_calendar = pd.date_range(SERIES_START_DATE, SERIES_END_DATE, freq="D")

    for boro_en in ["ALL", "Manhattan", "Queens", "Brooklyn", "Bronx", "Staten Island"]:
        sub = daily_df[daily_df["borough"] == boro_en].set_index("full_date").reindex(full_calendar)
        sub["trip_count"] = sub["trip_count"].fillna(0.0).astype(float)
        sub["net_revenue_usd"] = sub["net_revenue_usd"].fillna(0.0).astype(float)

        rev_y = sub["net_revenue_usd"].to_numpy()
        extreme_y = sub["extreme_total_usd"].fillna(0.0).to_numpy(dtype=float)
        rev_clean = rev_y - extreme_y
        trip_y = sub["trip_count"].to_numpy()

        rev_res = _fit_and_forecast_target(full_calendar, rev_clean)
        trip_res = _fit_and_forecast_target(full_calendar, trip_y)
        is_anom, rev_z, reasons = _detect_daily_anomalies(
            full_calendar, rev_clean, rev_res["in_sample_pred"], trip_y, trip_res["in_sample_pred"]
        )

        reasons = [
            f"{r} · đã loại {x:,.0f} USD lỗi ghi nhận (F04)" if x > 0 else r for r, x in zip(reasons, extreme_y)
        ]

        boro_vi = "Toàn NYC" if boro_en == "ALL" else BOROUGH_EN_TO_VI.get(boro_en, boro_en)
        metrics_summary["borough_metrics"][boro_vi] = {
            "revenue_q4_wmape_pct": rev_res["wmape_pct"],
            "revenue_q4_mape_pct": rev_res["mape_pct"],
            "revenue_dec_30d_recursive_wmape_pct": rev_res["dec_30d_recursive_wmape_pct"],
            "revenue_q4_rmse_usd": rev_res["rmse"],
            "revenue_q4_mae_usd": rev_res["mae"],
            "trips_q4_wmape_pct": trip_res["wmape_pct"],
            "trips_q4_mape_pct": trip_res["mape_pct"],
            "trips_q4_rmse": trip_res["rmse"],
            "anomaly_days_detected": int(np.sum(is_anom)),
            "forecast_30d_revenue_usd": round(float(np.sum(rev_res["future_preds"])), 2),
            "forecast_30d_trips": int(round(float(np.sum(trip_res["future_preds"])))),
        }

        # Historical actuals + fitted baseline + anomaly flags (731 days)
        for idx, dt in enumerate(full_calendar):
            all_rows.append(
                {
                    "full_date": dt.date(),
                    "borough": boro_vi,
                    "record_type": "Thực tế (2024–2025)",
                    "actual_revenue_usd": round(float(rev_y[idx]), 2),
                    "forecast_revenue_usd": round(float(rev_res["in_sample_pred"][idx]), 2),
                    "forecast_rev_lower_usd": None,
                    "forecast_rev_upper_usd": None,
                    "actual_trips": int(round(trip_y[idx])),
                    "forecast_trips": int(round(trip_res["in_sample_pred"][idx])),
                    "is_anomaly": bool(is_anom[idx]),
                    "anomaly_z_score": float(rev_z[idx]),
                    "anomaly_reason": reasons[idx],
                    "q4_rev_mape_pct": rev_res["mape_pct"],
                    "q4_rev_wmape_pct": rev_res["wmape_pct"],
                    "q4_trips_mape_pct": trip_res["mape_pct"],
                }
            )

        # Future 30-day forecast (2026-01-01..2026-01-30)
        # Horizon-matched error: the 1-step residual would understate a 30-day recursive forecast.
        band = 1.645 * rev_res["recursive_rmse"]
        for idx, fdt in enumerate(rev_res["future_dates"]):
            yhat_r = float(rev_res["future_preds"][idx])
            yhat_t = float(trip_res["future_preds"][idx])
            all_rows.append(
                {
                    "full_date": fdt.date(),
                    "borough": boro_vi,
                    "record_type": "Dự báo AI (Tháng 01/2026)",
                    "actual_revenue_usd": None,
                    "forecast_revenue_usd": round(yhat_r, 2),
                    "forecast_rev_lower_usd": round(max(0.0, yhat_r - band), 2),
                    "forecast_rev_upper_usd": round(yhat_r + band, 2),
                    "actual_trips": None,
                    "forecast_trips": int(round(yhat_t)),
                    "is_anomaly": False,
                    "anomaly_z_score": 0.0,
                    "anomaly_reason": "Dự báo 30 ngày đầu 2026",
                    "q4_rev_mape_pct": rev_res["mape_pct"],
                    "q4_rev_wmape_pct": rev_res["wmape_pct"],
                    "q4_trips_mape_pct": trip_res["mape_pct"],
                }
            )

    out_df = pd.DataFrame(all_rows)
    out_df["full_date"] = pd.to_datetime(out_df["full_date"]).dt.date

    # Extract Top 10 Citywide anomalies for quick reporting
    city_anom = (
        out_df[(out_df["borough"] == "Toàn NYC") & (out_df["is_anomaly"])]
        .assign(abs_z=lambda d: d["anomaly_z_score"].abs())
        .sort_values("abs_z", ascending=False)
        .head(10)
    )
    metrics_summary["top_citywide_anomalies"] = [
        {
            "date": str(r["full_date"]),
            "actual_revenue_usd": float(r["actual_revenue_usd"]),
            "expected_revenue_usd": float(r["forecast_revenue_usd"]),
            "actual_trips": int(r["actual_trips"]),
            "z_score": float(r["anomaly_z_score"]),
            "reason": str(r["anomaly_reason"]),
        }
        for _, r in city_anom.iterrows()
    ]

    art_dir = (artifact_dir or get_ai_artifacts_dir())
    pq_path = art_dir / "ai_daily_forecast_anomaly.parquet"
    json_path = art_dir / "forecast_metrics.json"
    out_df.to_parquet(pq_path, index=False, compression="zstd")
    json_path.write_text(json.dumps(metrics_summary, indent=2, ensure_ascii=False), encoding="utf-8")

    edir = export_dir or get_export_dir()
    if edir.exists():
        out_df.to_parquet(edir / "ai_daily_forecast_anomaly.parquet", index=False, compression="zstd")

    elapsed = time.perf_counter() - t0
    nyc_m = metrics_summary["borough_metrics"]["Toàn NYC"]
    print(
        f"[PASS] Predictive BI Forecast & Anomaly Detection finished in {elapsed:.2f}s "
        f"({len(out_df):,} rows across 6 geographies)"
    )
    print(
        f"  - Toàn NYC Q4/2025 Holdout: Revenue MAPE={nyc_m['revenue_q4_mape_pct']}%, "
        f"Trips MAPE={nyc_m['trips_q4_mape_pct']}%, Anomalies={nyc_m['anomaly_days_detected']} days"
    )
    print(
        f"  - Jan 2026 30-Day Forecast (Toàn NYC): ${nyc_m['forecast_30d_revenue_usd']/1e6:,.2f}M, "
        f"{nyc_m['forecast_30d_trips']:,} trips"
    )
    return pq_path, json_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 30-day ML forecast & anomaly detection on NYC Taxi daily series.")
    parser.add_argument("--export-dir", default=None, help="Optional export Parquet directory override.")
    args = parser.parse_args()
    edir = Path(args.export_dir).resolve() if args.export_dir else None
    run_forecast_and_anomaly(export_dir=edir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
