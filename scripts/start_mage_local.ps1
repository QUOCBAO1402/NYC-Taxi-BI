# Khởi động Mage.ai UI cục bộ trên cổng 6789 (Python 3.11 .venv, không hỏi đăng nhập)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$env:PROJECT_ROOT = $Root
$env:DUCKDB_DATABASE_PATH = Join-Path $Root "data\duckdb\warehouse.duckdb"
$env:DUCKDB_MEMORY_LIMIT = "4GB"
$env:DUCKDB_TEMP_DIR = Join-Path $Root "tmp\duckdb_spill"
$env:DBT_PROFILES_DIR = Join-Path $Root "etl\dbt_taxi"
$env:EXPORT_PARQUET_DIR = Join-Path $Root "data\exports\parquet"
$env:REQUIRE_USER_AUTHENTICATION = "0"

Write-Host "Starting Mage.ai UI at http://localhost:6789 ..." -ForegroundColor Cyan
& "$Root\.venv\Scripts\mage.exe" start etl/mage_taxi --port 6789
