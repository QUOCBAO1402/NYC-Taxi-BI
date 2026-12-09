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
import sys
from pathlib import Path

_MAGE_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _MAGE_ROOT.parents[1]
for _p in (str(_MAGE_ROOT), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import duckdb
from utils.etl_helpers import (
    build_topojson_from_fc,
    compute_geometric_centroids,
    get_db_path,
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
    out_dir.mkdir(parents=True, exist_ok=True)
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
                    total_amount_sum, started_at, completed_at, error_message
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

    # Export 2 Grounded AI & Predictive BI Parquet files (Packages 1 & 3 -> 22 total files)
    ai_art_dir = _REPO_ROOT / "ai" / "artifacts"
    ai_sum_dest = out_dir / "ai_executive_summary.parquet"
    ai_fc_dest = out_dir / "ai_daily_forecast_anomaly.parquet"
    try:
        # Check if full daily history (>=400 distinct days) exists; if sample run, reuse committed artifacts
        chk = duckdb.connect(":memory:")
        n_days = chk.execute(
            f"SELECT COUNT(DISTINCT full_date) FROM read_parquet({sql_quote_str((out_dir / 'agg_revenue_daily_borough_vendor.parquet').as_posix())})"
        ).fetchone()[0]
        chk.close()
        if n_days >= 400:
            from ai.forecast_and_anomaly import run_forecast_and_anomaly
            from ai.generate_executive_summaries import generate_summaries

            use_offline = not bool((os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip())
            generate_summaries(offline=use_offline, export_dir=out_dir)
            run_forecast_and_anomaly(export_dir=out_dir)
        else:
            for src_name, dst_p in [
                ("ai_executive_summary.parquet", ai_sum_dest),
                ("ai_daily_forecast_anomaly.parquet", ai_fc_dest),
            ]:
                src_p = ai_art_dir / src_name
                if src_p.exists():
                    shutil.copy2(src_p, dst_p)
    except Exception:
        # Fallback cleanly to pre-generated ai/artifacts Parquet if AI refresh fails
        for src_name, dst_p in [
            ("ai_executive_summary.parquet", ai_sum_dest),
            ("ai_daily_forecast_anomaly.parquet", ai_fc_dest),
        ]:
            src_p = ai_art_dir / src_name
            if src_p.exists() and not dst_p.exists():
                shutil.copy2(src_p, dst_p)

    for tbl_lbl, dest_p in [
        ("ai.executive_summary", ai_sum_dest),
        ("ai.daily_forecast_anomaly", ai_fc_dest),
    ]:
        if dest_p.exists():
            exported.append({"table": tbl_lbl, "file": dest_p.name, "size_bytes": dest_p.stat().st_size})

    return {"status": "OK", "export_dir": out_dir.as_posix(), "exported_files": exported}


@test
def test_output(output, *args) -> None:
    assert output is not None and output["status"] == "OK"
    assert len(output["exported_files"]) == 22, f"Expected 22 exported files, got {len(output['exported_files'])}"
