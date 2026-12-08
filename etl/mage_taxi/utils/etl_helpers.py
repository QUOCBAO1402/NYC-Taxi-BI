"""Shared DuckDB, metadata, shapefile (EPSG:2263 -> EPSG:4326), and dbt helpers
for the NYC-Taxi-BI Phase 3 Mage.ai pipeline and standalone CLI runner.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import duckdb
from dotenv import load_dotenv


def get_project_root() -> Path:
    env_root = os.environ.get("PROJECT_ROOT")
    if env_root:
        p = Path(env_root)
        if p.exists():
            return p.resolve()
    # etl/mage_taxi/utils/etl_helpers.py -> parents[3] is repo root
    return Path(__file__).resolve().parents[3]


def load_project_env() -> Path:
    root = get_project_root()
    env_file = root / ".env"
    if env_file.exists():
        load_dotenv(env_file, override=False)
    return root


def resolve_path(env_key: str, default_rel: str) -> Path:
    root = load_project_env()
    raw = os.environ.get(env_key, default_rel)
    p = Path(raw)
    return p if p.is_absolute() else (root / p).resolve()


def get_db_path() -> Path:
    db_path = resolve_path("DUCKDB_DATABASE_PATH", "data/duckdb/warehouse.duckdb")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def get_temp_dir() -> Path:
    tmp_dir = resolve_path("DUCKDB_TEMP_DIR", "tmp/duckdb_spill")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def get_memory_limit() -> str:
    load_project_env()
    return os.environ.get("DUCKDB_MEMORY_LIMIT", "4GB")


def open_duckdb(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    db_path = get_db_path()
    tmp_dir = get_temp_dir()
    mem_limit = get_memory_limit()
    con = duckdb.connect(str(db_path), read_only=read_only)
    if not read_only:
        con.execute(f"SET memory_limit = '{mem_limit}';")
        con.execute(f"SET temp_directory = '{tmp_dir.as_posix()}';")
        con.execute("SET preserve_insertion_order = false;")
    return con


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def discover_trip_parquet_files() -> list[dict[str, Any]]:
    root = load_project_env()
    trips_dir = resolve_path("SOURCE_TRIPS_DIR", "data/Yellow Taxi Trip Record Data")
    pattern = re.compile(r"yellow_tripdata_(\d{4})-(\d{2})\.parquet$", re.IGNORECASE)
    records: list[dict[str, Any]] = []
    for p in sorted(trips_dir.rglob("*.parquet")):
        m = pattern.search(p.name)
        if not m:
            continue
        yr, mo = int(m.group(1)), int(m.group(2))
        rel = p.resolve().relative_to(root).as_posix()
        records.append(
            {
                "source_name": f"yellow_tripdata_{yr}",
                "source_file": rel,
                "abs_path": p.resolve().as_posix(),
                "year": yr,
                "month": mo,
                "size_bytes": p.stat().st_size,
            }
        )
    records.sort(key=lambda r: (r["year"], r["month"]))
    return records


def _transform_ring(coords: list[tuple[float, float]], transformer) -> list[list[float]]:
    xs = [c[0] for c in coords]
    ys = [c[1] for c in coords]
    lons, lats = transformer.transform(xs, ys)
    return [[round(float(lon), 6), round(float(lat), 6)] for lon, lat in zip(lons, lats)]


def read_shapefile_wgs84_features(shp_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read taxi_zones.shp (EPSG:2263) and reproject all polygons to WGS84 (EPSG:4326).

    Returns:
      - rows_by_location: list of dicts grouped by LocationID (263 unique LocationIDs)
        suitable for stage.taxi_zone_boundary
      - feature_collection: RFC 7946 GeoJSON FeatureCollection for Power BI GIS map
    """
    import shapefile  # pyshp
    from pyproj import Transformer

    transformer = Transformer.from_crs("EPSG:2263", "EPSG:4326", always_xy=True)
    reader = shapefile.Reader(str(shp_path))
    field_names = [f[0] for f in reader.fields[1:]]

    grouped: dict[int, dict[str, Any]] = {}
    for sr in reader.iterShapeRecords():
        rec = dict(zip(field_names, sr.record))
        lid = int(rec["LocationID"])
        parts = list(sr.shape.parts) + [len(sr.shape.points)]
        rings = []
        for idx in range(len(parts) - 1):
            ring_pts = sr.shape.points[parts[idx] : parts[idx + 1]]
            if len(ring_pts) >= 4:
                rings.append(_transform_ring(ring_pts, transformer))

        entry = grouped.setdefault(
            lid,
            {
                "location_id": lid,
                "zone_name": str(rec.get("zone", "")).strip(),
                "borough": str(rec.get("borough", "")).strip(),
                "shape_leng": float(rec.get("Shape_Leng") or 0.0),
                "shape_area": float(rec.get("Shape_Area") or 0.0),
                "polygons": [],
            },
        )
        if rings:
            entry["polygons"].append(rings)

    rows_by_location: list[dict[str, Any]] = []
    features: list[dict[str, Any]] = []
    for lid in sorted(grouped.keys()):
        item = grouped[lid]
        polys = item["polygons"]
        if len(polys) == 1:
            geom = {"type": "Polygon", "coordinates": polys[0]}
        else:
            geom = {"type": "MultiPolygon", "coordinates": polys}
        geom_json = json.dumps(geom, separators=(",", ":"))
        rows_by_location.append(
            {
                "location_id": lid,
                "zone_name": item["zone_name"],
                "borough": item["borough"],
                "shape_leng": item["shape_leng"],
                "shape_area": item["shape_area"],
                "geometry_geojson": geom_json,
            }
        )
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "LocationID": lid,
                    "Zone": item["zone_name"],
                    "Borough": item["borough"],
                },
                "geometry": geom,
            }
        )

    fc = {"type": "FeatureCollection", "features": features}
    return rows_by_location, fc


def run_dbt_command(dbt_args: list[str]) -> str:
    """Run dbt CLI using the active Python environment with unified env vars."""
    root = load_project_env()
    dbt_dir = resolve_path("DBT_PROFILES_DIR", "etl/dbt_taxi")
    env = os.environ.copy()
    env["DUCKDB_DATABASE_PATH"] = get_db_path().as_posix()
    env["DUCKDB_TEMP_DIR"] = get_temp_dir().as_posix()
    env["DUCKDB_MEMORY_LIMIT"] = get_memory_limit()
    env["DBT_PROFILES_DIR"] = dbt_dir.as_posix()

    cmd = [
        sys.executable,
        "-m",
        "dbt.cli.main",
        *dbt_args,
        "--project-dir",
        dbt_dir.as_posix(),
        "--profiles-dir",
        dbt_dir.as_posix(),
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    if proc.returncode != 0:
        raise RuntimeError(f"dbt command failed ({' '.join(dbt_args)}):\n{output}")
    return output
