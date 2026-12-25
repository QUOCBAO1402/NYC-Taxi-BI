"""Package 1 — Grounded In-Dashboard AI Executive Summary Generator for NYC-Taxi-BI.

Queries 18 fixed (Year x Borough) slices in a SINGLE DuckDB pass:
  Year    in {ALL, 2024, 2025}
  Borough in {ALL, Manhattan, Queens, Brooklyn, Bronx, Staten Island}

Calls Google Gemini (`GEMINI_MODEL`, default `gemini-3.5-flash-lite`) strictly grounded in the computed KPI JSON
(or deterministic offline template when `--offline` or `GEMINI_API_KEY` is unset),
and writes ZSTD Parquet to BOTH:
  - ai/artifacts/ai_executive_summary.parquet (lightweight committed fallback)
  - data/exports/parquet/ai_executive_summary.parquet (when EXPORT_PARQUET_DIR exists)

Power BI reads this table isolated (0 relationships) via DAX LOOKUPVALUE on Page 1 & Page 7
with automatic live DAX fallback whenever additional slicers are selected.

Usage:
    python ai/generate_executive_summaries.py             # Gemini API (if key set)
    python ai/generate_executive_summaries.py --offline   # Deterministic offline mode
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ai.data_bridge import (  # noqa: E402
    BOROUGH_EN_TO_VI,
    _open_mem_duckdb,
    _raw_trips_cte,
    call_gemini_grounded,
    detect_data_mode,
    get_ai_artifacts_dir,
    get_export_dir,
)

TARGET_YEARS = [None, 2024, 2025]
TARGET_BOROUGHS = [None, "Manhattan", "Queens", "Brooklyn", "Bronx", "Staten Island"]


def _fetch_all_18_slices(export_dir: Path | None = None) -> list[dict[str, Any]]:
    """Compute all 18 (Year x Borough) KPI contexts in ONE DuckDB pass (0 lock, < 4s on 89.89M rows)."""
    mode = detect_data_mode(export_dir)
    edir = export_dir or get_export_dir()
    con = _open_mem_duckdb()
    try:
        if mode == "parquet_exports":
            rev_pq = (edir / "cube_trip_revenue.parquet").as_posix()
            rate_pq = (edir / "cube_passenger_rate.parquet").as_posix()
            rev_rows = con.execute(
                f"""
                WITH base AS (
                    SELECT year, month, pickup_borough, trip_count, total_amount_sum,
                           gross_total_amount_sum, cbd_congestion_fee_sum, recorded_passengers,
                           missing_passenger_trips, clean_distance_sum, clean_distance_trips,
                           clean_duration_minutes_sum
                    FROM read_parquet('{rev_pq}')
                    WHERE date_level = 'Month' AND location_level = 'Zone'
                      AND vendor_abbr <> 'ALL' AND payment_type_name <> 'ALL'
                )
                SELECT
                    COALESCE(CAST(year AS VARCHAR), 'ALL') AS yr_lbl,
                    COALESCE(pickup_borough, 'ALL') AS boro_lbl,
                    SUM(trip_count) AS trips,
                    SUM(total_amount_sum) AS net_rev,
                    SUM(gross_total_amount_sum) AS gross_rev,
                    SUM(cbd_congestion_fee_sum) AS cbd_sum,
                    SUM(recorded_passengers) AS pax_sum,
                    SUM(missing_passenger_trips) AS missing_pax,
                    SUM(clean_distance_sum) AS clean_dist_sum,
                    SUM(clean_distance_trips) AS clean_dist_n,
                    SUM(clean_duration_minutes_sum) AS clean_dur_min
                FROM base
                GROUP BY GROUPING SETS (
                    (), (year), (pickup_borough), (year, pickup_borough)
                )
                """
            ).fetchall()

            tip_rows = con.execute(
                f"""
                WITH base AS (
                    SELECT year, pickup_borough, tip_eligible_tip_sum, tip_eligible_fare_sum,
                           speed_eligible_distance_sum, speed_eligible_duration_sec_sum
                    FROM read_parquet('{rate_pq}')
                    WHERE date_level = 'Month'
                      AND pickup_borough <> 'ALL' AND passenger_group_name <> 'ALL'
                      AND rate_code_name <> 'ALL' AND trip_distance_bucket <> 'ALL'
                )
                SELECT
                    COALESCE(CAST(year AS VARCHAR), 'ALL') AS yr_lbl,
                    COALESCE(pickup_borough, 'ALL') AS boro_lbl,
                    SUM(tip_eligible_tip_sum) AS tip_s,
                    SUM(tip_eligible_fare_sum) AS fare_s,
                    SUM(speed_eligible_distance_sum) AS dist_s,
                    SUM(speed_eligible_duration_sec_sum) AS dur_s
                FROM base
                GROUP BY GROUPING SETS (
                    (), (year), (pickup_borough), (year, pickup_borough)
                )
                """
            ).fetchall()

            peak_rows = con.execute(
                f"""
                WITH m_agg AS (
                    SELECT
                        COALESCE(CAST(year AS VARCHAR), 'ALL') AS yr_lbl,
                        COALESCE(pickup_borough, 'ALL') AS boro_lbl,
                        year AS ym_y, month AS ym_m,
                        SUM(trip_count) AS trips,
                        SUM(total_amount_sum) AS net_rev
                    FROM read_parquet('{rev_pq}')
                    WHERE date_level = 'Month' AND location_level = 'Zone'
                      AND vendor_abbr <> 'ALL' AND payment_type_name <> 'ALL'
                    GROUP BY GROUPING SETS (
                        (year, month),
                        (year, month, pickup_borough)
                    )
                ),
                expanded AS (
                    SELECT yr_lbl, boro_lbl, ym_y, ym_m, trips, net_rev FROM m_agg
                    UNION ALL
                    SELECT 'ALL' AS yr_lbl, boro_lbl, ym_y, ym_m, trips, net_rev FROM m_agg
                ),
                ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY yr_lbl, boro_lbl ORDER BY net_rev DESC) AS rn
                    FROM expanded
                )
                SELECT yr_lbl, boro_lbl, ym_y, ym_m, trips, ROUND(net_rev, 2)
                FROM ranked WHERE rn = 1
                """
            ).fetchall()
        else:
            cte = _raw_trips_cte(con)
            agg_rows = con.execute(
                f"""
                WITH {cte},
                flags AS (
                    SELECT
                        year, month, pickup_borough, total_amt, cbd_fee, passenger_count,
                        dist, fare, tip, dur_sec,
                        (payment_type = 1 AND fare > 0 AND tip >= 0) AS is_tip_ok,
                        (dist > 0 AND dur_sec > 0 AND (dist / (dur_sec / 3600.0)) <= 80.0) AS is_spd_ok
                    FROM _trips
                )
                SELECT
                    COALESCE(CAST(year AS VARCHAR), 'ALL') AS yr_lbl,
                    COALESCE(pickup_borough, 'ALL') AS boro_lbl,
                    COUNT(*) AS trips,
                    COALESCE(SUM(total_amt), 0.0) AS net_rev,
                    COALESCE(SUM(total_amt) FILTER (WHERE total_amt > 0), 0.0) AS gross_rev,
                    COALESCE(SUM(cbd_fee), 0.0) AS cbd_sum,
                    COALESCE(SUM(passenger_count) FILTER (WHERE passenger_count >= 0), 0.0) AS pax_sum,
                    COUNT(*) FILTER (WHERE passenger_count IS NULL) AS missing_pax,
                    COALESCE(SUM(dist) FILTER (WHERE is_spd_ok), 0.0) AS clean_dist_sum,
                    COUNT(*) FILTER (WHERE is_spd_ok) AS clean_dist_n,
                    COALESCE(SUM(dur_sec / 60.0) FILTER (WHERE is_spd_ok), 0.0) AS clean_dur_min,
                    COALESCE(SUM(tip) FILTER (WHERE is_tip_ok), 0.0) AS tip_s,
                    COALESCE(SUM(fare) FILTER (WHERE is_tip_ok), 0.0) AS fare_s,
                    COALESCE(SUM(dur_sec) FILTER (WHERE is_spd_ok), 0.0) AS spd_dur_s
                FROM flags
                GROUP BY GROUPING SETS (
                    (), (year), (pickup_borough), (year, pickup_borough)
                )
                """
            ).fetchall()
            rev_rows = [r[:11] for r in agg_rows]
            tip_rows = [(r[0], r[1], r[11], r[12], r[8], r[13]) for r in agg_rows]
            peak_rows = con.execute(
                f"""
                WITH {cte},
                m_agg AS (
                    SELECT year, month, COALESCE(pickup_borough, 'ALL') AS boro_lbl,
                           COUNT(*) AS trips, SUM(total_amt) AS net_rev
                    FROM _trips
                    GROUP BY GROUPING SETS ((year, month), (year, month, pickup_borough))
                ),
                expanded AS (
                    SELECT CAST(year AS VARCHAR) AS yr_lbl, boro_lbl, year AS ym_y, month AS ym_m, trips, net_rev FROM m_agg
                    UNION ALL
                    SELECT 'ALL' AS yr_lbl, boro_lbl, year AS ym_y, month AS ym_m, trips, net_rev FROM m_agg
                ),
                ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY yr_lbl, boro_lbl ORDER BY net_rev DESC) AS rn
                    FROM expanded
                )
                SELECT yr_lbl, boro_lbl, ym_y, ym_m, trips, ROUND(net_rev, 2)
                FROM ranked WHERE rn = 1
                """
            ).fetchall()
    finally:
        con.close()

    rev_map = {(r[0], r[1]): r for r in rev_rows}
    tip_map = {(r[0], r[1]): r for r in tip_rows}
    peak_map = {(r[0], r[1]): r for r in peak_rows}

    slices: list[dict[str, Any]] = []
    for yr in TARGET_YEARS:
        yr_key = "ALL" if yr is None else str(yr)
        for bo in TARGET_BOROUGHS:
            bo_key = "ALL" if bo is None else bo
            r = rev_map.get((yr_key, bo_key))
            if not r:
                continue
            t = tip_map.get((yr_key, bo_key))
            p = peak_map.get((yr_key, bo_key))
            trips = int(r[2] or 0)
            net_rev = float(r[3] or 0.0)
            cbd_sum = float(r[5] or 0.0)
            missing_pax = int(r[7] or 0)
            clean_dist_sum = float(r[8] or 0.0)
            clean_dist_n = int(r[9] or 0)
            clean_dur_min = float(r[10] or 0.0)
            wt_tip = round(100.0 * float(t[2]) / float(t[3]), 2) if t and t[3] else None
            wt_spd = round(float(t[4]) / (float(t[5]) / 3600.0), 2) if t and t[5] else None
            bo_vi = "Toàn NYC" if bo is None else BOROUGH_EN_TO_VI.get(bo, bo)

            slices.append(
                {
                    "summary_key": f"{yr_key}|{bo_vi}",
                    "year_filter": yr_key,
                    "borough_filter": bo_vi,
                    "data_mode": mode,
                    "filters": {"year": "2024–2025" if yr is None else str(yr), "borough": bo_vi},
                    "trip_count": trips,
                    "net_revenue_usd": round(net_rev, 2),
                    "rpt_usd": round(net_rev / trips, 2) if trips else 0.0,
                    "cbd_congestion_fee_usd": round(cbd_sum, 2),
                    "missing_passenger_pct": round(100.0 * missing_pax / trips, 2) if trips else 0.0,
                    "weighted_tip_pct_card": wt_tip,
                    "weighted_speed_mph": wt_spd,
                    "clean_avg_distance_miles": round(clean_dist_sum / clean_dist_n, 2) if clean_dist_n else 0.0,
                    "clean_avg_duration_minutes": round(clean_dur_min / clean_dist_n, 2) if clean_dist_n else 0.0,
                    "peak_month": (
                        {"year_month": f"{int(p[2])}-{int(p[3]):02d}", "trips": int(p[4]), "net_revenue_usd": float(p[5])}
                        if p
                        else None
                    ),
                }
            )
    return slices


def generate_summaries(offline: bool = False, export_dir: Path | None = None, *, artifact_dir: Path | None = None) -> Path:
    t0 = time.perf_counter()
    slices = _fetch_all_18_slices(export_dir)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    records: list[dict[str, Any]] = []

    question = (
        "Hãy viết đúng 1 đoạn tóm tắt điều hành ngắn gọn (tối đa 55 từ) bằng tiếng Việt trang trọng cho thẻ "
        "Executive Summary trên Power BI, nêu bật sản lượng chuyến, doanh thu thực, RPT, tỷ lệ tip/tốc độ gia quyền, "
        "tác động phí CBD (nếu > 0) và tỷ lệ khuyết hành khách."
    )

    for ctx in slices:
        summary_txt, src_mode, model_name = call_gemini_grounded(
            question,
            ctx,
            system_role="executive",
            offline=offline,
            max_output_tokens=220,
        )
        records.append(
            {
                "summary_key": ctx["summary_key"],
                "year_filter": ctx["year_filter"],
                "borough_filter": ctx["borough_filter"],
                "trip_count": ctx["trip_count"],
                "net_revenue_usd": ctx["net_revenue_usd"],
                "rpt_usd": ctx["rpt_usd"],
                "cbd_fee_usd": ctx["cbd_congestion_fee_usd"],
                "missing_pax_pct": ctx["missing_passenger_pct"],
                "weighted_tip_pct": ctx["weighted_tip_pct_card"],
                "weighted_speed_mph": ctx["weighted_speed_mph"],
                "ai_summary": summary_txt,
                "source_mode": src_mode,
                "model_name": model_name,
                "generated_at": now_iso,
            }
        )

    df = pd.DataFrame(records)
    art_path = (artifact_dir or get_ai_artifacts_dir()) / "ai_executive_summary.parquet"
    df.to_parquet(art_path, index=False, compression="zstd")

    edir = export_dir or get_export_dir()
    if edir.exists():
        exp_path = edir / "ai_executive_summary.parquet"
        df.to_parquet(exp_path, index=False, compression="zstd")

    elapsed = time.perf_counter() - t0
    print(
        f"[PASS] Generated {len(df)} grounded AI executive summaries in {elapsed:.2f}s "
        f"(mode={records[0]['source_mode'] if records else 'none'}, file={art_path.as_posix()})"
    )
    return art_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 18 grounded AI executive summaries for Power BI.")
    parser.add_argument("--offline", action="store_true", help="Use deterministic offline summaries without calling Gemini API.")
    parser.add_argument("--export-dir", default=None, help="Optional export Parquet directory override.")
    args = parser.parse_args()
    edir = Path(args.export_dir).resolve() if args.export_dir else None
    generate_summaries(offline=args.offline, export_dir=edir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
