"""Step 2 (Data Loader): Read watermarks (lset, cet) from etl.metadata and scan all
NYC Yellow Taxi Parquet source files with SHA-256 verification (supports incremental 2026+ files).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Mage runs block source through exec(), where __file__ does not exist.
if "__file__" in globals():
    _MAGE_ROOT = Path(__file__).resolve().parents[1]
else:
    _MAGE_ROOT = Path(os.environ.get("PROJECT_ROOT") or Path.cwd()).resolve() / "etl" / "mage_taxi"
if str(_MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAGE_ROOT))

from utils.etl_helpers import current_trips, trip_config, compute_sha256, discover_trip_parquet_files, open_duckdb, reject_out_of_scope_files

if "data_loader" not in globals():
    from mage_ai.data_preparation.decorators import data_loader
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@data_loader
def get_lset_cet(init_result=None, *args, **kwargs):
    files = discover_trip_parquet_files()
    reject_out_of_scope_files(files)
    con = open_duckdb(read_only=False)
    try:
        # Ensure etl.metadata has rows for any newly discovered year (e.g., yellow_tripdata_2026)
        for src_name in sorted({f["source_name"] for f in files}):
            con.execute(
                """
                INSERT INTO etl.metadata (source_name, lset, cet)
                VALUES (?, TIMESTAMP '1900-01-01 00:00:00', TIMESTAMP '1900-01-01 00:00:00')
                ON CONFLICT (source_name) DO NOTHING
                """,
                [src_name],
            )
        meta_rows = con.execute(
            "SELECT source_name, CAST(lset AS VARCHAR), CAST(cet AS VARCHAR) FROM etl.metadata ORDER BY source_name"
        ).fetchall()
        loaded_ok = current_trips(con)
        config = trip_config(con)
    finally:
        con.close()

    manifest = []
    for item in files:
        sha = compute_sha256(Path(item["abs_path"]))
        already_loaded = loaded_ok.get((item["source_name"], item["source_file"])) == (sha, config)
        manifest.append({**item, "sha256": sha, "already_loaded": already_loaded})

    return {
        "watermarks": [{"source_name": r[0], "lset": r[1], "cet": r[2]} for r in meta_rows],
        "file_count": len(manifest),
        "pending_count": sum(1 for m in manifest if not m["already_loaded"]),
        "files": manifest,
    }


@test
def test_output(output, *args) -> None:
    assert output is not None, "get_lset_cet returned None"
    assert output["file_count"] >= 1, f"Expected >= 1 Parquet file, found {output['file_count']}"
