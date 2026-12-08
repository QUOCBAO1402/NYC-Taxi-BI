"""Step 2 (Data Loader): Read watermarks (lset, cet) from etl.metadata and scan the
24 NYC Yellow Taxi Parquet source files with SHA-256 verification.
"""
from __future__ import annotations

import sys
from pathlib import Path

_MAGE_ROOT = Path(__file__).resolve().parents[1]
if str(_MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAGE_ROOT))

from utils.etl_helpers import compute_sha256, discover_trip_parquet_files, open_duckdb

if "data_loader" not in globals():
    from mage_ai.data_preparation.decorators import data_loader
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@data_loader
def get_lset_cet(init_result=None, *args, **kwargs):
    files = discover_trip_parquet_files()
    con = open_duckdb(read_only=False)
    try:
        meta_rows = con.execute(
            "SELECT source_name, CAST(lset AS VARCHAR), CAST(cet AS VARCHAR) FROM etl.metadata ORDER BY source_name"
        ).fetchall()
        loaded_ok = {
            (r[0], r[1])
            for r in con.execute(
                "SELECT source_file, source_file_sha256 FROM etl.batch_run WHERE status = 'SUCCESS'"
            ).fetchall()
        }
    finally:
        con.close()

    manifest = []
    for item in files:
        sha = compute_sha256(Path(item["abs_path"]))
        already_loaded = (item["source_file"], sha) in loaded_ok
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
    assert output["file_count"] == 24, f"Expected 24 Parquet files, found {output['file_count']}"
