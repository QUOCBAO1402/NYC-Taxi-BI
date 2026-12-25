"""Shared DuckDB, metadata, shapefile (EPSG:2263 -> EPSG:4326 GeoJSON/TopoJSON + Shapely
geometric centroids), and dbt helpers for the NYC-Taxi-BI Phase 3 Mage.ai pipeline and CLI runner.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb



def sql_quote_str(value: str) -> str:
    """Safely quote a string literal for DuckDB SQL statements."""
    return "'" + value.replace("'", "''") + "'"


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
        from dotenv import load_dotenv
        load_dotenv(env_file, override=False)
    return root


def resolve_path(env_key: str, default_rel: str) -> Path:
    root = load_project_env()
    raw = os.environ.get(env_key, default_rel)
    p = Path(raw)
    return p if p.is_absolute() else (root / p).resolve()


def sample_namespace() -> str:
    limit = get_sample_row_limit()
    months = sorted(set(os.environ.get('SAMPLE_MONTHS', '').split(',')) - {''})
    if not limit and not months:
        return ''
    return 'sample-' + hashlib.sha256(json.dumps([limit, months]).encode()).hexdigest()[:16]


def trip_config(con) -> str:
    # Bump the version if classification semantics change without changing rules.
    rules = con.execute('SELECT rule_code, rule_group, severity_level, action, threshold_value, is_enabled FROM etl.dq_rules ORDER BY rule_code').fetchall()
    payload = json.dumps(['trips-v3', sample_namespace(), get_scope_bounds(), rules], default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def current_trips(con) -> dict:
    rows = con.execute("""
        SELECT source_name, source_file, source_file_sha256, load_config
        FROM etl.batch_run WHERE stage_name='stage_trips' AND status='SUCCESS'
        QUALIFY row_number() OVER (PARTITION BY source_name, source_file
            ORDER BY completed_at DESC NULLS LAST, batch_id DESC) = 1
    """).fetchall()
    return {(name, path): (sha, config) for name, path, sha, config in rows}


def record_dds_checkpoint() -> None:
    """Remember which Stage batch the DDS was built from (called after the DDS gate passes)."""
    with open_duckdb() as con:
        con.execute("""CREATE OR REPLACE TABLE etl.dds_checkpoint AS
            SELECT max(batch_id) AS batch_id FROM etl.batch_run WHERE status = 'SUCCESS'""")


def get_db_path() -> Path:
    db_path = resolve_path("DUCKDB_DATABASE_PATH", "data/duckdb/warehouse.duckdb")
    if sample_namespace():
        db_path = db_path.parent / sample_namespace() / db_path.name
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def get_temp_dir() -> Path:
    tmp_dir = resolve_path("DUCKDB_TEMP_DIR", "tmp/duckdb_spill")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def get_memory_limit() -> str:
    load_project_env()
    return os.environ.get("DUCKDB_MEMORY_LIMIT", "4GB")


def get_scope_bounds() -> tuple[str, str]:
    """Return configurable [start, end) timestamp bounds for valid pickup scope."""
    load_project_env()
    start = os.environ.get("SCOPE_START_DATE", "2024-01-01 00:00:00").strip()
    end = os.environ.get("SCOPE_END_DATE", "2026-01-01 00:00:00").strip()
    return start, end


def reject_out_of_scope_files(files: list[dict[str, Any]]) -> None:
    """Fail before loading: such a file would be quarantined entirely while every gate still passes."""
    start, end = (datetime.fromisoformat(v) for v in get_scope_bounds())
    bad = []
    for f in files:
        month = datetime(f["year"], f["month"], 1)
        next_month = datetime(f["year"] + f["month"] // 12, f["month"] % 12 + 1, 1)
        if next_month <= start or month >= end:
            bad.append(f["source_file"])
    if bad:
        raise ValueError(
            f"Source months outside scope [{start:%Y-%m-%d}, {end:%Y-%m-%d}): {bad}. "
            "Extend SCOPE_START_DATE/SCOPE_END_DATE or remove these files."
        )


def get_sample_row_limit() -> int | None:
    """Optional row cap per Parquet file for lightweight integration testing (None = full 100%)."""
    load_project_env()
    raw = os.environ.get("SAMPLE_ROW_LIMIT", "").strip()
    if not raw:
        return None
    val = int(raw)
    return val if val > 0 else None


def open_duckdb(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    db_path = get_db_path()
    tmp_dir = get_temp_dir()
    mem_limit = get_memory_limit()
    con = duckdb.connect(str(db_path), read_only=read_only)
    if not read_only:
        con.execute(f"SET memory_limit = {sql_quote_str(mem_limit)};")
        con.execute(f"SET temp_directory = {sql_quote_str(tmp_dir.as_posix())};")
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
        try:
            rel = p.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = p.name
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

    # Optional file filter for lightweight sample testing (e.g., "2024-01,2025-05,2025-06,2025-12")
    only_months_raw = os.environ.get("SAMPLE_MONTHS", "").strip()
    if only_months_raw:
        allowed = {x.strip() for x in only_months_raw.split(",") if x.strip()}
        records = [r for r in records if f"{r['year']}-{r['month']:02d}" in allowed]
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
                "id": lid,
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


def compute_geometric_centroids(fc: dict[str, Any]) -> dict[int, tuple[float, float]]:
    """Compute true area-weighted geometric centroids (fallback representative_point if concave)
    using Shapely instead of naive boundary vertex averaging.
    Returns mapping {LocationID: (lat, lon)}.
    """
    from shapely.geometry import shape

    centroids: dict[int, tuple[float, float]] = {}
    for feat in fc["features"]:
        lid = int(feat["properties"]["LocationID"])
        geom = shape(feat["geometry"])
        if not geom.is_valid:
            geom = geom.buffer(0)
        pt = geom.centroid
        if not geom.contains(pt):
            pt = geom.representative_point()
        centroids[lid] = (round(float(pt.y), 6), round(float(pt.x), 6))
    return centroids


def build_topojson_from_fc(fc: dict[str, Any], simplify_tolerance: float = 0.0002) -> dict[str, Any]:
    """Convert WGS84 GeoJSON FeatureCollection into compact RFC TopoJSON v1
    (prequantize=False) suitable for Power BI Shape Map visual (matched on LocationID).
    """
    from shapely.geometry import mapping, shape

    arcs: list[list[list[float]]] = []
    geometries: list[dict[str, Any]] = []

    def add_ring(ring_coords) -> int:
        pts = [[round(float(c[0]), 5), round(float(c[1]), 5)] for c in ring_coords]
        idx = len(arcs)
        arcs.append(pts)
        return idx

    for feat in fc["features"]:
        lid = int(feat["properties"]["LocationID"])
        geom = shape(feat["geometry"])
        if not geom.is_valid:
            geom = geom.buffer(0)
        if simplify_tolerance > 0:
            geom = geom.simplify(simplify_tolerance, preserve_topology=True)
        mapped = mapping(geom)
        gtype = mapped["type"]
        props = {
            "LocationID": lid,
            "Zone": feat["properties"]["Zone"],
            "Borough": feat["properties"]["Borough"],
        }
        if gtype == "Polygon":
            poly_arcs = [add_ring(ring) for ring in mapped["coordinates"]]
            geometries.append({"type": "Polygon", "id": lid, "properties": props, "arcs": poly_arcs})
        elif gtype == "MultiPolygon":
            mp_arcs = [[add_ring(ring) for ring in poly] for poly in mapped["coordinates"]]
            geometries.append({"type": "MultiPolygon", "id": lid, "properties": props, "arcs": mp_arcs})

    return {
        "type": "Topology",
        "objects": {
            "taxi_zones": {
                "type": "GeometryCollection",
                "geometries": geometries,
            }
        },
        "arcs": arcs,
    }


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
