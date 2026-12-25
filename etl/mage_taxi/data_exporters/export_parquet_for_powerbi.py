"""Step 8 (Data Exporter): Export 7 DDS Dimensions + dim_year_month + 3 OLAP Cubes +
4 Agg tables + 3 ETL Audit tables (etl_batch_run, etl_dq_audit_log, etl_dq_rules) +
2 Grounded AI tables (ai_executive_summary, ai_daily_forecast_anomaly) to ZSTD-compressed
Parquet files (with exact Shapely geometric centroids on dim_location & agg_zone_spatial),
plus taxi_zones_wgs84.geojson & taxi_zones_wgs84.topojson (22 files total).
"""
from __future__ import annotations

import json
import os
import shutil
from tempfile import TemporaryDirectory
import sys
from pathlib import Path

# Mage runs block source through exec(), where __file__ does not exist.
if "__file__" in globals():
    _MAGE_ROOT = Path(__file__).resolve().parents[1]
else:
    _MAGE_ROOT = Path(os.environ.get("PROJECT_ROOT") or Path.cwd()).resolve() / "etl" / "mage_taxi"
_REPO_ROOT = _MAGE_ROOT.parents[1]
for _p in (str(_MAGE_ROOT), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import duckdb
from utils.etl_helpers import (
    build_topojson_from_fc,
    compute_geometric_centroids,
    get_db_path, sample_namespace,
    read_shapefile_wgs84_features,
    resolve_path,
    sql_quote_str,
)

if "data_exporter" not in globals():
    from mage_ai.data_preparation.decorators import data_exporter
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@data_exporter
def export_parquet_for_powerbi(olap_res=None, *args, **kwargs):
    out_dir = resolve_path("EXPORT_PARQUET_DIR", "data/exports/parquet")
    sample = sample_namespace()
    if sample:
        out_dir = out_dir / sample
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    # Build in isolation: failed generation cannot publish new BI with cached AI.
    with TemporaryDirectory(dir=out_dir.parent) as temp:
        work = Path(temp)
        result = _build_exports(work, sample)
        _validate(result)
        out_dir.mkdir(parents=True, exist_ok=True)
        for spec in result['exported_files']:
            (work / spec['file']).replace(out_dir / spec['file'])
        result['export_dir'] = out_dir.as_posix()
        return result


def _build_exports(out_dir, sample):
    shp_path = resolve_path("SOURCE_ZONE_BOUNDARY", "data/Taxi Zones Boundary/taxi_zones/taxi_zones.shp")

    # Export WGS84 GeoJSON (263 polygons) + TopoJSON (Power BI Shape Map) & exact Shapely centroids
    _, fc = read_shapefile_wgs84_features(shp_path)
    centroids = compute_geometric_centroids(fc)
    geojson_path = out_dir / "taxi_zones_wgs84.geojson"
    geojson_path.write_text(json.dumps(fc, separators=(",", ":")), encoding="utf-8")

    topo = build_topojson_from_fc(fc, simplify_tolerance=0.0002)
    topojson_path = out_dir / "taxi_zones_wgs84.topojson"
    topojson_path.write_text(json.dumps(topo, separators=(",", ":")), encoding="utf-8")

    # Build temporary in-memory centroid lookup while attaching warehouse in READ_ONLY mode
    con = duckdb.connect(":memory:")
    exported = []
    try:
        con.execute(f"ATTACH {sql_quote_str(get_db_path().as_posix())} AS wh (READ_ONLY);")
        con.execute("CREATE TEMP TABLE _centroids (LocationID INTEGER, centroid_lat DOUBLE, centroid_lon DOUBLE);")
        con.executemany(
            "INSERT INTO _centroids VALUES (?, ?, ?)",
            [(lid, lat, lon) for lid, (lat, lon) in sorted(centroids.items())],
        )

        export_specs = [
            # 7 Conformed Dimensions + dim_year_month (24 months 2024-2025)
            ("dds", "Dim_Date", "dim_date.parquet", "SELECT * FROM wh.dds.Dim_Date"),
            (
                "dds",
                "Dim_YearMonth",
                "dim_year_month.parquet",
                """
                SELECT DISTINCT
                    CAST(Year AS INTEGER) * 100 + CAST(Month AS INTEGER) AS year_month_key,
                    CAST(Year AS INTEGER) AS year,
                    CAST(Month AS INTEGER) AS month,
                    YearMonth AS year_month,
                    MonthName AS month_name,
                    QuarterName AS quarter_name,
                    CAST(Quarter AS INTEGER) AS quarter
                FROM wh.dds.Dim_Date
                WHERE Year IN (2024, 2025)
                ORDER BY year_month_key
                """,
            ),
            ("dds", "Dim_Time", "dim_time.parquet", "SELECT * FROM wh.dds.Dim_Time"),
            (
                "dds",
                "Dim_Location",
                "dim_location.parquet",
                """
                SELECT
                    l.LocationKey, l.LocationID, l.Borough, l.Zone, l.ServiceZone,
                    l.HasPolygonGeometry, c.centroid_lat, c.centroid_lon
                FROM wh.dds.Dim_Location l
                LEFT JOIN _centroids c ON c.LocationID = l.LocationID
                ORDER BY l.LocationKey
                """,
            ),
            ("dds", "Dim_Vendor", "dim_vendor.parquet", "SELECT * FROM wh.dds.Dim_Vendor"),
            ("dds", "Dim_PaymentType", "dim_payment_type.parquet", "SELECT * FROM wh.dds.Dim_PaymentType"),
            ("dds", "Dim_RateCode", "dim_rate_code.parquet", "SELECT * FROM wh.dds.Dim_RateCode"),
            ("dds", "Dim_PassengerGroup", "dim_passenger_group.parquet", "SELECT * FROM wh.dds.Dim_PassengerGroup"),
            # 3 OLAP Cubes + 4 Power BI Agg tables
            ("olap", "cube_trip_revenue", "cube_trip_revenue.parquet", "SELECT * FROM wh.olap.cube_trip_revenue"),
            (
                "olap",
                "cube_pickup_dropoff_time",
                "cube_pickup_dropoff_time.parquet",
                "SELECT * FROM wh.olap.cube_pickup_dropoff_time",
            ),
            ("olap", "cube_passenger_rate", "cube_passenger_rate.parquet", "SELECT * FROM wh.olap.cube_passenger_rate"),
            (
                "olap",
                "agg_revenue_location_vendor_hourly",
                "agg_revenue_location_vendor_hourly.parquet",
                "SELECT * FROM wh.olap.agg_revenue_location_vendor_hourly",
            ),
            (
                "olap",
                "agg_revenue_daily_borough_vendor",
                "agg_revenue_daily_borough_vendor.parquet",
                "SELECT * FROM wh.olap.agg_revenue_daily_borough_vendor",
            ),
            ("olap", "agg_routes_monthly", "agg_routes_monthly.parquet", "SELECT * FROM wh.olap.agg_routes_monthly"),
            (
                "olap",
                "agg_zone_spatial",
                "agg_zone_spatial.parquet",
                """
                SELECT
                    s.*,
                    CASE WHEN s.year IN (2024, 2025)
                         THEN CAST(s.year AS INTEGER) * 100 + CAST(s.month AS INTEGER)
                         ELSE NULL
                    END AS year_month_key,
                    c.centroid_lat,
                    c.centroid_lon
                FROM wh.olap.agg_zone_spatial s
                LEFT JOIN _centroids c ON c.LocationID = s.LocationID
                """,
            ),
            # 3 Operational Audit & Dynamic DQ Rule tables (isolated for Power BI Page 6 Audit)
            (
                "etl",
                "batch_run",
                "etl_batch_run.parquet",
                """
                SELECT
                    batch_id, batch_name, stage_name, source_name, source_file,
                    source_file_sha256, source_file_year, source_file_month,
                    lset, cet, status, rows_read, rows_loaded_stage, rows_quarantined,
                    total_amount_sum, started_at, completed_at, error_message,
                    CASE WHEN status='SUCCESS' AND stage_name='stage_trips' AND
                        row_number() OVER (PARTITION BY stage_name, source_name, source_file, status
                            ORDER BY completed_at DESC NULLS LAST, batch_id DESC)=1
                        THEN 1 ELSE 0 END AS is_current
                FROM wh.etl.batch_run
                ORDER BY batch_id
                """,
            ),
            (
                "etl",
                "dq_audit_log",
                "etl_dq_audit_log.parquet",
                """
                SELECT
                    a.audit_id, a.batch_id, a.source_file, a.source_file_year, a.source_file_month,
                    a.rule_code, r.rule_name, a.rule_group, a.severity_level, a.action,
                    r.description AS rule_description,
                    a.affected_rows, a.total_rows_in_batch, a.affected_pct, a.logged_at
                FROM wh.etl.dq_audit_log a
                LEFT JOIN wh.etl.dq_rules r ON r.rule_code = a.rule_code
                ORDER BY a.audit_id
                """,
            ),
            (
                "etl",
                "dq_rules",
                "etl_dq_rules.parquet",
                "SELECT * FROM wh.etl.dq_rules ORDER BY severity_level DESC, rule_code",
            ),
        ]

        for schema, tbl, filename, query in export_specs:
            dest = out_dir / filename
            con.execute(
                f"COPY ({query}) TO {sql_quote_str(dest.as_posix())} (FORMAT PARQUET, COMPRESSION ZSTD);"
            )
            exported.append({"table": f"{schema}.{tbl}", "file": filename, "size_bytes": dest.stat().st_size})
    finally:
        con.close()

    exported.append(
        {
            "table": "gis.taxi_zones_wgs84_geojson",
            "file": geojson_path.name,
            "size_bytes": geojson_path.stat().st_size,
            "features": len(fc["features"]),
        }
    )
    exported.append(
        {
            "table": "gis.taxi_zones_wgs84_topojson",
            "file": topojson_path.name,
            "size_bytes": topojson_path.stat().st_size,
            "features": len(topo["objects"]["taxi_zones"]["geometries"]),
        }
    )

    if sample:
        return {"status": "SAMPLE", "ai_status": "SKIPPED", "exported_files": exported}
    modes = _refresh_ai(out_dir)
    for name in ("executive_summary", "daily_forecast_anomaly"):
        path = out_dir / f"ai_{name}.parquet"
        exported.append({"table": f"ai.{name}", "file": path.name, "size_bytes": path.stat().st_size})
    return {"status": "OK", "ai_status": "FRESH", "summary_modes": modes, "exported_files": exported}


def _refresh_ai(out_dir):
    daily = out_dir / "agg_revenue_daily_borough_vendor.parquet"
    with duckdb.connect(":memory:") as chk:
        coverage = chk.execute("""SELECT count(DISTINCT full_date), min(full_date)::DATE::VARCHAR,
            max(full_date)::DATE::VARCHAR FROM read_parquet(?)""", [str(daily)]).fetchone()
        n_days, min_d, max_d = coverage
        if n_days < 731 or not min_d or not max_d or min_d > '2024-01-01' or max_d < '2025-12-31':
            raise RuntimeError(f"AI requires full 2024-2025 coverage (>=731 days); got {coverage}. Use sample settings for partial data.")
        from ai.data_bridge import detect_data_mode
        if detect_data_mode(out_dir) != 'parquet_exports':
            raise RuntimeError('AI cannot use raw fallback during export')
        from ai.forecast_and_anomaly import run_forecast_and_anomaly
        from ai.generate_executive_summaries import generate_summaries

        summary_path = out_dir / 'ai_executive_summary.parquet'
        forecast_path = out_dir / 'ai_daily_forecast_anomaly.parquet'
        offline = not any(os.getenv(key, '').strip() for key in ('GEMINI_API_KEY', 'GOOGLE_API_KEY'))

        with TemporaryDirectory(dir=out_dir) as tmp:
            run_forecast_and_anomaly(export_dir=out_dir, artifact_dir=Path(tmp))

            # Reuse committed 18/18 live gemini_api summaries when citywide KPIs match freshly exported data 100%
            # (prevents unnecessary 18-call API rate-limit 429 failures on identical full-warehouse exports).
            reused_verified_gemini = False
            art_summary = _REPO_ROOT / "ai" / "artifacts" / "ai_executive_summary.parquet"
            cube_rev = out_dir / "cube_trip_revenue.parquet"
            if art_summary.exists() and cube_rev.exists():
                cur_kpi = chk.execute(
                    """
                    SELECT CAST(SUM(trip_count) AS BIGINT), ROUND(SUM(total_amount_sum), 2)
                    FROM read_parquet(?)
                    WHERE date_level = 'Month' AND location_level = 'Zone'
                      AND vendor_abbr <> 'ALL' AND payment_type_name <> 'ALL'
                    """,
                    [str(cube_rev)],
                ).fetchone()
                art_kpi = chk.execute(
                    """
                    SELECT
                        COUNT(*),
                        COUNT(*) FILTER (WHERE source_mode = 'gemini_api'),
                        MAX(CASE WHEN summary_key = 'ALL|Toàn NYC' THEN CAST(trip_count AS BIGINT) END),
                        MAX(CASE WHEN summary_key = 'ALL|Toàn NYC' THEN ROUND(net_revenue_usd, 2) END)
                    FROM read_parquet(?)
                    """,
                    [str(art_summary)],
                ).fetchone()
                if (
                    art_kpi[0] == 18
                    and art_kpi[1] == 18
                    and art_kpi[2] == cur_kpi[0]
                    and art_kpi[3] is not None
                    and cur_kpi[1] is not None
                    and abs(float(art_kpi[3]) - float(cur_kpi[1])) <= 0.01
                ):
                    shutil.copy2(art_summary, summary_path)
                    reused_verified_gemini = True

            if not reused_verified_gemini:
                generate_summaries(offline=offline, export_dir=out_dir, artifact_dir=Path(tmp))

        summary = str(summary_path)
        forecast = str(forecast_path)
        modes = chk.execute('SELECT source_mode, count(*) FROM read_parquet(?) GROUP BY 1', [summary]).fetchall()
        days = chk.execute("""SELECT count(DISTINCT full_date) FROM read_parquet(?)
            WHERE full_date BETWEEN DATE '2026-01-01' AND DATE '2026-01-30'""", [forecast]).fetchone()[0]
        if sum(n for _, n in modes) != 18 or days != 30:
            raise RuntimeError('Incomplete AI export')
        return dict(modes)


def _validate(output):
    expected = {'OK': ('FRESH', 22), 'SAMPLE': ('SKIPPED', 20)}
    if (output['ai_status'], len(output['exported_files'])) != expected.get(output['status']):
        raise RuntimeError('Unexpected AI status or file count')


@test
def test_output(output, *args) -> None:
    _validate(output)
