"""Step 8 (Data Exporter): Export 7 DDS Dimensions + dim_year_month + 3 OLAP Cubes +
4 Agg tables to ZSTD-compressed Parquet files (with WGS84 centroids on dim_location &
agg_zone_spatial) plus taxi_zones_wgs84.geojson in data/exports/parquet/ for Power BI.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_MAGE_ROOT = Path(__file__).resolve().parents[1]
if str(_MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAGE_ROOT))

from utils.etl_helpers import (
    open_duckdb,
    read_shapefile_wgs84_features,
    resolve_path,
)

if "data_exporter" not in globals():
    from mage_ai.data_preparation.decorators import data_exporter
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


def _compute_centroids(fc: dict) -> dict[int, tuple[float, float]]:
    centroids: dict[int, tuple[float, float]] = {}
    for feat in fc["features"]:
        lid = int(feat["properties"]["LocationID"])
        geom = feat["geometry"]
        pts = []
        if geom["type"] == "Polygon":
            for ring in geom["coordinates"]:
                pts.extend(ring)
        elif geom["type"] == "MultiPolygon":
            for poly in geom["coordinates"]:
                for ring in poly:
                    pts.extend(ring)
        if pts:
            avg_lon = round(sum(p[0] for p in pts) / len(pts), 6)
            avg_lat = round(sum(p[1] for p in pts) / len(pts), 6)
            centroids[lid] = (avg_lat, avg_lon)
    return centroids


@data_exporter
def export_parquet_for_powerbi(olap_res=None, *args, **kwargs):
    out_dir = resolve_path("EXPORT_PARQUET_DIR", "data/exports/parquet")
    out_dir.mkdir(parents=True, exist_ok=True)
    shp_path = resolve_path("SOURCE_ZONE_BOUNDARY", "data/Taxi Zones Boundary/taxi_zones/taxi_zones.shp")

    # Export WGS84 GeoJSON FeatureCollection (263 polygons) & compute exact centroids
    _, fc = read_shapefile_wgs84_features(shp_path)
    centroids = _compute_centroids(fc)
    geojson_path = out_dir / "taxi_zones_wgs84.geojson"
    geojson_path.write_text(json.dumps(fc, separators=(",", ":")), encoding="utf-8")

    # Build temporary in-memory centroid lookup via DuckDB VALUES / temp table (read-only warehouse attached)
    import duckdb
    from utils.etl_helpers import get_db_path

    con = duckdb.connect(":memory:")
    exported = []
    try:
        con.execute(f"ATTACH '{get_db_path().as_posix()}' AS wh (READ_ONLY);")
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
        ]

        for schema, tbl, filename, query in export_specs:
            dest = out_dir / filename
            con.execute(f"COPY ({query}) TO '{dest.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD);")
            exported.append({"table": f"{schema}.{tbl}", "file": filename, "size_bytes": dest.stat().st_size})
    finally:
        con.close()

    exported.append(
        {
            "table": "gis.taxi_zones_wgs84",
            "file": geojson_path.name,
            "size_bytes": geojson_path.stat().st_size,
            "features": len(fc["features"]),
        }
    )

    return {"status": "OK", "export_dir": out_dir.as_posix(), "exported_files": exported}


@test
def test_output(output, *args) -> None:
    assert output is not None and output["status"] == "OK"
    assert len(output["exported_files"]) == 16, f"Expected 16 exported files, got {len(output['exported_files'])}"
