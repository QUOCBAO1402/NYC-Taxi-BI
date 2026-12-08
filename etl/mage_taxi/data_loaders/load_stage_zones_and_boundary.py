"""Step 3b & 3c (Data Loader): Load Taxi Zones Lookup CSV (265 rows) and
Taxi Zones Boundary Shapefile (263 polygons, reprojected EPSG:2263 -> EPSG:4326 GeoJSON)
into stage.taxi_zone_lookup and stage.taxi_zone_boundary, updating etl.metadata.
"""
from __future__ import annotations

import sys
from pathlib import Path

_MAGE_ROOT = Path(__file__).resolve().parents[1]
if str(_MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAGE_ROOT))

from utils.etl_helpers import (
    compute_sha256,
    open_duckdb,
    read_shapefile_wgs84_features,
    resolve_path,
)

if "data_loader" not in globals():
    from mage_ai.data_preparation.decorators import data_loader
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@data_loader
def load_stage_zones_and_boundary(manifest_payload=None, *args, **kwargs):
    force_reload = bool(kwargs.get("force_reload", False))
    lookup_csv = resolve_path("SOURCE_ZONE_LOOKUP", "data/Taxi Zones Lookup/taxi+_zone_lookup.csv")
    shp_path = resolve_path("SOURCE_ZONE_BOUNDARY", "data/Taxi Zones Boundary/taxi_zones/taxi_zones.shp")

    lookup_sha = compute_sha256(lookup_csv)
    shp_sha = compute_sha256(shp_path)

    con = open_duckdb(read_only=False)
    try:
        # Incremental idempotency check via etl.batch_run SHA-256
        loaded_ok = {
            (r[0], r[1])
            for r in con.execute(
                "SELECT source_name, source_file_sha256 FROM etl.batch_run WHERE status = 'SUCCESS'"
            ).fetchall()
        }
        cur_lookup = con.execute("SELECT COUNT(*) FROM stage.taxi_zone_lookup").fetchone()[0]
        cur_boundary = con.execute("SELECT COUNT(*) FROM stage.taxi_zone_boundary").fetchone()[0]

        if (
            not force_reload
            and ("taxi_zone_lookup", lookup_sha) in loaded_ok
            and ("taxi_zone_boundary", shp_sha) in loaded_ok
            and cur_lookup == 265
            and cur_boundary == 263
        ):
            return {
                "taxi_zone_lookup_rows": cur_lookup,
                "taxi_zone_boundary_rows": cur_boundary,
                "skipped_incremental": True,
            }

        boundary_rows, _ = read_shapefile_wgs84_features(shp_path)
        # 3b: Taxi Zones Lookup CSV (265 rows)
        con.execute("DELETE FROM stage.taxi_zone_lookup;")
        con.execute(
            f"""
            INSERT INTO stage.taxi_zone_lookup (location_id, borough, zone, service_zone)
            SELECT LocationID, Borough, Zone, service_zone
            FROM read_csv_auto('{lookup_csv.as_posix()}', header=true);
            """
        )
        lookup_cnt = con.execute("SELECT COUNT(*) FROM stage.taxi_zone_lookup").fetchone()[0]

        # 3c: Taxi Zones Boundary Shapefile -> WGS84 GeoJSON (263 unique LocationIDs)
        con.execute("DELETE FROM stage.taxi_zone_boundary;")
        con.executemany(
            """
            INSERT INTO stage.taxi_zone_boundary (
                location_id, zone_name, borough, shape_leng, shape_area, geometry_geojson
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    r["location_id"],
                    r["zone_name"],
                    r["borough"],
                    r["shape_leng"],
                    r["shape_area"],
                    r["geometry_geojson"],
                )
                for r in boundary_rows
            ],
        )
        boundary_cnt = con.execute("SELECT COUNT(*) FROM stage.taxi_zone_boundary").fetchone()[0]

        # Audit log & watermark update
        con.execute(
            """
            INSERT INTO etl.batch_run (
                batch_name, source_name, source_file, source_file_sha256,
                status, rows_read, rows_loaded_stage, rows_quarantined, completed_at
            )
            VALUES
                ('stage_load_zone_lookup', 'taxi_zone_lookup', ?, ?, 'SUCCESS', ?, ?, 0, CURRENT_TIMESTAMP),
                ('stage_load_zone_boundary', 'taxi_zone_boundary', ?, ?, 'SUCCESS', ?, ?, 0, CURRENT_TIMESTAMP);
            """,
            [
                "data/Taxi Zones Lookup/taxi+_zone_lookup.csv",
                lookup_sha,
                lookup_cnt,
                lookup_cnt,
                "data/Taxi Zones Boundary/taxi_zones/taxi_zones.shp",
                shp_sha,
                boundary_cnt,
                boundary_cnt,
            ],
        )
        con.execute(
            """
            UPDATE etl.metadata
            SET lset = cet, cet = CURRENT_TIMESTAMP
            WHERE source_name IN ('taxi_zone_lookup', 'taxi_zone_boundary');
            """
        )
        return {
            "taxi_zone_lookup_rows": lookup_cnt,
            "taxi_zone_boundary_rows": boundary_cnt,
        }
    finally:
        con.close()


@test
def test_output(output, *args) -> None:
    assert output is not None, "load_stage_zones_and_boundary returned None"
    assert output["taxi_zone_lookup_rows"] == 265, f"Expected 265 zones, got {output['taxi_zone_lookup_rows']}"
    assert output["taxi_zone_boundary_rows"] == 263, f"Expected 263 polygons, got {output['taxi_zone_boundary_rows']}"
