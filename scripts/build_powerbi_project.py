"""Build an executive-grade, zero-defect Power BI Project (.pbip) in NATIVE v4.2 TMDL + v4.0 PBIR
for NYC Yellow Taxi BI 2024-2025 (CSC12107 Group 08):
  dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip

Key Architecture & Week 9-10 Rubric Upgrades:
  1. Pure-Business Star Schema + Isolated Operational Audit Tables:
     - Auto Date/Time DISABLED (__PBI_TimeIntelligenceEnabled = 0, ZERO LocalDateTable_*).
     - Official dim_date table (DateKey >= 20240101..20251231, sentinel 1900-01-01 removed)
       marked as Date Table (dataCategory: Time, isKey on Ngày) with Year->Quarter->Month->Day hierarchy.
     - Conformed Dimensions (dim_year_month, dim_date, dim_borough, dim_vendor, dim_location, dim_role)
       with filter scope limited by each aggregate grain.
     - Isolated Audit tables (etl_batch_run, etl_dq_audit_log, etl_dq_rules) for Page 6 and
       Isolated AI tables (ai_executive_summary, ai_daily_forecast_anomaly) for Page 1 & Page 7
       with ZERO relationships into business Star Schema tables.
  2. Analytical Correctness:
     - AR-01 uses true Weighted Avg Tip % = SUM(tip)/SUM(fare) & Weighted Speed = SUM(dist)/SUM(hours),
       eliminating the 136.44% / 327.28% unweighted ratio explosion.
     - BR-01 supports Daily Trips & Passengers via dim_date + agg_revenue_daily_borough_vendor
       plus Time Intelligence (TOTALYTD & SAMEPERIODLASTYEAR on dim_date[Ngày]).
     - BR-06 disambiguates duplicate zone names (#LocationID) + Dynamic Top 15 filter + DENSE Rank.
     - AR-05a switches dynamically between Pickup & Dropoff on the GIS Map & Outside-Map KPI Card.
  3. Week 10 UX, Audit & Grounded AI Features:
     - Drill-through enabled on Page 4 (Quận, Tháng-Năm) and Page 5 (Quận, Nhà cung cấp, Tháng-Năm).
     - Grounded Gemini AI Executive Summary via DAX LOOKUPVALUE on Page 1 (with live DAX fallback).
     - Page 6: Giám sát ETL & Audit DQ (Severity 1-5 Reject vs Suspect + Dynamic DQ Rules).
     - Page 7: Dự báo AI & Bất thường (30-Day Jan 2026 Forecast, Q4/2025 MAPE & IsolationForest Anomalies).
  4. Auto-syncs dashboards/dax/nyc_taxi_measures.dax 1-to-1 with _Measures.tmdl.
"""
from __future__ import annotations

import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PBI_DIR = ROOT / "dashboards" / "powerbi"
MODEL_DIR = PBI_DIR / "NYC_Taxi_BI_Nhom08.SemanticModel"
MODEL_DEF = MODEL_DIR / "definition"
TABLES_DIR = MODEL_DEF / "tables"
REPORT_DIR = PBI_DIR / "NYC_Taxi_BI_Nhom08.Report"
REPORT_DEF = REPORT_DIR / "definition"
PAGES_DIR = REPORT_DEF / "pages"
CUSTOM_THEME_NAME = "NYC_Taxi_Executive_Theme.json"
CUSTOM_THEME_PATH = REPORT_DIR / "StaticResources" / "RegisteredResources" / CUSTOM_THEME_NAME
DAX_REF_PATH = ROOT / "dashboards" / "dax" / "nyc_taxi_measures.dax"

# Deterministic UUIDv5 generator so git diffs stay clean across regenerations
_NS = uuid.UUID("7f3d5a90-2b8e-4c11-9a44-8c1e20260808")


def stable_uuid(key: str) -> str:
    return str(uuid.uuid5(_NS, key))


def stable_vid(key: str) -> str:
    return uuid.uuid5(_NS, f"visual:{key}").hex[:20]


def quote_tmdl_id(name: str) -> str:
    """Quote TMDL identifier with single quotes if it has spaces, punctuation, or non-ASCII chars."""
    if not name:
        return "''"
    safe = name.isascii() and all(ch.isalnum() or ch == "_" for ch in name) and not name[0].isdigit()
    if safe:
        return name
    return "'" + name.replace("'", "''") + "'"


# ------------------------------------------------------------------------------
# Power Query M Helpers
# ------------------------------------------------------------------------------
def _borough_vi_m(src_col: str, dst_col: str) -> str:
    return (
        f'Table.AddColumn({{prev}}, "{dst_col}", each '
        f'if [{src_col}] = "Unknown" then "Chưa rõ vùng" '
        f'else if [{src_col}] = "N/A" then "Ngoài NYC (N/A)" '
        f'else if [{src_col}] = "EWR" then "Sân bay Newark" '
        f'else [{src_col}], type text)'
    )


def _tod_vi_m(src_col: str = "time_of_day", dst_col: str = "tod_vi") -> str:
    return (
        f'Table.AddColumn({{prev}}, "{dst_col}", each '
        f'if [{src_col}] = "Early Morning (00:00-05:59)" then "0h–6h (Sớm)" '
        f'else if [{src_col}] = "Morning Rush (06:00-09:59)" then "6h–10h (Sáng)" '
        f'else if [{src_col}] = "Midday (10:00-15:59)" then "10h–16h (Trưa)" '
        f'else if [{src_col}] = "Evening Rush (16:00-19:59)" then "16h–20h (Chiều)" '
        f'else if [{src_col}] = "Night (20:00-23:59)" then "20h–24h (Tối)" '
        f'else "ALL", type text)'
    )


def make_parquet_m(
    filename: str,
    filter_expr: str | None = None,
    add_ym_key: bool = False,
    extra_m: list[tuple[str, str]] | None = None,
) -> list[str]:
    assigns = [
        f'    Source = Parquet.Document(File.Contents(ExportFolderPath & "\\{filename}"), [Compression=null, LegacyColumnNameEncoding=false, MaxDepth=null])'
    ]
    prev = "Source"
    if filter_expr:
        assigns.append(f"    FilteredRows = Table.SelectRows({prev}, each {filter_expr})")
        prev = "FilteredRows"
    if add_ym_key:
        assigns.append(
            f'    AddedYM = Table.AddColumn({prev}, "year_month_key", each if [year] <> null and [month] <> null and Int64.From([year]) >= 2024 and Int64.From([year]) <= 2025 then Int64.From([year]) * 100 + Int64.From([month]) else null, Int64.Type)'
        )
        prev = "AddedYM"
    if extra_m:
        for step_name, step_expr in extra_m:
            assigns.append(f"    {step_name} = {step_expr.format(prev=prev)}")
            prev = step_name

    lines = ["let"]
    for idx, ln in enumerate(assigns):
        lines.append(ln + ("," if idx < len(assigns) - 1 else ""))
    lines.append("in")
    lines.append(f"    {prev}")
    return lines


def col_spec(
    name: str,
    dtype: str,
    source_col: str | None = None,
    fmt: str | None = None,
    summarize: str = "none",
    data_cat: str | None = None,
    sort_by: str | None = None,
    hidden: bool = False,
    is_key: bool = False,
    underlying_date: bool = False,
) -> dict[str, Any]:
    return {
        "name": name,
        "dataType": dtype,
        "sourceColumn": source_col or name,
        "formatString": fmt,
        "summarizeBy": summarize,
        "dataCategory": data_cat,
        "sortByColumn": sort_by,
        "isHidden": hidden,
        "isKey": is_key,
        "underlyingDate": underlying_date,
    }


def meas_spec(
    name: str,
    expr: str,
    fmt: str = "#,0",
    folder: str = "01. Chỉ tiêu chính",
    doc: str | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "expression": expr.strip(),
        "formatString": fmt,
        "displayFolder": folder,
        "doc": doc,
    }


# ------------------------------------------------------------------------------
# TMDL Writers (Strict Tab Indentation per Microsoft TMDL Spec)
# ------------------------------------------------------------------------------
def render_table_tmdl(tbl: dict[str, Any]) -> str:
    tname = tbl["name"]
    lines: list[str] = []
    if tbl.get("doc"):
        lines.append(f"/// {tbl['doc']}")
    lines.append(f"table {quote_tmdl_id(tname)}")
    lines.append(f"\tlineageTag: {stable_uuid(f'table:{tname}')}")
    if tbl.get("dataCategory"):
        lines.append(f"\tdataCategory: {tbl['dataCategory']}")
    lines.append("")

    for m in tbl.get("measures", []):
        mname = m["name"]
        if m.get("doc"):
            lines.append(f"\t/// {m['doc']}")
        expr_lines = m["expression"].splitlines()
        if len(expr_lines) == 1:
            lines.append(f"\tmeasure {quote_tmdl_id(mname)} = {expr_lines[0]}")
        else:
            lines.append(f"\tmeasure {quote_tmdl_id(mname)} =")
            for el in expr_lines:
                lines.append(f"\t\t\t{el}")
        if m.get("formatString"):
            lines.append(f"\t\tformatString: {m['formatString']}")
        if m.get("displayFolder"):
            lines.append(f"\t\tdisplayFolder: {m['displayFolder']}")
        lines.append(f"\t\tlineageTag: {stable_uuid(f'measure:{tname}:{mname}')}")
        lines.append("")

    for c in tbl.get("columns", []):
        cname = c["name"]
        lines.append(f"\tcolumn {quote_tmdl_id(cname)}")
        lines.append(f"\t\tdataType: {c['dataType']}")
        if c.get("isKey"):
            lines.append("\t\tisKey")
        if c.get("isHidden"):
            lines.append("\t\tisHidden")
        if c.get("formatString"):
            lines.append(f"\t\tformatString: {c['formatString']}")
        lines.append(f"\t\tlineageTag: {stable_uuid(f'col:{tname}:{cname}')}")
        if c.get("dataCategory"):
            lines.append(f"\t\tdataCategory: {c['dataCategory']}")
        lines.append(f"\t\tsummarizeBy: {c['summarizeBy']}")
        lines.append(f"\t\tsourceColumn: {c['sourceColumn']}")
        if c.get("sortByColumn"):
            lines.append(f"\t\tsortByColumn: {quote_tmdl_id(c['sortByColumn'])}")
        if c.get("underlyingDate"):
            lines.append("")
            lines.append("\t\tannotation UnderlyingDateTimeDataType = Date")
        lines.append("")

    for h in tbl.get("hierarchies", []):
        hname = h["name"]
        lines.append(f"\thierarchy {quote_tmdl_id(hname)}")
        lines.append(f"\t\tlineageTag: {stable_uuid(f'hier:{tname}:{hname}')}")
        lines.append("")
        for lvl_name, col_name in h["levels"]:
            lines.append(f"\t\tlevel {quote_tmdl_id(lvl_name)}")
            lines.append(f"\t\t\tlineageTag: {stable_uuid(f'hlvl:{tname}:{hname}:{lvl_name}')}")
            lines.append(f"\t\t\tcolumn: {quote_tmdl_id(col_name)}")
            lines.append("")

    part_m: list[str] = tbl["partition_m"]
    lines.append(f"\tpartition {quote_tmdl_id(tname)} = m")
    lines.append("\t\tmode: import")
    lines.append("\t\tsource =")
    for ml in part_m:
        lines.append(f"\t\t\t\t{ml}")
    lines.append("")
    return "\n".join(lines)


def build_semantic_model_spec() -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    # --- 1. dim_year_month ---
    t_dim_ym = {
        "name": "dim_year_month",
        "doc": "Chiều Tháng–Năm chuẩn hóa (24 tháng 2024–2025) dùng chung cho toàn bộ bảng tổng hợp.",
        "columns": [
            col_spec("year_month_key", "int64", hidden=True),
            col_spec("Năm", "int64", source_col="year"),
            col_spec("Năm hiển thị", "string", source_col="year_label_vi", sort_by="Năm"),
            col_spec("Tháng", "int64", source_col="month"),
            col_spec("Tháng–Năm", "string", source_col="year_month", sort_by="year_month_key"),
            col_spec("Tên tháng", "string", source_col="month_name_vi", sort_by="Tháng"),
            col_spec("Tháng ngắn", "string", source_col="month_short_vi", sort_by="Tháng"),
            col_spec("Quý", "string", source_col="quarter_name"),
            col_spec("yq_order", "int64", source_col="yq_order", hidden=True),
            col_spec("Quý–Năm", "string", source_col="year_quarter_vi", sort_by="yq_order"),
            col_spec("Số quý", "int64", source_col="quarter", hidden=True),
        ],
        "partition_m": make_parquet_m(
            "dim_year_month.parquet",
            extra_m=[
                ("AddedYearLbl", 'Table.AddColumn({prev}, "year_label_vi", each "Năm " & Text.From([year]), type text)'),
                ("AddedMonthVi", 'Table.AddColumn({prev}, "month_name_vi", each "Tháng " & Text.From([month]), type text)'),
                ("AddedMonthShort", 'Table.AddColumn({prev}, "month_short_vi", each "T" & Text.From([month]), type text)'),
                ("AddedYQOrd", 'Table.AddColumn({prev}, "yq_order", each Int64.From([year]) * 10 + Int64.From([quarter]), Int64.Type)'),
                ("AddedYQVi", 'Table.AddColumn({prev}, "year_quarter_vi", each Text.From([year]) & "-" & Text.From([quarter_name]), type text)'),
            ],
        ),
    }

    # --- 2. dim_date (OFFICIAL MARK AS DATE TABLE: DateKey 20240101..20251231, NO 1900-01-01 sentinel!) ---
    day_vi_date_m = (
        'Table.AddColumn({prev}, "day_name_vi", each '
        'if [DayOfWeekISO] = 1 then "Thứ Hai" '
        'else if [DayOfWeekISO] = 2 then "Thứ Ba" '
        'else if [DayOfWeekISO] = 3 then "Thứ Tư" '
        'else if [DayOfWeekISO] = 4 then "Thứ Năm" '
        'else if [DayOfWeekISO] = 5 then "Thứ Sáu" '
        'else if [DayOfWeekISO] = 6 then "Thứ Bảy" '
        'else "Chủ Nhật", type text)'
    )
    t_dim_date = {
        "name": "dim_date",
        "doc": "Bảng Lịch chuẩn (Mark as Date Table) gồm 731 ngày liên tục 2024-01-01 -> 2025-12-31 (đã lọc bỏ sentinel DateKey=-1 / 1900-01-01).",
        "dataCategory": "Time",
        "columns": [
            col_spec("DateKey", "int64", hidden=True),
            col_spec("Ngày", "dateTime", source_col="FullDate", fmt="yyyy-MM-dd", is_key=True, underlying_date=True),
            col_spec("year_month_key", "int64", hidden=True),
            col_spec("Năm", "int64", source_col="Year"),
            col_spec("Năm hiển thị", "string", source_col="year_label_vi", sort_by="Năm"),
            col_spec("Số quý", "int64", source_col="Quarter", hidden=True),
            col_spec("yq_order", "int64", source_col="yq_order", hidden=True),
            col_spec("Quý–Năm", "string", source_col="year_quarter_vi", sort_by="yq_order"),
            col_spec("Tháng", "int64", source_col="Month"),
            col_spec("Tháng–Năm", "string", source_col="YearMonth", sort_by="year_month_key"),
            col_spec("Tên tháng", "string", source_col="month_name_vi", sort_by="Tháng"),
            col_spec("Ngày trong tháng", "int64", source_col="Day"),
            col_spec("DayOfWeekISO", "int64", hidden=True),
            col_spec("Thứ trong tuần", "string", source_col="day_name_vi", sort_by="DayOfWeekISO"),
            col_spec("Cuối tuần", "boolean", source_col="IsWeekend"),
            col_spec("Ngày lễ Mỹ", "boolean", source_col="IsHoliday"),
        ],
        "hierarchies": [
            {
                "name": "Lịch thời gian (Năm → Quý → Tháng → Ngày)",
                "levels": [
                    ("Năm", "Năm hiển thị"),
                    ("Quý", "Quý–Năm"),
                    ("Tháng", "Tháng–Năm"),
                    ("Ngày", "Ngày"),
                ],
            }
        ],
        "partition_m": make_parquet_m(
            "dim_date.parquet",
            filter_expr="[DateKey] >= 20240101 and [DateKey] <= 20251231",
            extra_m=[
                ("AddedYMKey", 'Table.AddColumn({prev}, "year_month_key", each Int64.From([Year]) * 100 + Int64.From([Month]), Int64.Type)'),
                ("AddedYearLbl", 'Table.AddColumn({prev}, "year_label_vi", each "Năm " & Text.From([Year]), type text)'),
                ("AddedMonthVi", 'Table.AddColumn({prev}, "month_name_vi", each "Tháng " & Text.From([Month]), type text)'),
                ("AddedYQOrd", 'Table.AddColumn({prev}, "yq_order", each Int64.From([Year]) * 10 + Int64.From([Quarter]), Int64.Type)'),
                ("AddedYQVi", 'Table.AddColumn({prev}, "year_quarter_vi", each Text.From([Year]) & "-" & Text.From([QuarterName]), type text)'),
                ("AddedDayVi", day_vi_date_m),
            ],
        ),
    }

    # --- 3. dim_borough (Conformed Borough Dim across ALL 6 borough-bearing tables) ---
    t_dim_borough = {
        "name": "dim_borough",
        "doc": "Chiều Quận đón chuẩn hóa dùng chung xuyên suốt 5 trang nghiệp vụ (chống đứt liên kết Slicer).",
        "columns": [
            col_spec("borough_order", "int64", hidden=True),
            col_spec("Quận", "string", source_col="borough_vi", sort_by="borough_order"),
        ],
        "partition_m": [
            "let",
            '    Source = #table(type table [borough_order = Int64.Type, borough_vi = text], {',
            '        {1, "Manhattan"}, {2, "Queens"}, {3, "Brooklyn"}, {4, "Bronx"},',
            '        {5, "Staten Island"}, {6, "Sân bay Newark"}, {7, "Chưa rõ vùng"}, {8, "Ngoài NYC (N/A)"}',
            "    })",
            "in",
            "    Source",
        ],
    }

    # --- 4. dim_vendor (Conformed Vendor Dim from dim_vendor.parquet) ---
    t_dim_vendor = {
        "name": "dim_vendor",
        "doc": "Chiều Nhà cung cấp TPEP chuẩn hóa (4 mã thực tế TLC 2025: CMT, VTS / Curb, Myle, Helix + Unknown).",
        "columns": [
            col_spec("VendorKey", "int64", hidden=True),
            col_spec("VendorID", "int64", hidden=True),
            col_spec("Tên đầy đủ nhà cung cấp", "string", source_col="VendorName"),
            col_spec("Nhà cung cấp", "string", source_col="VendorAbbreviation"),
        ],
        "partition_m": make_parquet_m("dim_vendor.parquet"),
    }

    # --- 5. dim_location ---
    t_dim_loc = {
        "name": "dim_location",
        "doc": "Chiều 265 khu vực Taxi Zone NYC + Unknown (-1) kèm tâm hình học Shapely WGS84.",
        "columns": [
            col_spec("LocationKey", "int64", hidden=True),
            col_spec("Mã khu vực", "int64", source_col="LocationID"),
            col_spec("Quận", "string", source_col="borough_vi"),
            col_spec("Khu vực", "string", source_col="Zone"),
            col_spec("Phân vùng dịch vụ", "string", source_col="ServiceZone"),
            col_spec("Có đa giác bản đồ", "boolean", source_col="HasPolygonGeometry"),
            col_spec("Vĩ độ", "double", source_col="centroid_lat", data_cat="Latitude", summarize="average"),
            col_spec("Kinh độ", "double", source_col="centroid_lon", data_cat="Longitude", summarize="average"),
        ],
        "partition_m": make_parquet_m(
            "dim_location.parquet",
            extra_m=[("AddedBoroughVi", _borough_vi_m("Borough", "borough_vi"))],
        ),
    }

    # --- 6. dim_role (Conformed Pickup / Dropoff selector for Page 2) ---
    t_dim_role = {
        "name": "dim_role",
        "doc": "Chiều Vai trò (Đón khách / Trả khách) dùng chung cho cả Bản đồ GIS, KPI 264/265, Xu hướng 24h và Heatmap.",
        "columns": [
            col_spec("role_order", "int64", hidden=True),
            col_spec("Vai trò", "string", source_col="role_vi", sort_by="role_order"),
        ],
        "partition_m": [
            "let",
            '    Source = #table(type table [role_order = Int64.Type, role_vi = text], {{1, "Đón khách"}, {2, "Trả khách"}})',
            "in",
            "    Source",
        ],
    }

    # --- 7. cube_trip_revenue ---
    pay_vi_expr = (
        'Table.AddColumn({prev}, "payment_vi", each '
        'if [payment_type_name] = "Credit card" then "Thẻ tín dụng" '
        'else if [payment_type_name] = "Cash" then "Tiền mặt" '
        'else if [payment_type_name] = "Flex Fare trip" then "Cước linh hoạt" '
        'else if [payment_type_name] = "No charge" then "Miễn cước" '
        'else if [payment_type_name] = "Dispute" then "Tranh chấp" '
        'else if [payment_type_name] = "Voided trip" then "Chuyến đã hủy" '
        'else "Chưa rõ", type text)'
    )
    t_cube_rev = {
        "name": "cube_trip_revenue",
        "columns": [
            col_spec("date_level", "string", hidden=True),
            col_spec("Năm", "int64", source_col="year", hidden=True),
            col_spec("Quý", "int64", source_col="quarter", hidden=True),
            col_spec("Tháng", "int64", source_col="month", hidden=True),
            col_spec("year_month_key", "int64", hidden=True),
            col_spec("location_level", "string", hidden=True),
            col_spec("Quận", "string", source_col="borough_vi", hidden=True),
            col_spec("Mã khu vực đón", "int64", source_col="pickup_location_id"),
            col_spec("Khu vực đón", "string", source_col="pickup_zone"),
            col_spec("Nhà cung cấp", "string", source_col="vendor_abbr", hidden=True),
            col_spec("Hình thức thanh toán", "string", source_col="payment_vi"),
            col_spec("grouping_id", "int64", hidden=True),
            col_spec("trip_count", "int64", summarize="sum", hidden=True),
            col_spec("valid_kpi_trips", "int64", summarize="sum", hidden=True),
            col_spec("passenger_valid_trips", "int64", summarize="sum", hidden=True),
            col_spec("recorded_passengers", "double", summarize="sum", hidden=True),
            col_spec("missing_passenger_trips", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("fare_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("congestion_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("airport_fee_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("cbd_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("distance_valid_trips", "int64", summarize="sum", hidden=True),
            col_spec("duration_valid_trips", "int64", summarize="sum", hidden=True),
            col_spec("clean_distance_trips", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("gross_total_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("fare_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("tip_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("tolls_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("extra_sum", "double", summarize="sum", hidden=True),
            col_spec("mta_tax_sum", "double", summarize="sum", hidden=True),
            col_spec("improvement_surcharge_sum", "double", summarize="sum", hidden=True),
            col_spec("congestion_surcharge_sum", "double", summarize="sum", hidden=True),
            col_spec("airport_fee_sum", "double", summarize="sum", hidden=True),
            col_spec("cbd_congestion_fee_sum", "double", summarize="sum", hidden=True),
            col_spec("trip_distance_sum", "double", summarize="sum", hidden=True),
            col_spec("duration_minutes_sum", "double", summarize="sum", hidden=True),
            col_spec("clean_distance_sum", "double", summarize="sum", hidden=True),
            col_spec("clean_duration_minutes_sum", "double", summarize="sum", hidden=True),
        ],
        "partition_m": make_parquet_m(
            "cube_trip_revenue.parquet",
            filter_expr='[date_level] = "Month" and [location_level] = "Zone" and [vendor_abbr] <> "ALL" and [payment_type_name] <> "ALL"',
            add_ym_key=True,
            extra_m=[
                ("AddedPayVi", pay_vi_expr),
                ("AddedBoroughVi", _borough_vi_m("pickup_borough", "borough_vi")),
            ],
        ),
    }

    # --- 8. cube_pickup_dropoff_time ---
    day_vi_expr = (
        'Table.AddColumn({prev}, "day_name_vi", each '
        'if [day_of_week_iso] = 1 then "Thứ Hai" '
        'else if [day_of_week_iso] = 2 then "Thứ Ba" '
        'else if [day_of_week_iso] = 3 then "Thứ Tư" '
        'else if [day_of_week_iso] = 4 then "Thứ Năm" '
        'else if [day_of_week_iso] = 5 then "Thứ Sáu" '
        'else if [day_of_week_iso] = 6 then "Thứ Bảy" '
        'else if [day_of_week_iso] = 7 then "Chủ Nhật" '
        'else "ALL", type text)'
    )
    day_type_vi_expr = (
        'Table.AddColumn({prev}, "day_type_vi", each '
        'if [day_type] = "Weekday" then "Ngày thường" '
        'else if [day_type] = "Weekend" then "Cuối tuần" '
        'else "ALL", type text)'
    )
    tod_ord_expr = (
        'Table.AddColumn({prev}, "tod_order", each '
        'if [time_of_day] = "Early Morning (00:00-05:59)" then 1 '
        'else if [time_of_day] = "Morning Rush (06:00-09:59)" then 2 '
        'else if [time_of_day] = "Midday (10:00-15:59)" then 3 '
        'else if [time_of_day] = "Evening Rush (16:00-19:59)" then 4 '
        'else if [time_of_day] = "Night (20:00-23:59)" then 5 '
        'else 0, Int64.Type)'
    )
    role_vi_expr = (
        'Table.AddColumn({prev}, "role_vi", each '
        'if [event_role] = "Pickup" then "Đón khách" '
        'else if [event_role] = "Dropoff" then "Trả khách" '
        'else [event_role], type text)'
    )
    t_cube_time = {
        "name": "cube_pickup_dropoff_time",
        "columns": [
            col_spec("Vai trò", "string", source_col="role_vi", hidden=True),
            col_spec("date_level", "string", hidden=True),
            col_spec("Năm", "int64", source_col="year", hidden=True),
            col_spec("Quý", "int64", source_col="quarter", hidden=True),
            col_spec("Tháng", "int64", source_col="month", hidden=True),
            col_spec("year_month_key", "int64", hidden=True),
            col_spec("day_of_week_iso", "int64", hidden=True),
            col_spec("Thứ trong tuần", "string", source_col="day_name_vi", sort_by="day_of_week_iso"),
            col_spec("Loại ngày", "string", source_col="day_type_vi"),
            col_spec("tod_order", "int64", hidden=True),
            col_spec("Khung giờ", "string", source_col="tod_vi", sort_by="tod_order"),
            col_spec("Giờ trong ngày", "int64", source_col="hour"),
            col_spec("grouping_id", "int64", hidden=True),
            col_spec("event_count", "int64", summarize="sum", hidden=True),
            col_spec("passenger_valid_events", "int64", summarize="sum", hidden=True),
            col_spec("recorded_passengers", "double", summarize="sum", hidden=True),
            col_spec("missing_passenger_events", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_nonnull_events", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_sum", "double", summarize="sum", hidden=True),
        ],
        "partition_m": make_parquet_m(
            "cube_pickup_dropoff_time.parquet",
            filter_expr='[date_level] = "Month" and [year] <> null and [year] >= 2024 and [year] <= 2025',
            add_ym_key=True,
            extra_m=[
                ("AddedRoleVi", role_vi_expr),
                ("AddedDayVi", day_vi_expr),
                ("AddedDayTypeVi", day_type_vi_expr),
                ("AddedTodVi", _tod_vi_m("time_of_day", "tod_vi")),
                ("AddedTodOrd", tod_ord_expr),
            ],
        ),
    }

    # --- 9. cube_passenger_rate (Weighted Tip / Weighted Speed / Clean Distance / Borough!) ---
    rate_vi_expr = (
        'Table.AddColumn({prev}, "rate_vi", each '
        'if [rate_code_name] = "Standard rate" then "Cước tiêu chuẩn" '
        'else if [rate_code_name] = "JFK (Flat Rate)" then "Sân bay JFK" '
        'else if [rate_code_name] = "Newark" then "Sân bay Newark" '
        'else if [rate_code_name] = "Nassau or Westchester" then "Ngoại ô Nassau" '
        'else if [rate_code_name] = "Negotiated fare" then "Cước thỏa thuận" '
        'else if [rate_code_name] = "Group ride" then "Đi ghép nhóm" '
        'else if [rate_code_name] = "Unknown / Missing Rate Code" then "Khuyết mã biểu giá" '
        'else "Biểu giá chưa rõ", type text)'
    )
    dist_vi_expr = (
        'Table.AddColumn({prev}, "dist_vi", each '
        'if [trip_distance_bucket] = "Invalid/Zero" then "≤ 0 dặm" '
        'else if [trip_distance_bucket] = "< 1 mile" then "< 1 dặm" '
        'else if [trip_distance_bucket] = "1-3 miles" then "1–3 dặm" '
        'else if [trip_distance_bucket] = "3-5 miles" then "3–5 dặm" '
        'else if [trip_distance_bucket] = "5-10 miles" then "5–10 dặm" '
        'else "> 10 dặm", type text)'
    )
    dist_ord_expr = (
        'Table.AddColumn({prev}, "dist_order", each '
        'if [trip_distance_bucket] = "Invalid/Zero" then 1 '
        'else if [trip_distance_bucket] = "< 1 mile" then 2 '
        'else if [trip_distance_bucket] = "1-3 miles" then 3 '
        'else if [trip_distance_bucket] = "3-5 miles" then 4 '
        'else if [trip_distance_bucket] = "5-10 miles" then 5 '
        'else 6, Int64.Type)'
    )
    pax_vi_expr = (
        'Table.AddColumn({prev}, "pax_vi", each '
        'if [passenger_group_name] = "1 Hành khách (Solo)" then "1 khách (Đi lẻ)" '
        'else if [passenger_group_name] = "Nhóm 2–4 Hành khách" then "Nhóm 2–4 khách" '
        'else if [passenger_group_name] = "Nhóm 5–6 Hành khách" then "Nhóm 5–6 khách" '
        'else if [passenger_group_name] = "Ghi nhận 0 Hành khách" then "0 khách" '
        'else if [passenger_group_name] = "Khuyết thông tin (NULL)" then "Khuyết thông tin" '
        'else "Ngoài chuẩn (>6)", type text)'
    )
    pax_ord_expr = (
        'Table.AddColumn({prev}, "pax_order", each '
        'if [passenger_group_name] = "1 Hành khách (Solo)" then 1 '
        'else if [passenger_group_name] = "Nhóm 2–4 Hành khách" then 2 '
        'else if [passenger_group_name] = "Nhóm 5–6 Hành khách" then 3 '
        'else if [passenger_group_name] = "Ghi nhận 0 Hành khách" then 4 '
        'else if [passenger_group_name] = "Khuyết thông tin (NULL)" then 5 '
        'else 6, Int64.Type)'
    )
    t_cube_rate = {
        "name": "cube_passenger_rate",
        "columns": [
            col_spec("date_level", "string", hidden=True),
            col_spec("Năm", "int64", source_col="year", hidden=True),
            col_spec("Tháng", "int64", source_col="month", hidden=True),
            col_spec("year_month_key", "int64", hidden=True),
            col_spec("Quận", "string", source_col="borough_vi", hidden=True),
            col_spec("pax_order", "int64", hidden=True),
            col_spec("Nhóm hành khách", "string", source_col="pax_vi", sort_by="pax_order"),
            col_spec("Biểu giá cước", "string", source_col="rate_vi"),
            col_spec("dist_order", "int64", hidden=True),
            col_spec("Phân mức cự ly", "string", source_col="dist_vi", sort_by="dist_order"),
            col_spec("grouping_id", "int64", hidden=True),
            col_spec("trip_count", "int64", summarize="sum", hidden=True),
            col_spec("tip_eligible_trips", "int64", summarize="sum", hidden=True),
            col_spec("tip_eligible_tip_sum", "double", summarize="sum", hidden=True),
            col_spec("tip_eligible_fare_sum", "double", summarize="sum", hidden=True),
            col_spec("tip_pct_sum", "double", summarize="sum", hidden=True),
            col_spec("speed_eligible_trips", "int64", summarize="sum", hidden=True),
            col_spec("speed_eligible_distance_sum", "double", summarize="sum", hidden=True),
            col_spec("speed_eligible_duration_sec_sum", "double", summarize="sum", hidden=True),
            col_spec("speed_mph_sum", "double", summarize="sum", hidden=True),
            col_spec("distance_valid_trips", "int64", summarize="sum", hidden=True),
            col_spec("trip_distance_sum", "double", summarize="sum", hidden=True),
            col_spec("clean_distance_trips", "int64", summarize="sum", hidden=True),
            col_spec("clean_distance_sum", "double", summarize="sum", hidden=True),
            col_spec("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_sum", "double", summarize="sum", hidden=True),
        ],
        "partition_m": make_parquet_m(
            "cube_passenger_rate.parquet",
            filter_expr='[date_level] = "Month" and [pickup_borough] <> "ALL" and [passenger_group_name] <> "ALL" and [rate_code_name] <> "ALL" and [trip_distance_bucket] <> "ALL"',
            add_ym_key=True,
            extra_m=[
                ("AddedBoroughVi", _borough_vi_m("pickup_borough", "borough_vi")),
                ("AddedRateVi", rate_vi_expr),
                ("AddedDistVi", dist_vi_expr),
                ("AddedDistOrd", dist_ord_expr),
                ("AddedPaxVi", pax_vi_expr),
                ("AddedPaxOrd", pax_ord_expr),
            ],
        ),
    }

    # --- 10. agg_revenue_daily_borough_vendor (linked to official dim_date[Ngày]!) ---
    t_agg_daily = {
        "name": "agg_revenue_daily_borough_vendor",
        "columns": [
            col_spec("Năm", "int64", source_col="year", hidden=True),
            col_spec("Tháng", "int64", source_col="month", hidden=True),
            col_spec("Ngày", "dateTime", source_col="full_date", fmt="yyyy-MM-dd", hidden=True, underlying_date=True),
            col_spec("Quận", "string", source_col="borough_vi", hidden=True),
            col_spec("Nhà cung cấp", "string", source_col="vendor_abbr", hidden=True),
            col_spec("trip_count", "int64", summarize="sum", hidden=True),
            col_spec("passenger_valid_trips", "int64", summarize="sum", hidden=True),
            col_spec("recorded_passengers", "double", summarize="sum", hidden=True),
            col_spec("missing_passenger_trips", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("gross_total_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("fare_amount_sum", "double", summarize="sum", hidden=True),
        ],
        "partition_m": make_parquet_m(
            "agg_revenue_daily_borough_vendor.parquet",
            extra_m=[("AddedBoroughVi", _borough_vi_m("pickup_borough", "borough_vi"))],
        ),
    }

    # --- 11. agg_revenue_location_vendor_hourly ---
    t_agg_hourly = {
        "name": "agg_revenue_location_vendor_hourly",
        "columns": [
            col_spec("Năm", "int64", source_col="year", hidden=True),
            col_spec("Tháng", "int64", source_col="month", hidden=True),
            col_spec("year_month_key", "int64", hidden=True),
            col_spec("Quận", "string", source_col="borough_vi", hidden=True),
            col_spec("Mã khu vực đón", "int64", source_col="pickup_location_id"),
            col_spec("Khu vực đón", "string", source_col="pickup_zone"),
            col_spec("Nhà cung cấp", "string", source_col="vendor_abbr", hidden=True),
            col_spec("Khung giờ", "string", source_col="tod_vi"),
            col_spec("Giờ trong ngày", "int64", source_col="hour"),
            col_spec("trip_count", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("gross_total_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("fare_amount_sum", "double", summarize="sum", hidden=True),
        ],
        "partition_m": make_parquet_m(
            "agg_revenue_location_vendor_hourly.parquet",
            add_ym_key=True,
            extra_m=[
                ("AddedBoroughVi", _borough_vi_m("pickup_borough", "borough_vi")),
                ("AddedTodVi", _tod_vi_m("time_of_day", "tod_vi")),
            ],
        ),
    }

    # --- 12. agg_routes_monthly (Disambiguates duplicate zone names using #LocationID!) ---
    t_agg_routes = {
        "name": "agg_routes_monthly",
        "columns": [
            col_spec("Năm", "int64", source_col="year", hidden=True),
            col_spec("Tháng", "int64", source_col="month", hidden=True),
            col_spec("year_month_key", "int64", hidden=True),
            col_spec("Mã khu vực đón", "int64", source_col="pickup_location_id", hidden=True),
            col_spec("Quận đón", "string", source_col="pu_borough_vi", hidden=True),
            col_spec("Khu vực đón", "string", source_col="pickup_zone"),
            col_spec("Mã khu vực trả", "int64", source_col="dropoff_location_id", hidden=True),
            col_spec("Quận trả", "string", source_col="do_borough_vi"),
            col_spec("Khu vực trả", "string", source_col="dropoff_zone"),
            col_spec("Tuyến đường (Đón → Trả)", "string", source_col="route_label"),
            col_spec("route_trip_count", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            col_spec("route_total_revenue", "double", summarize="sum", hidden=True),
        ],
        "partition_m": make_parquet_m(
            "agg_routes_monthly.parquet",
            add_ym_key=True,
            extra_m=[
                ("AddedPuBoroVi", _borough_vi_m("pickup_borough", "pu_borough_vi")),
                ("AddedDoBoroVi", _borough_vi_m("dropoff_borough", "do_borough_vi")),
                (
                    "AddedRoute",
                    'Table.AddColumn({prev}, "route_label", each Text.From([pickup_zone]) & " (#" & Text.From([pickup_location_id]) & ") → " & Text.From([dropoff_zone]) & " (#" & Text.From([dropoff_location_id]) & ")", type text)',
                ),
            ],
        ),
    }

    # --- 13. agg_zone_spatial ---
    t_agg_spatial = {
        "name": "agg_zone_spatial",
        "columns": [
            col_spec("Năm", "int64", source_col="year", hidden=True),
            col_spec("Tháng", "int64", source_col="month", hidden=True),
            col_spec("year_month_key", "int64", hidden=True),
            col_spec("Mã khu vực", "int64", source_col="LocationID"),
            col_spec("Quận", "string", source_col="borough_vi", hidden=True),
            col_spec("Khu vực", "string", source_col="Zone"),
            col_spec("Có đa giác bản đồ", "boolean", source_col="HasPolygonGeometry"),
            col_spec("pickup_count", "int64", summarize="sum", hidden=True),
            col_spec("dropoff_count", "int64", summarize="sum", hidden=True),
            col_spec("pickup_revenue", "double", summarize="sum", hidden=True),
            col_spec("Vĩ độ", "double", source_col="centroid_lat", data_cat="Latitude", summarize="average"),
            col_spec("Kinh độ", "double", source_col="centroid_lon", data_cat="Longitude", summarize="average"),
        ],
        "partition_m": make_parquet_m(
            "agg_zone_spatial.parquet",
            filter_expr="[year] >= 2024 and [year] <= 2025",
            add_ym_key=False,
            extra_m=[("AddedBoroughVi", _borough_vi_m("Borough", "borough_vi"))],
        ),
    }

    # --- 14. _PhanRa_T5_T6 (Waterfall Helper) ---
    t_waterfall = {
        "name": "_PhanRa_T5_T6",
        "columns": [
            col_spec("STT", "int64", hidden=True),
            col_spec("Thành phần phân rã", "string", sort_by="STT"),
        ],
        "partition_m": [
            "let",
            '    Source = #table(type table [STT = Int64.Type, #"Thành phần phân rã" = text], {{1, "Doanh thu T5"}, {2, "Lượng chuyến"}, {3, "Giá bình quân"}, {4, "Tương tác"}})',
            "in",
            "    Source",
        ],
    }

    # --- 15-17. ISOLATED Operational Audit Tables (Page 6 Bonus 04/12 — 0 rels to business tables!) ---
    t_etl_batch = {
        "name": "etl_batch_run",
        "doc": "Bảng vận hành cô lập phục vụ Trang 6 (Giám sát ETL & Audit DQ) — không nối vào Star Schema nghiệp vụ.",
        "columns": [
            col_spec("is_current", "int64", hidden=True),
            col_spec("Mã mẻ", "int64", source_col="batch_id"),
            col_spec("Tên mẻ nạp", "string", source_col="batch_name"),
            col_spec("Bước nạp", "string", source_col="stage_name"),
            col_spec("Nguồn dữ liệu", "string", source_col="source_name"),
            col_spec("Tệp nguồn", "string", source_col="source_file"),
            col_spec("SHA-256", "string", source_col="source_file_sha256", hidden=True),
            col_spec("Năm nguồn", "int64", source_col="source_file_year"),
            col_spec("Tháng nguồn", "int64", source_col="source_file_month"),
            col_spec("Kỳ tệp", "string", source_col="file_ym"),
            col_spec("Trạng thái", "string", source_col="status"),
            col_spec("rows_read", "int64", summarize="sum", hidden=True),
            col_spec("rows_loaded_stage", "int64", summarize="sum", hidden=True),
            col_spec("rows_quarantined", "int64", summarize="sum", hidden=True),
            col_spec("total_amount_sum", "double", summarize="sum", hidden=True),
            col_spec("Thời điểm bắt đầu", "dateTime", source_col="started_at", fmt="yyyy-MM-dd HH:mm:ss"),
            col_spec("Thời điểm hoàn tất", "dateTime", source_col="completed_at", fmt="yyyy-MM-dd HH:mm:ss"),
        ],
        "partition_m": make_parquet_m(
            "etl_batch_run.parquet",
            extra_m=[
                (
                    "AddedFileYM",
                    'Table.AddColumn({prev}, "file_ym", each if [source_file_year] <> null and [source_file_month] <> null then Text.From([source_file_year]) & "-" & Text.PadStart(Text.From([source_file_month]), 2, "0") else "Lookup/GIS", type text)',
                )
            ],
        ),
    }

    t_etl_dq_rules = {
        "name": "etl_dq_rules",
        "doc": "Danh mục 10 quy tắc chất lượng dữ liệu động (nhóm R/A/F, Severity 1-5) phục vụ Trang 6.",
        "columns": [
            col_spec("Mã quy tắc", "string", source_col="rule_code"),
            col_spec("Tên kỹ thuật", "string", source_col="rule_name"),
            col_spec("Nhóm quy tắc", "string", source_col="rule_group_vi"),
            col_spec("Mức độ (1–5)", "int64", source_col="severity_level"),
            col_spec("Hành động", "string", source_col="action"),
            col_spec("Ngưỡng", "double", source_col="threshold_value"),
            col_spec("Mô tả quy tắc", "string", source_col="description"),
            col_spec("Đang bật", "boolean", source_col="is_enabled"),
        ],
        "partition_m": make_parquet_m(
            "etl_dq_rules.parquet",
            extra_m=[
                (
                    "AddedGrpVi",
                    'Table.AddColumn({prev}, "rule_group_vi", each if [rule_group] = "R" then "R — Cách ly cứng" else if [rule_group] = "A" then "A — Ngoại lệ vận hành" else "F — Tài chính & Trường thiếu", type text)',
                )
            ],
        ),
    }

    t_etl_audit = {
        "name": "etl_dq_audit_log",
        "doc": "Nhật ký kiểm toán DQ tổng hợp 2 nhánh Reject (Sev 4–5) & Suspect (Sev 1–3) phục vụ Trang 6.",
        "columns": [
            col_spec("audit_id", "int64", hidden=True),
            col_spec("batch_id", "int64", hidden=True),
            col_spec("Tệp nguồn", "string", source_col="source_file"),
            col_spec("Năm nguồn", "int64", source_col="source_file_year"),
            col_spec("Tháng nguồn", "int64", source_col="source_file_month"),
            col_spec("Kỳ tệp", "string", source_col="file_ym"),
            col_spec("Mã quy tắc", "string", source_col="rule_code"),
            col_spec("Tên quy tắc", "string", source_col="rule_name"),
            col_spec("Nhóm", "string", source_col="rule_group"),
            col_spec("Severity", "int64", source_col="severity_level"),
            col_spec("Mức độ nghiêm trọng", "string", source_col="sev_label", sort_by="Severity"),
            col_spec("Hành động", "string", source_col="action"),
            col_spec("Mô tả", "string", source_col="rule_description"),
            col_spec("affected_rows", "int64", summarize="sum", hidden=True),
            col_spec("total_rows_in_batch", "int64", summarize="sum", hidden=True),
            col_spec("affected_pct", "double", summarize="average", hidden=True),
        ],
        "partition_m": make_parquet_m(
            "etl_dq_audit_log.parquet",
            extra_m=[
                (
                    "AddedFileYM",
                    'Table.AddColumn({prev}, "file_ym", each Text.From([source_file_year]) & "-" & Text.PadStart(Text.From([source_file_month]), 2, "0"), type text)',
                ),
                (
                    "AddedSevLbl",
                    'Table.AddColumn({prev}, "sev_label", each "Mức " & Text.From([severity_level]) & " (" & [action] & ")", type text)',
                ),
            ],
        ),
    }

    # --- 18-19. ISOLATED Grounded AI & Predictive ML Tables (Page 1 LOOKUPVALUE + Page 7 — 0 rels!) ---
    t_ai_summary = {
        "name": "ai_executive_summary",
        "doc": "Bảng tóm tắt điều hành AI có grounding (18 lát cắt Năm x Quận từ Gemini / Offline) — cô lập 0 quan hệ, đọc qua DAX LOOKUPVALUE.",
        "columns": [
            col_spec("summary_key", "string", hidden=True),
            col_spec("Năm lát cắt", "string", source_col="year_filter"),
            col_spec("Quận lát cắt", "string", source_col="borough_filter"),
            col_spec("trip_count", "int64", summarize="sum", hidden=True),
            col_spec("net_revenue_usd", "double", summarize="sum", hidden=True),
            col_spec("rpt_usd", "double", summarize="average", hidden=True),
            col_spec("cbd_fee_usd", "double", summarize="sum", hidden=True),
            col_spec("missing_pax_pct", "double", summarize="average", hidden=True),
            col_spec("weighted_tip_pct", "double", summarize="average", hidden=True),
            col_spec("weighted_speed_mph", "double", summarize="average", hidden=True),
            col_spec("Nhận định AI (Grounded)", "string", source_col="ai_summary"),
            col_spec("Chế độ sinh AI", "string", source_col="source_mode"),
            col_spec("Mô hình AI", "string", source_col="model_name"),
            col_spec("Thời điểm sinh", "string", source_col="generated_at"),
        ],
        "partition_m": make_parquet_m("ai_executive_summary.parquet"),
    }

    t_ai_forecast = {
        "name": "ai_daily_forecast_anomaly",
        "doc": "Bảng dự báo 30 ngày đầu 2026 (Ridge mùa vụ + lag AR) và ngày bất thường (IsolationForest + Z-score) — cô lập phục vụ Trang 7.",
        "columns": [
            col_spec("Ngày", "dateTime", source_col="full_date", fmt="yyyy-MM-dd", underlying_date=True),
            col_spec("Quận dự báo", "string", source_col="borough"),
            col_spec("Loại bản ghi", "string", source_col="record_type"),
            col_spec("actual_revenue_usd", "double", summarize="sum", hidden=True),
            col_spec("forecast_revenue_usd", "double", summarize="sum", hidden=True),
            col_spec("forecast_rev_lower_usd", "double", summarize="sum", hidden=True),
            col_spec("forecast_rev_upper_usd", "double", summarize="sum", hidden=True),
            col_spec("actual_trips", "int64", summarize="sum", hidden=True),
            col_spec("forecast_trips", "int64", summarize="sum", hidden=True),
            col_spec("Ngày bất thường", "boolean", source_col="is_anomaly"),
            col_spec("Chỉ số Z-score", "double", source_col="anomaly_z_score", fmt="+0.00;-0.00;0.00"),
            col_spec("Nguyên nhân bất thường", "string", source_col="anomaly_reason"),
            col_spec("q4_rev_mape_pct", "double", summarize="average", hidden=True),
            col_spec("q4_rev_wmape_pct", "double", summarize="average", hidden=True),
            col_spec("q4_trips_mape_pct", "double", summarize="average", hidden=True),
        ],
        "partition_m": make_parquet_m("ai_daily_forecast_anomaly.parquet"),
    }

    # --- 20. _Measures (Explicit Vietnamese DAX Library across 6 Display Folders) ---
    measures = [
        # 01. Core KPIs
        meas_spec("Số chuyến", "SUM(cube_trip_revenue[trip_count])", "#,0", "01. Chỉ tiêu chính", "Tổng số chuyến hợp lệ sau cách ly & khử trùng"),
        meas_spec("Doanh thu thực (USD)", "SUM(cube_trip_revenue[total_amount_sum])", "$#,0.00", "01. Chỉ tiêu chính", "Tổng doanh thu Net (bao gồm điều chỉnh âm để đối soát)"),
        meas_spec("Doanh thu quận (USD)", "SUM(cube_trip_revenue[total_amount_sum])", "$#,0", "01. Chỉ tiêu chính", "Tổng doanh thu Net làm tròn USD cho ma trận Quận × Tháng"),
        meas_spec("Doanh thu gộp (USD)", "SUM(cube_trip_revenue[gross_total_amount_sum])", "$#,0.00", "01. Chỉ tiêu chính", "Tổng doanh thu Gross (total_amount > 0)"),
        meas_spec("Lượt hành khách", "SUM(cube_trip_revenue[recorded_passengers])", "#,0", "01. Chỉ tiêu chính", "Tổng hành khách ghi nhận (không tự điền cho các dòng NULL)"),
        meas_spec("Chuyến thiếu số khách", "SUM(cube_trip_revenue[missing_passenger_trips])", "#,0", "01. Chỉ tiêu chính", "Số chuyến có passenger_count IS NULL (chủ yếu Flex Fare = 0)"),
        meas_spec("Tỷ lệ khuyết hành khách", "DIVIDE([Chuyến thiếu số khách], [Số chuyến], 0)", "0.00%", "01. Chỉ tiêu chính", "Tỷ lệ chuyến khuyết passenger_count trên tổng số chuyến"),
        meas_spec("Doanh thu BQ/chuyến", "DIVIDE([Doanh thu thực (USD)], SUM(cube_trip_revenue[total_amount_nonnull_trips]), BLANK())", "$#,0.00", "01. Chỉ tiêu chính", "Doanh thu bình quân mỗi chuyến (RPT)"),
        meas_spec("Tỷ trọng thanh toán", "DIVIDE([Số chuyến], CALCULATE([Số chuyến], REMOVEFILTERS(cube_trip_revenue[Hình thức thanh toán])), 0)", "0.00%", "01. Chỉ tiêu chính"),
        meas_spec(
            "Tóm tắt vận hành động",
            '''VAR _yr = IF(ISFILTERED(dim_year_month[Năm]), CONCATENATEX(VALUES(dim_year_month[Năm]), dim_year_month[Năm], ", "), "2024–2025")
VAR _boro = IF(ISFILTERED(dim_borough[Quận]), CONCATENATEX(VALUES(dim_borough[Quận]), dim_borough[Quận], ", "), "Toàn NYC")
VAR _trips = [Số chuyến]
VAR _rev = [Doanh thu thực (USD)]
VAR _rpt = [Doanh thu BQ/chuyến]
VAR _miss = [Tỷ lệ khuyết hành khách]
RETURN
    "Phạm vi [" & _yr & " · " & _boro & "]: "
    & FORMAT(_trips / 1000000, "#,0.00") & " triệu chuyến · Doanh thu thực $"
    & FORMAT(_rev / 1000000, "#,0.0") & "M · RPT $"
    & FORMAT(_rpt, "0.00") & "/chuyến · Khuyết số khách "
    & FORMAT(_miss, "0.00%") & " (chuột phải vào Quận hoặc Tháng để Drill-through phân tích sâu)."''',
            "@",
            "01. Chỉ tiêu chính",
            "Nhận định điều hành động tự cập nhật theo Slicer trên Trang 1 (Bonus Tuần 10)",
        ),
        # 02. Spatial & Temporal
        meas_spec(
            "Lượt theo giờ",
            '''VAR _role = SELECTEDVALUE(dim_role[Vai trò], "Đón khách")
RETURN CALCULATE(
    SUM(cube_pickup_dropoff_time[event_count]),
    dim_role[Vai trò] = _role,
    KEEPFILTERS(NOT ISBLANK(cube_pickup_dropoff_time[Giờ trong ngày])),
    KEEPFILTERS(cube_pickup_dropoff_time[Khung giờ] <> "ALL"),
    KEEPFILTERS(cube_pickup_dropoff_time[Loại ngày] <> "ALL")
)''',
            "#,0",
            "02. Không gian & Thời gian",
        ),
        meas_spec(
            "Lượt đón & trả",
            '''VAR _role = SELECTEDVALUE(dim_role[Vai trò], "Đón khách")
RETURN CALCULATE(
    SUM(cube_pickup_dropoff_time[event_count]),
    dim_role[Vai trò] = _role,
    KEEPFILTERS(NOT ISBLANK(cube_pickup_dropoff_time[day_of_week_iso])),
    KEEPFILTERS(cube_pickup_dropoff_time[Khung giờ] <> "ALL"),
    ISBLANK(cube_pickup_dropoff_time[Giờ trong ngày])
)''',
            "#,0",
            "02. Không gian & Thời gian",
        ),
        meas_spec("Doanh thu theo ngày", "SUM(agg_revenue_daily_borough_vendor[total_amount_sum])", "$#,0.00", "02. Không gian & Thời gian"),
        meas_spec(
            "Doanh thu YTD (Ngày)",
            "TOTALYTD([Doanh thu theo ngày], dim_date[Ngày])",
            "$#,0.00",
            "02. Không gian & Thời gian",
            "Doanh thu lũy kế từ đầu năm đến ngày đang xét (Time Intelligence chuẩn trên bảng dim_date Mark as Date Table)",
        ),
        meas_spec(
            "Doanh thu SPLY (Ngày)",
            "CALCULATE([Doanh thu theo ngày], SAMEPERIODLASTYEAR(dim_date[Ngày]))",
            "$#,0.00",
            "02. Không gian & Thời gian",
            "Doanh thu cùng kỳ năm trước theo ngày (Time Intelligence SAMEPERIODLASTYEAR trên dim_date[Ngày])",
        ),
        meas_spec(
            "Tăng trưởng YoY theo ngày (%)",
            "VAR _sply = [Doanh thu SPLY (Ngày)]\nRETURN IF(ISBLANK(_sply), BLANK(), DIVIDE([Doanh thu theo ngày] - _sply, _sply))",
            "+0.00%;-0.00%;0.00%",
            "02. Không gian & Thời gian",
            "Tỷ lệ tăng trưởng doanh thu ngày so với cùng kỳ năm trước dùng SAMEPERIODLASTYEAR(dim_date[Ngày])",
        ),
        meas_spec("Số chuyến theo ngày", "SUM(agg_revenue_daily_borough_vendor[trip_count])", "#,0", "02. Không gian & Thời gian"),
        meas_spec("Hành khách theo ngày", "SUM(agg_revenue_daily_borough_vendor[recorded_passengers])", "#,0", "02. Không gian & Thời gian", "Tổng hành khách ghi nhận theo từng Ngày (BR-01 Ngày -> Tháng -> Năm)"),
        meas_spec("Doanh thu theo giờ", "SUM(agg_revenue_location_vendor_hourly[total_amount_sum])", "$#,0.00", "02. Không gian & Thời gian"),
        meas_spec("Số chuyến theo giờ", "SUM(agg_revenue_location_vendor_hourly[trip_count])", "#,0", "02. Không gian & Thời gian"),
        meas_spec("DT bình quân theo giờ", "DIVIDE([Doanh thu theo giờ], SUM(agg_revenue_location_vendor_hourly[total_amount_nonnull_trips]), BLANK())", "$#,0.00", "02. Không gian & Thời gian"),
        meas_spec("Lượt đón khu vực", "SUM(agg_zone_spatial[pickup_count])", "#,0", "02. Không gian & Thời gian"),
        meas_spec("Lượt trả khu vực", "SUM(agg_zone_spatial[dropoff_count])", "#,0", "02. Không gian & Thời gian"),
        meas_spec(
            "Lượt khu vực (Đón/Trả)",
            'IF(SELECTEDVALUE(dim_role[Vai trò], "Đón khách") = "Trả khách", [Lượt trả khu vực], [Lượt đón khu vực])',
            "#,0",
            "02. Không gian & Thời gian",
            "Tự động chuyển đổi Lượt đón / Lượt trả trên Bản đồ GIS theo Slicer Vai trò",
        ),
        meas_spec("Doanh thu khu vực", "SUM(agg_zone_spatial[pickup_revenue])", "$#,0.00", "02. Không gian & Thời gian"),
        meas_spec("Lượt đón ngoài bản đồ", "CALCULATE([Lượt đón khu vực], agg_zone_spatial[Có đa giác bản đồ] = FALSE())", "#,0", "02. Không gian & Thời gian"),
        meas_spec(
            "Ngoài bản đồ (Đón/Trả)",
            'CALCULATE([Lượt khu vực (Đón/Trả)], agg_zone_spatial[Có đa giác bản đồ] = FALSE())',
            "#,0",
            "02. Không gian & Thời gian",
            "Lượt đón hoặc trả thuộc mã 264/265 không có hình học đa giác (tự đổi theo Slicer Vai trò)",
        ),
        # 03. Routes & Segments (FIXED Weighted Tip %, Weighted Speed, Clean Distance, Top-N Rank!)
        meas_spec("Lượt di chuyển", "SUM(agg_routes_monthly[route_trip_count])", "#,0", "03. Tuyến & Dịch vụ"),
        meas_spec("Doanh thu tuyến", "SUM(agg_routes_monthly[route_total_revenue])", "$#,0.00", "03. Tuyến & Dịch vụ"),
        meas_spec("Bình quân/chuyến", "DIVIDE([Doanh thu tuyến], SUM(agg_routes_monthly[total_amount_nonnull_trips]), BLANK())", "$#,0.00", "03. Tuyến & Dịch vụ"),
        meas_spec(
            "Hạng tuyến (DENSE)",
            '''VAR _cur = [Lượt di chuyển]
RETURN IF(
    ISINSCOPE(agg_routes_monthly[Tuyến đường (Đón → Trả)]) && NOT ISBLANK(_cur),
    RANKX(
        ALLSELECTED(agg_routes_monthly[Tuyến đường (Đón → Trả)]),
        [Lượt di chuyển],
        _cur,
        DESC,
        DENSE
    )
)''',
            "#,0",
            "03. Tuyến & Dịch vụ",
            "Xếp hạng DENSE_RANK động theo ngữ cảnh Slicer (BR-06 / Basic 7)",
        ),
        meas_spec(
            "Hạng (Top 15)",
            "VAR _r = [Hạng tuyến (DENSE)]\nRETURN IF(NOT ISBLANK(_r) && _r <= 15, _r, BLANK())",
            "#,0",
            "03. Tuyến & Dịch vụ",
            "Chỉ hiển thị hạng 1..15 (ẩn các tuyến > 15 trên bảng Top 15 động)",
        ),
        meas_spec(
            "Lượt di chuyển (Top 15)",
            '''IF(
    ISINSCOPE(agg_routes_monthly[Tuyến đường (Đón → Trả)]),
    IF([Hạng tuyến (DENSE)] <= 15, [Lượt di chuyển], BLANK()),
    SUMX(
        TOPN(15, ALLSELECTED(agg_routes_monthly[Tuyến đường (Đón → Trả)]), [Lượt di chuyển], DESC),
        [Lượt di chuyển]
    )
)''',
            "#,0",
            "03. Tuyến & Dịch vụ",
            "Số chuyến trên Top 15 tuyến phổ biến nhất theo ngữ cảnh bộ lọc (BR-06)",
        ),
        meas_spec(
            "Doanh thu tuyến (Top 15)",
            '''IF(
    ISINSCOPE(agg_routes_monthly[Tuyến đường (Đón → Trả)]),
    IF([Hạng tuyến (DENSE)] <= 15, [Doanh thu tuyến], BLANK()),
    SUMX(
        TOPN(15, ALLSELECTED(agg_routes_monthly[Tuyến đường (Đón → Trả)]), [Lượt di chuyển], DESC),
        [Doanh thu tuyến]
    )
)''',
            "$#,0.00",
            "03. Tuyến & Dịch vụ",
            "Doanh thu của Top 15 tuyến phổ biến nhất theo ngữ cảnh bộ lọc (BR-06)",
        ),
        meas_spec(
            "Bình quân/chuyến (Top 15)",
            "IF(ISINSCOPE(agg_routes_monthly[Tuyến đường (Đón → Trả)]), IF([Hạng tuyến (DENSE)] <= 15, [Bình quân/chuyến], BLANK()), DIVIDE([Doanh thu tuyến (Top 15)], [Lượt di chuyển (Top 15)], BLANK()))",
            "$#,0.00",
            "03. Tuyến & Dịch vụ",
            "Doanh thu bình quân mỗi chuyến trên Top 15 tuyến phổ biến nhất",
        ),
        meas_spec("Sản lượng chuyến", "SUM(cube_passenger_rate[trip_count])", "#,0", "03. Tuyến & Dịch vụ"),
        meas_spec("Chuyến tính Tip", "SUM(cube_passenger_rate[tip_eligible_trips])", "#,0", "03. Tuyến & Dịch vụ"),
        meas_spec(
            "Tip TB (Thẻ)",
            "DIVIDE(SUM(cube_passenger_rate[tip_eligible_tip_sum]), SUM(cube_passenger_rate[tip_eligible_fare_sum]), BLANK())",
            "0.00%",
            "03. Tuyến & Dịch vụ",
            "Tỷ lệ Tip gia quyền chuẩn = SUM(tip_amount)/SUM(fare_amount) trên giao dịch thẻ hợp lệ (chống nổ outlier fare=$0.01)",
        ),
        meas_spec("Chuyến tính Tốc độ", "SUM(cube_passenger_rate[speed_eligible_trips])", "#,0", "03. Tuyến & Dịch vụ"),
        meas_spec(
            "Tốc độ TB (mph)",
            "DIVIDE(SUM(cube_passenger_rate[speed_eligible_distance_sum]), SUM(cube_passenger_rate[speed_eligible_duration_sec_sum]) / 3600.0, BLANK())",
            "0.00",
            "03. Tuyến & Dịch vụ",
            "Tốc độ bình quân gia quyền theo thời gian = SUM(distance)/SUM(hours) trên chuyến sạch <=80 mph",
        ),
        meas_spec(
            "Cự ly TB sạch (dặm)",
            "DIVIDE(SUM(cube_passenger_rate[clean_distance_sum]), SUM(cube_passenger_rate[clean_distance_trips]), BLANK())",
            "0.00",
            "03. Tuyến & Dịch vụ",
            "Quãng đường bình quân sạch (lọc bỏ ngoại lệ GPS >80 mph / <=0)",
        ),
        # 04. Root-Cause AR-02, AR-03, AR-04
        meas_spec(
            "Doanh thu Tháng 5",
            "VAR _yr = MAX(dim_year_month[Năm])\nRETURN CALCULATE([Doanh thu thực (USD)], REMOVEFILTERS(dim_year_month), dim_year_month[Năm] = _yr, dim_year_month[Tháng] = 5)",
            "$#,0.00",
            "04. Phân tích chuyên sâu",
            "Doanh thu Tháng 5 của năm đang chọn (mặc định năm gần nhất 2025 để không cộng gộp 2 năm)",
        ),
        meas_spec(
            "Doanh thu Tháng 6",
            "VAR _yr = MAX(dim_year_month[Năm])\nRETURN CALCULATE([Doanh thu thực (USD)], REMOVEFILTERS(dim_year_month), dim_year_month[Năm] = _yr, dim_year_month[Tháng] = 6)",
            "$#,0.00",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec(
            "Số chuyến Tháng 5",
            "VAR _yr = MAX(dim_year_month[Năm])\nRETURN CALCULATE([Số chuyến], REMOVEFILTERS(dim_year_month), dim_year_month[Năm] = _yr, dim_year_month[Tháng] = 5)",
            "#,0",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec(
            "Số chuyến Tháng 6",
            "VAR _yr = MAX(dim_year_month[Năm])\nRETURN CALCULATE([Số chuyến], REMOVEFILTERS(dim_year_month), dim_year_month[Năm] = _yr, dim_year_month[Tháng] = 6)",
            "#,0",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec("Mức chênh lệch (T6 − T5)", "[Doanh thu Tháng 6] - [Doanh thu Tháng 5]", "$+#,0.00;-$#,0.00;$0.00", "04. Phân tích chuyên sâu"),
        meas_spec(
            "Tác động từ lượng chuyến",
            "VAR _q5 = [Số chuyến Tháng 5]\nVAR _q6 = [Số chuyến Tháng 6]\nVAR _p5 = DIVIDE([Doanh thu Tháng 5], _q5)\nRETURN (_q6 - _q5) * _p5",
            "$+#,0.00;-$#,0.00;$0.00",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec(
            "Tác động từ giá bình quân",
            "VAR _q5 = [Số chuyến Tháng 5]\nVAR _p5 = DIVIDE([Doanh thu Tháng 5], _q5)\nVAR _p6 = DIVIDE([Doanh thu Tháng 6], [Số chuyến Tháng 6])\nRETURN _q5 * (_p6 - _p5)",
            "$+#,0.00;-$#,0.00;$0.00",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec(
            "Tác động tương tác",
            "VAR _q5 = [Số chuyến Tháng 5]\nVAR _q6 = [Số chuyến Tháng 6]\nVAR _p5 = DIVIDE([Doanh thu Tháng 5], _q5)\nVAR _p6 = DIVIDE([Doanh thu Tháng 6], _q6)\nRETURN (_q6 - _q5) * (_p6 - _p5)",
            "$+#,0.00;-$#,0.00;$0.00",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec("Cước cơ bản", "DIVIDE(SUM(cube_trip_revenue[fare_amount_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        meas_spec("Tiền tip", "DIVIDE(SUM(cube_trip_revenue[tip_amount_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        meas_spec("Phụ phí tắc nghẽn NY", "DIVIDE(SUM(cube_trip_revenue[congestion_surcharge_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        meas_spec("Phí CBD mới (2025)", "DIVIDE(SUM(cube_trip_revenue[cbd_congestion_fee_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        meas_spec("Phí cầu đường", "DIVIDE(SUM(cube_trip_revenue[tolls_amount_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        meas_spec("Phụ phí khác", "[Doanh thu BQ/chuyến] - [Cước cơ bản] - [Tiền tip] - [Phụ phí tắc nghẽn NY] - [Phí CBD mới (2025)] - [Phí cầu đường]", "$#,0.00", "04. Phân tích chuyên sâu"),
        meas_spec(
            "Giá trị phân rã (T5 → T6)",
            "SWITCH(\n    SELECTEDVALUE(_PhanRa_T5_T6[STT]),\n    1, [Doanh thu Tháng 5],\n    2, [Tác động từ lượng chuyến],\n    3, [Tác động từ giá bình quân],\n    4, [Tác động tương tác]\n)",
            "$#,0.00",
            "04. Phân tích chuyên sâu",
        ),
        # AR-04 Numeric + Label MoM/YoY
        meas_spec(
            "Chuyến tháng trước",
            "VAR _yr = SELECTEDVALUE(dim_year_month[Năm])\nVAR _mo = SELECTEDVALUE(dim_year_month[Tháng])\nVAR _prevKey = IF(_mo = 1, (_yr - 1) * 100 + 12, _yr * 100 + (_mo - 1))\nRETURN IF(ISBLANK(_yr) || ISBLANK(_mo) || (_yr = 2024 && _mo = 1), BLANK(), CALCULATE([Số chuyến], REMOVEFILTERS(dim_year_month), dim_year_month[year_month_key] = _prevKey))",
            "#,0",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec("Chuyến MoM (%)", "VAR _prev = [Chuyến tháng trước]\nRETURN IF(ISBLANK(_prev), BLANK(), DIVIDE([Số chuyến] - _prev, _prev))", "+0.00%;-0.00%;0.00%", "04. Phân tích chuyên sâu"),
        meas_spec("Chuyến MoM", 'VAR _val = [Chuyến MoM (%)]\nRETURN IF(ISBLANK(_val), "Chưa có dữ liệu", FORMAT(_val, "+0.00%;-0.00%;0.00%"))', "@", "04. Phân tích chuyên sâu"),
        meas_spec(
            "Chuyến cùng kỳ năm trước",
            "VAR _yr = SELECTEDVALUE(dim_year_month[Năm])\nVAR _mo = SELECTEDVALUE(dim_year_month[Tháng])\nVAR _prevKey = (_yr - 1) * 100 + _mo\nRETURN IF(ISBLANK(_yr) || ISBLANK(_mo) || _yr = 2024, BLANK(), CALCULATE([Số chuyến], REMOVEFILTERS(dim_year_month), dim_year_month[year_month_key] = _prevKey))",
            "#,0",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec("Chuyến YoY (%)", "VAR _prev = [Chuyến cùng kỳ năm trước]\nRETURN IF(ISBLANK(_prev), BLANK(), DIVIDE([Số chuyến] - _prev, _prev))", "+0.00%;-0.00%;0.00%", "04. Phân tích chuyên sâu"),
        meas_spec("Chuyến YoY", 'VAR _val = [Chuyến YoY (%)]\nRETURN IF(ISBLANK(_val), "Chưa có dữ liệu", FORMAT(_val, "+0.00%;-0.00%;0.00%"))', "@", "04. Phân tích chuyên sâu"),
        meas_spec(
            "Doanh thu tháng trước",
            "VAR _yr = SELECTEDVALUE(dim_year_month[Năm])\nVAR _mo = SELECTEDVALUE(dim_year_month[Tháng])\nVAR _prevKey = IF(_mo = 1, (_yr - 1) * 100 + 12, _yr * 100 + (_mo - 1))\nRETURN IF(ISBLANK(_yr) || ISBLANK(_mo) || (_yr = 2024 && _mo = 1), BLANK(), CALCULATE([Doanh thu thực (USD)], REMOVEFILTERS(dim_year_month), dim_year_month[year_month_key] = _prevKey))",
            "$#,0.00",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec("Doanh thu MoM (%)", "VAR _prev = [Doanh thu tháng trước]\nRETURN IF(ISBLANK(_prev), BLANK(), DIVIDE([Doanh thu thực (USD)] - _prev, _prev))", "+0.00%;-0.00%;0.00%", "04. Phân tích chuyên sâu"),
        meas_spec("Doanh thu MoM", 'VAR _val = [Doanh thu MoM (%)]\nRETURN IF(ISBLANK(_val), "Chưa có dữ liệu", FORMAT(_val, "+0.00%;-0.00%;0.00%"))', "@", "04. Phân tích chuyên sâu"),
        meas_spec(
            "Doanh thu cùng kỳ năm trước",
            "VAR _yr = SELECTEDVALUE(dim_year_month[Năm])\nVAR _mo = SELECTEDVALUE(dim_year_month[Tháng])\nVAR _prevKey = (_yr - 1) * 100 + _mo\nRETURN IF(ISBLANK(_yr) || ISBLANK(_mo) || _yr = 2024, BLANK(), CALCULATE([Doanh thu thực (USD)], REMOVEFILTERS(dim_year_month), dim_year_month[year_month_key] = _prevKey))",
            "$#,0.00",
            "04. Phân tích chuyên sâu",
        ),
        meas_spec("Doanh thu YoY (%)", "VAR _prev = [Doanh thu cùng kỳ năm trước]\nRETURN IF(ISBLANK(_prev), BLANK(), DIVIDE([Doanh thu thực (USD)] - _prev, _prev))", "+0.00%;-0.00%;0.00%", "04. Phân tích chuyên sâu"),
        meas_spec("Doanh thu YoY", 'VAR _val = [Doanh thu YoY (%)]\nRETURN IF(ISBLANK(_val), "Chưa có dữ liệu", FORMAT(_val, "+0.00%;-0.00%;0.00%"))', "@", "04. Phân tích chuyên sâu"),
        meas_spec(
            "Diễn giải động (T5→T6 & CBD)",
            '''VAR _yr = MAX(dim_year_month[Năm])
VAR _boro = IF(ISFILTERED(dim_borough[Quận]), CONCATENATEX(VALUES(dim_borough[Quận]), dim_borough[Quận], ", "), "Toàn NYC")
VAR _dRev = [Mức chênh lệch (T6 − T5)]
VAR _dPct = DIVIDE(_dRev, [Doanh thu Tháng 5], 0)
VAR _vol = [Tác động từ lượng chuyến]
VAR _prc = [Tác động từ giá bình quân]
VAR _cbd = CALCULATE([Phí CBD mới (2025)], REMOVEFILTERS(dim_year_month), dim_year_month[Năm] = 2025)
VAR _rpt24 = CALCULATE([Doanh thu BQ/chuyến], REMOVEFILTERS(dim_year_month), dim_year_month[Năm] = 2024)
VAR _rpt25 = CALCULATE([Doanh thu BQ/chuyến], REMOVEFILTERS(dim_year_month), dim_year_month[Năm] = 2025)
RETURN
    "Khu vực: " & _boro & " · Năm phân rã T5→T6: " & _yr & UNICHAR(10)
    & "• Biến động T5 → T6 (" & _yr & "): " & FORMAT(_dRev / 1000000, "+$#,0.00;-$#,0.00;$0.00") & "M (" & FORMAT(_dPct, "+0.00%;-0.00%;0.00%")
    & ") = Lượng chuyến " & FORMAT(_vol / 1000000, "+$#,0.00;-$#,0.00;$0.00") & "M + Giá/chuyến " & FORMAT(_prc / 1000000, "+$#,0.00;-$#,0.00;$0.00") & "M + Tương tác " & FORMAT([Tác động tương tác] / 1000000, "+$#,0.00;-$#,0.00;$0.00") & "M (lưu ý T5 có 31 ngày vs T6 có 30 ngày)." & UNICHAR(10)
    & "• Động lực RPT 2024 → 2025: Phí CBD mới đóng góp +$" & FORMAT(_cbd, "0.00") & "/chuyến năm 2025; RPT chung chuyển từ $"
    & FORMAT(_rpt24, "0.00") & " → $" & FORMAT(_rpt25, "0.00") & " do tỷ trọng Cước linh hoạt (Flex Fare) tăng mạnh làm pha loãng cơ cấu."''',
            "@",
            "04. Phân tích chuyên sâu",
            "Khung diễn giải tự động theo ngữ cảnh Slicer / Drill-through trên Trang 4",
        ),
        # 05. Isolated Operational ETL & DQ Audit (Page 6 Bonus 04/12)
        meas_spec("Tổng mẻ nạp thành công", 'CALCULATE(COUNTROWS(etl_batch_run), etl_batch_run[Trạng thái] = "SUCCESS", etl_batch_run[Bước nạp] = "stage_trips", etl_batch_run[is_current] = 1)', "#,0", "05. Giám sát ETL & Audit DQ"),
        meas_spec("Tổng dòng đọc thô (ETL)", 'CALCULATE(SUM(etl_batch_run[rows_read]), etl_batch_run[Trạng thái] = "SUCCESS", etl_batch_run[Bước nạp] = "stage_trips", etl_batch_run[is_current] = 1)', "#,0", "05. Giám sát ETL & Audit DQ"),
        meas_spec("Tổng dòng nạp sạch", 'CALCULATE(SUM(etl_batch_run[rows_loaded_stage]), etl_batch_run[Trạng thái] = "SUCCESS", etl_batch_run[Bước nạp] = "stage_trips", etl_batch_run[is_current] = 1)', "#,0", "05. Giám sát ETL & Audit DQ"),
        meas_spec("Dòng cách ly (Reject Sev 4–5)", 'CALCULATE(SUM(etl_dq_audit_log[affected_rows]), etl_dq_audit_log[Hành động] = "REJECT")', "#,0", "05. Giám sát ETL & Audit DQ"),
        meas_spec("Lượt nghi ngờ (Suspect Sev 1–3)", 'CALCULATE(SUM(etl_dq_audit_log[affected_rows]), etl_dq_audit_log[Hành động] = "SUSPECT")', "#,0", "05. Giám sát ETL & Audit DQ"),
        meas_spec("Lượt vi phạm Audit", "SUM(etl_dq_audit_log[affected_rows])", "#,0", "05. Giám sát ETL & Audit DQ"),
        meas_spec("Tỷ lệ dữ liệu sạch (%)", "DIVIDE([Tổng dòng nạp sạch], [Tổng dòng đọc thô (ETL)], 0)", "0.0000%", "05. Giám sát ETL & Audit DQ"),
        meas_spec("Số quy tắc DQ đang bật", "CALCULATE(COUNTROWS(etl_dq_rules), etl_dq_rules[Đang bật] = TRUE())", "#,0", "05. Giám sát ETL & Audit DQ"),
        meas_spec("Dòng đọc mẻ", "SUM(etl_batch_run[rows_read])", "#,0", "05. Giám sát ETL & Audit DQ", "Số dòng đọc thô của từng mẻ nạp (dùng trên bảng chi tiết etl.batch_run)"),
        meas_spec("Dòng nạp sạch mẻ", "SUM(etl_batch_run[rows_loaded_stage])", "#,0", "05. Giám sát ETL & Audit DQ", "Số dòng nạp sạch vào Staging của từng mẻ nạp"),
        meas_spec("Dòng cách ly mẻ", "SUM(etl_batch_run[rows_quarantined])", "#,0", "05. Giám sát ETL & Audit DQ", "Số dòng bị cách ly (Quarantine) của từng mẻ nạp"),
        # 06. Grounded AI Summaries & Predictive ML Forecast (Page 1 LOOKUPVALUE + Page 7)
        meas_spec(
            "Tóm tắt điều hành AI (Gemini)",
            '''VAR _yr = IF(ISFILTERED(dim_year_month[Năm]), IF(HASONEVALUE(dim_year_month[Năm]), FORMAT(SELECTEDVALUE(dim_year_month[Năm]), "0"), "MULTI"), "ALL")
VAR _bo = IF(ISFILTERED(dim_borough[Quận]), IF(HASONEVALUE(dim_borough[Quận]), SELECTEDVALUE(dim_borough[Quận]), "MULTI"), "Toàn NYC")
VAR _extra = ISFILTERED(dim_year_month[Tên tháng]) || ISFILTERED(dim_vendor[Nhà cung cấp]) || ISFILTERED(cube_trip_revenue[Hình thức thanh toán])
VAR _key = _yr & "|" & _bo
VAR _ai = IF(_extra || _yr = "MULTI" || _bo = "MULTI", BLANK(), LOOKUPVALUE(ai_executive_summary[Nhận định AI (Grounded)], ai_executive_summary[summary_key], _key))
VAR _mdl = IF(_extra || _yr = "MULTI" || _bo = "MULTI", BLANK(), LOOKUPVALUE(ai_executive_summary[Mô hình AI], ai_executive_summary[summary_key], _key))
RETURN IF(NOT ISBLANK(_ai), "[Gemini AI (" & COALESCE(_mdl, "gemini-3.5-flash-lite") & ")] " & _ai, "[DAX Động] " & [Tóm tắt vận hành động])''',
            "@",
            "06. Phân tích AI & Dự báo",
            "Đọc tóm tắt Gemini/AI theo lát cắt Năm x Quận qua LOOKUPVALUE (0 quan hệ Many-to-Many) và tự động chuyển sang DAX động nếu lọc thêm Slicer phụ",
        ),
        meas_spec(
            "Doanh thu thực tế (AI)",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN CALCULATE(SUM(ai_daily_forecast_anomaly[actual_revenue_usd]), ai_daily_forecast_anomaly[Quận dự báo] = _geo)',
            "$#,0.00",
            "06. Phân tích AI & Dự báo",
            "Doanh thu ngày thực tế trên Trang 7 (mặc định Toàn NYC để không cộng trùng 5 quận)",
        ),
        meas_spec(
            "Doanh thu dự báo (AI)",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN CALCULATE(SUM(ai_daily_forecast_anomaly[forecast_revenue_usd]), ai_daily_forecast_anomaly[Quận dự báo] = _geo)',
            "$#,0.00",
            "06. Phân tích AI & Dự báo",
            "Đường dự báo ML Ridge mùa vụ + độ trễ AR cho từng ngày (gồm 30 ngày đầu 2026)",
        ),
        meas_spec(
            "Biên dưới dự báo (90%)",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN CALCULATE(SUM(ai_daily_forecast_anomaly[forecast_rev_lower_usd]), ai_daily_forecast_anomaly[Quận dự báo] = _geo)',
            "$#,0.00",
            "06. Phân tích AI & Dự báo",
        ),
        meas_spec(
            "Biên trên dự báo (90%)",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN CALCULATE(SUM(ai_daily_forecast_anomaly[forecast_rev_upper_usd]), ai_daily_forecast_anomaly[Quận dự báo] = _geo)',
            "$#,0.00",
            "06. Phân tích AI & Dự báo",
        ),
        meas_spec(
            "Dự báo DT 30 ngày 01/2026",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN CALCULATE(SUM(ai_daily_forecast_anomaly[forecast_revenue_usd]), ai_daily_forecast_anomaly[Quận dự báo] = _geo, ai_daily_forecast_anomaly[Loại bản ghi] = "Dự báo AI (Tháng 01/2026)")',
            "$#,0.00",
            "06. Phân tích AI & Dự báo",
            "Tổng doanh thu dự báo cho 30 ngày đầu năm 2026 theo phạm vi địa lý đang chọn",
        ),
        meas_spec(
            "Dự báo Chuyến 30 ngày 01/2026",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN CALCULATE(SUM(ai_daily_forecast_anomaly[forecast_trips]), ai_daily_forecast_anomaly[Quận dự báo] = _geo, ai_daily_forecast_anomaly[Loại bản ghi] = "Dự báo AI (Tháng 01/2026)")',
            "#,0",
            "06. Phân tích AI & Dự báo",
            "Tổng số chuyến dự báo cho 30 ngày đầu năm 2026 theo phạm vi địa lý đang chọn",
        ),
        meas_spec(
            "Số ngày bất thường (AI)",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN CALCULATE(COUNTROWS(ai_daily_forecast_anomaly), ai_daily_forecast_anomaly[Quận dự báo] = _geo, ai_daily_forecast_anomaly[Ngày bất thường] = TRUE())',
            "#,0",
            "06. Phân tích AI & Dự báo",
            "Tổng số ngày biến động bất thường do IsolationForest + Z-score phát hiện trong 2024–2025",
        ),
        meas_spec(
            "Sai số Backtest Q4 (MAPE %)",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN DIVIDE(CALCULATE(AVERAGE(ai_daily_forecast_anomaly[q4_rev_mape_pct]), ai_daily_forecast_anomaly[Quận dự báo] = _geo), 100.0, BLANK())',
            "0.00%",
            "06. Phân tích AI & Dự báo",
            "Chỉ số MAPE kiểm định 1-step-ahead trên Quý 4/2025 của mô hình dự báo doanh thu",
        ),
        meas_spec(
            "Sai số Backtest Q4 (wMAPE %)",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN DIVIDE(CALCULATE(AVERAGE(ai_daily_forecast_anomaly[q4_rev_wmape_pct]), ai_daily_forecast_anomaly[Quận dự báo] = _geo), 100.0, BLANK())',
            "0.00%",
            "06. Phân tích AI & Dự báo",
            "Chỉ số wMAPE = SUM(|Sai số|)/SUM(Thực tế) kiểm định 1-step-ahead trên Quý 4/2025 (ổn định cho cả quận nhỏ như Staten Island)",
        ),
        meas_spec(
            "Chuyến thực tế (AI)",
            'VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")\nRETURN CALCULATE(SUM(ai_daily_forecast_anomaly[actual_trips]), ai_daily_forecast_anomaly[Quận dự báo] = _geo)',
            "#,0",
            "06. Phân tích AI & Dự báo",
            "Số chuyến thực tế từng ngày dùng trong bảng Ngày bất thường Trang 7",
        ),
        meas_spec(
            "Tóm tắt Trang 2 (GIS & Thời gian)",
            '''VAR _yr = IF(ISFILTERED(dim_year_month[Năm]), CONCATENATEX(VALUES(dim_year_month[Năm]), FORMAT(dim_year_month[Năm], "0"), ", "), "2024–2025")
VAR _boro = IF(ISFILTERED(dim_borough[Quận]), CONCATENATEX(VALUES(dim_borough[Quận]), dim_borough[Quận], ", "), "Toàn NYC")
VAR _role = SELECTEDVALUE(dim_role[Vai trò], "Đón khách")
VAR _vol = [Lượt khu vực (Đón/Trả)]
VAR _out = [Ngoài bản đồ (Đón/Trả)]
VAR _rev = [Doanh thu quận (USD)]
RETURN
    "Tóm tắt Trang 2 [" & _yr & " · " & _boro & " · " & _role & "]: Bản đồ GIS 263 khu vực ghi nhận "
    & FORMAT(_vol / 1000000, "#,0.00") & " triệu lượt, doanh thu khu vực đạt " & FORMAT(_rev / 1000000, "$#,0.00")
    & "M và có " & FORMAT(_out, "#,0") & " lượt thuộc 2 mã vùng ngoài bản đồ (264 & 265) được tách riêng để đối soát 100%. "
    & "Nhịp độ toàn NYC tập trung cao nhất khung 10h–20h (cao điểm chiều 18h), ngày thường vượt trội so với cuối tuần."''',
            "@",
            "06. Phân tích AI & Dự báo",
            "Khung tóm tắt nội dung động ở đáy Trang 2 (GIS & Thời gian)",
        ),
        meas_spec(
            "Tóm tắt Trang 3 (Thanh toán & Dịch vụ)",
            '''VAR _yr = IF(ISFILTERED(dim_year_month[Năm]), CONCATENATEX(VALUES(dim_year_month[Năm]), FORMAT(dim_year_month[Năm], "0"), ", "), "2024–2025")
VAR _boro = IF(ISFILTERED(dim_borough[Quận]), CONCATENATEX(VALUES(dim_borough[Quận]), dim_borough[Quận], ", "), "Toàn NYC")
VAR _trp = [Sản lượng chuyến]
VAR _tip = [Tip TB (Thẻ)]
VAR _spd = [Tốc độ TB (mph)]
VAR _dst = [Cự ly TB sạch (dặm)]
RETURN
    "Tóm tắt Trang 3 [" & _yr & " · " & _boro & "]: Phân tích " & FORMAT(_trp / 1000000, "#,0.00")
    & " triệu chuyến cho thấy Cước linh hoạt (Flex Fare) tăng mạnh trong năm 2025 trong khi nhóm đi lẻ (1 khách) và chặng ngắn 1–3 dặm chiếm ưu thế. "
    & "Chỉ số gia quyền AR-01 đạt Tip thẻ " & FORMAT(_tip, "0.00%") & ", tốc độ sạch " & FORMAT(_spd, "0.00")
    & " mph và cự ly sạch " & FORMAT(_dst, "0.00") & " dặm (biểu đồ ẩn mẫu n=7 Đi ghép nhóm để giữ tỷ lệ trục, bảng bên hiển thị đủ 8 biểu giá)."''',
            "@",
            "06. Phân tích AI & Dự báo",
            "Khung tóm tắt nội dung động ở đáy Trang 3 (Thanh toán & Dịch vụ)",
        ),
        meas_spec(
            "Tóm tắt Trang 5 (Doanh thu Ngày & Giờ)",
            '''VAR _yr = IF(ISFILTERED(dim_year_month[Năm]), CONCATENATEX(VALUES(dim_year_month[Năm]), FORMAT(dim_year_month[Năm], "0"), ", "), "2024–2025")
VAR _boro = IF(ISFILTERED(dim_borough[Quận]), CONCATENATEX(VALUES(dim_borough[Quận]), dim_borough[Quận], ", "), "Toàn NYC")
VAR _vn = IF(ISFILTERED(dim_vendor[Nhà cung cấp]), CONCATENATEX(VALUES(dim_vendor[Nhà cung cấp]), dim_vendor[Nhà cung cấp], ", "), "4 nhà cung cấp")
VAR _trp = [Số chuyến theo giờ]
VAR _rev = [Doanh thu theo giờ]
VAR _rpt = [DT bình quân theo giờ]
RETURN
    "Tóm tắt Trang 5 [" & _yr & " · " & _boro & " · " & _vn & "]: Tổng sản lượng theo lát cắt đạt "
    & FORMAT(_trp / 1000000, "#,0.00") & " triệu chuyến với doanh thu " & FORMAT(_rev / 1000000, "$#,0.00")
    & "M (bình quân " & FORMAT(_rpt, "$#,0.00") & "/chuyến). Doanh thu theo giờ tăng mạnh từ 07h và đạt đỉnh khung 15h–19h (dẫn đầu bởi VTS/Curb và cụm sân bay JFK); "
    & "biểu đồ ngày dùng dim_date hỗ trợ Drill-up Ngày → Tháng → Quý → Năm kèm Tooltip YTD/SPLY."''',
            "@",
            "06. Phân tích AI & Dự báo",
            "Khung tóm tắt nội dung động ở đáy Trang 5 (Doanh thu Ngày & Giờ)",
        ),
        meas_spec(
            "Tóm tắt Trang 6 (Audit DQ)",
            '''VAR _b = [Tổng mẻ nạp thành công]
VAR _raw = [Tổng dòng đọc thô (ETL)]
VAR _cln = [Tỷ lệ dữ liệu sạch (%)]
VAR _rej = [Dòng cách ly (Reject Sev 4–5)]
VAR _sus = [Lượt nghi ngờ (Suspect Sev 1–3)]
RETURN
    "Tóm tắt Trang 6 [Giám sát ETL & Kiểm toán DQ]: Hệ thống đang vận hành " & FORMAT(_b, "#,0")
    & " tệp hiện hành với " & FORMAT(_raw, "#,0") & " dòng đọc thô, tỷ lệ sạch vào DDS đạt " & FORMAT(_cln, "0.0000%")
    & ". Nhánh cách ly cứng (Severity 4–5) giữ lại " & FORMAT(_rej, "#,0") & " dòng lỗi vật lý, còn nhánh gắn cờ nghi ngờ (Severity 1–3) ghi nhận "
    & FORMAT(_sus / 1000000, "#,0.00") & " triệu lượt cảnh báo (chủ yếu F03_MISSING_PASSENGER từ Flex Fare) được bảo toàn để đối soát doanh thu."''',
            "@",
            "06. Phân tích AI & Dự báo",
            "Khung tóm tắt nội dung động ở đáy Trang 6 (Giám sát ETL & Audit DQ)",
        ),
        meas_spec(
            "Tóm tắt Trang 7 (Dự báo AI)",
            '''VAR _geo = SELECTEDVALUE(ai_daily_forecast_anomaly[Quận dự báo], "Toàn NYC")
VAR _rev = [Dự báo DT 30 ngày 01/2026]
VAR _trp = [Dự báo Chuyến 30 ngày 01/2026]
VAR _wmape = [Sai số Backtest Q4 (wMAPE %)]
VAR _anm = [Số ngày bất thường (AI)]
RETURN
    "Tóm tắt Trang 7 [" & _geo & "]: Mô hình hồi quy Ridge mùa vụ + độ trễ AR dự báo 30 ngày đầu tháng 01/2026 đạt "
    & FORMAT(_rev / 1000000, "$#,0.00") & "M doanh thu và " & FORMAT(_trp, "#,0") & " chuyến (sai số kiểm định Q4/2025 wMAPE 1-step = "
    & FORMAT(_wmape, "0.00%") & "). Thuật toán IsolationForest + Z-score phát hiện " & FORMAT(_anm, "#,0")
    & " ngày biến động bất thường (chỉ gắn nhãn khi trùng ngày lễ hoặc cuối năm); bảng bên phải lưu trọn 18 tóm tắt Gemini 3.5 Flash-Lite đã đối soát."''',
            "@",
            "06. Phân tích AI & Dự báo",
            "Khung tóm tắt nội dung động ở đáy Trang 7 (Dự báo AI & Bất thường)",
        ),
    ]

    t_measures = {
        "name": "_Measures",
        "doc": "Bảng tập trung 100% Explicit DAX Measures chia theo 6 Display Folder nghiệp vụ, kiểm toán & AI.",
        "measures": measures,
        "columns": [col_spec("Dummy", "string", hidden=True)],
        "partition_m": ["let", '    Source = #table({"Dummy"}, {{"1"}})', "in", "    Source"],
    }

    tables = [
        t_dim_ym,
        t_dim_date,
        t_dim_borough,
        t_dim_vendor,
        t_dim_loc,
        t_dim_role,
        t_cube_rev,
        t_cube_time,
        t_cube_rate,
        t_agg_daily,
        t_agg_hourly,
        t_agg_routes,
        t_agg_spatial,
        t_waterfall,
        t_etl_batch,
        t_etl_dq_rules,
        t_etl_audit,
        t_ai_summary,
        t_ai_forecast,
        t_measures,
    ]

    # 19 Clean Single-Direction 1->* Relationships (ZERO ambiguous paths, ZERO LocalDateTable!)
    rels = [
        # Time tree: dim_year_month -> dim_date -> agg_revenue_daily_borough_vendor
        {"name": "rel_ym_dim_date", "fromTable": "dim_date", "fromColumn": "year_month_key", "toTable": "dim_year_month", "toColumn": "year_month_key"},
        {"name": "rel_date_agg_daily", "fromTable": "agg_revenue_daily_borough_vendor", "fromColumn": "Ngày", "toTable": "dim_date", "toColumn": "Ngày"},
        # Monthly tables -> dim_year_month
        {"name": "rel_ym_cube_trip_revenue", "fromTable": "cube_trip_revenue", "fromColumn": "year_month_key", "toTable": "dim_year_month", "toColumn": "year_month_key"},
        {"name": "rel_ym_cube_pickup_dropoff_time", "fromTable": "cube_pickup_dropoff_time", "fromColumn": "year_month_key", "toTable": "dim_year_month", "toColumn": "year_month_key"},
        {"name": "rel_ym_cube_passenger_rate", "fromTable": "cube_passenger_rate", "fromColumn": "year_month_key", "toTable": "dim_year_month", "toColumn": "year_month_key"},
        {"name": "rel_ym_agg_hourly", "fromTable": "agg_revenue_location_vendor_hourly", "fromColumn": "year_month_key", "toTable": "dim_year_month", "toColumn": "year_month_key"},
        {"name": "rel_ym_agg_routes", "fromTable": "agg_routes_monthly", "fromColumn": "year_month_key", "toTable": "dim_year_month", "toColumn": "year_month_key"},
        {"name": "rel_ym_agg_spatial", "fromTable": "agg_zone_spatial", "fromColumn": "year_month_key", "toTable": "dim_year_month", "toColumn": "year_month_key"},
        # Conformed Borough Dim -> ALL 6 borough-bearing tables (fixes Slicer disconnections on Pages 1-5!)
        {"name": "rel_boro_cube_trip_revenue", "fromTable": "cube_trip_revenue", "fromColumn": "Quận", "toTable": "dim_borough", "toColumn": "Quận"},
        {"name": "rel_boro_cube_passenger_rate", "fromTable": "cube_passenger_rate", "fromColumn": "Quận", "toTable": "dim_borough", "toColumn": "Quận"},
        {"name": "rel_boro_agg_daily", "fromTable": "agg_revenue_daily_borough_vendor", "fromColumn": "Quận", "toTable": "dim_borough", "toColumn": "Quận"},
        {"name": "rel_boro_agg_hourly", "fromTable": "agg_revenue_location_vendor_hourly", "fromColumn": "Quận", "toTable": "dim_borough", "toColumn": "Quận"},
        {"name": "rel_boro_agg_routes", "fromTable": "agg_routes_monthly", "fromColumn": "Quận đón", "toTable": "dim_borough", "toColumn": "Quận"},
        {"name": "rel_boro_agg_spatial", "fromTable": "agg_zone_spatial", "fromColumn": "Quận", "toTable": "dim_borough", "toColumn": "Quận"},
        # Conformed Vendor Dim -> ALL 3 vendor-bearing tables (fixes Page 5 Daily vs Hourly Slicer!)
        {"name": "rel_vendor_cube_trip_revenue", "fromTable": "cube_trip_revenue", "fromColumn": "Nhà cung cấp", "toTable": "dim_vendor", "toColumn": "Nhà cung cấp"},
        {"name": "rel_vendor_agg_daily", "fromTable": "agg_revenue_daily_borough_vendor", "fromColumn": "Nhà cung cấp", "toTable": "dim_vendor", "toColumn": "Nhà cung cấp"},
        {"name": "rel_vendor_agg_hourly", "fromTable": "agg_revenue_location_vendor_hourly", "fromColumn": "Nhà cung cấp", "toTable": "dim_vendor", "toColumn": "Nhà cung cấp"},
        # Conformed Location & Role Dims
        {"name": "rel_loc_spatial", "fromTable": "agg_zone_spatial", "fromColumn": "Mã khu vực", "toTable": "dim_location", "toColumn": "Mã khu vực"},
        {"name": "rel_role_cube_time", "fromTable": "cube_pickup_dropoff_time", "fromColumn": "Vai trò", "toTable": "dim_role", "toColumn": "Vai trò"},
        # Isolated Operational Audit group (0 connections to business Star Schema; enables Year slicer sync on Page 6!)
        {"name": "rel_audit_dq_rules", "fromTable": "etl_dq_audit_log", "fromColumn": "Mã quy tắc", "toTable": "etl_dq_rules", "toColumn": "Mã quy tắc"},
        {"name": "rel_audit_batch_run", "fromTable": "etl_dq_audit_log", "fromColumn": "batch_id", "toTable": "etl_batch_run", "toColumn": "Mã mẻ"},
    ]

    return tables, rels


def write_tmdl_semantic_model(tables: list[dict[str, Any]], rels: list[dict[str, str]]) -> None:
    MODEL_DEF.mkdir(parents=True, exist_ok=True)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)

    # Remove stale legacy model.bim if any & remove ALL old .tmdl tables (including LocalDateTable_*)
    legacy_bim = MODEL_DIR / "model.bim"
    if legacy_bim.exists():
        legacy_bim.unlink()
    for old_tmdl in TABLES_DIR.glob("*.tmdl"):
        old_tmdl.unlink()

    # Keep definition.pbism at v4.2
    (MODEL_DIR / "definition.pbism").write_text(
        json.dumps({"version": "4.2", "settings": {}}, indent=2), encoding="utf-8"
    )

    # database.tmdl
    (MODEL_DEF / "database.tmdl").write_text(
        "database\n\tcompatibilityLevel: 1567\n", encoding="utf-8"
    )

    # Do not embed a developer's profile or reuse stale machine settings.
    expr_file = MODEL_DEF / "expressions.tmdl"
    default_export = os.getenv("PBI_EXPORT_FOLDER", r"C:\NYC-Taxi-BI\data\exports\parquet").replace('"', '""')
    expr_tmdl = (
        f'expression ExportFolderPath = "{default_export}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"\tlineageTag: {stable_uuid('expr:ExportFolderPath')}\n\n"
        f"\tannotation PBI_ResultType = Text\n"
    )
    expr_file.write_text(expr_tmdl, encoding="utf-8")

    # model.tmdl (Auto Date/Time OFF: __PBI_TimeIntelligenceEnabled = 0!)
    q_order = json.dumps([t["name"] for t in tables] + ["ExportFolderPath"], ensure_ascii=False)
    model_lines = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        f"annotation PBI_QueryOrder = {q_order}",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 0",
        "",
        'annotation PBI_ProTooling = ["DevMode"]',
        "",
    ]
    for t in tables:
        model_lines.append(f"ref table {quote_tmdl_id(t['name'])}")
    model_lines.append("")
    (MODEL_DEF / "model.tmdl").write_text("\n".join(model_lines), encoding="utf-8")

    # relationships.tmdl
    rel_lines: list[str] = []
    for r in rels:
        rel_lines.append(f"relationship {quote_tmdl_id(r['name'])}")
        rel_lines.append(f"\tfromColumn: {quote_tmdl_id(r['fromTable'])}.{quote_tmdl_id(r['fromColumn'])}")
        rel_lines.append(f"\ttoColumn: {quote_tmdl_id(r['toTable'])}.{quote_tmdl_id(r['toColumn'])}")
        rel_lines.append("")
    (MODEL_DEF / "relationships.tmdl").write_text("\n".join(rel_lines), encoding="utf-8")

    # Write each table .tmdl
    for t in tables:
        (TABLES_DIR / f"{t['name']}.tmdl").write_text(render_table_tmdl(t), encoding="utf-8")


# ------------------------------------------------------------------------------
# Native v4.0 PBIR Report Builder (visualContainer/2.15.0 + page/2.1.0)
# ------------------------------------------------------------------------------
VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
PAGES_META_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"


def _lit_text(val: str) -> dict[str, Any]:
    escaped = str(val).replace("'", "''")
    return {"expr": {"Literal": {"Value": f"'{escaped}'"}}}


def _lit_bool(val: bool) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": "true" if val else "false"}}}


def _lit_num(val: float) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": f"{val}D"}}}


def _col_field(entity: str, prop: str) -> dict[str, Any]:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def _meas_field(entity: str, prop: str) -> dict[str, Any]:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def _avg_field(entity: str, prop: str) -> dict[str, Any]:
    return {"Aggregation": {"Expression": _col_field(entity, prop), "Function": 1}}


def _proj_col(entity: str, prop: str, active: bool = False, display_name: str | None = None) -> dict[str, Any]:
    p: dict[str, Any] = {"field": _col_field(entity, prop), "queryRef": f"{entity}.{prop}"}
    if active:
        p["active"] = True
    if display_name:
        p["displayName"] = display_name
    return p


def _proj_meas(prop: str, entity: str = "_Measures", display_name: str | None = None) -> dict[str, Any]:
    p: dict[str, Any] = {"field": _meas_field(entity, prop), "queryRef": f"{entity}.{prop}"}
    if display_name:
        p["displayName"] = display_name
    return p


def _proj_avg(entity: str, prop: str) -> dict[str, Any]:
    return {"field": _avg_field(entity, prop), "queryRef": f"Avg({entity}.{prop})"}


def _not_in_filter(key: str, entity: str, prop: str, bad_vals: list[str]) -> dict[str, Any]:
    return {
        "name": stable_vid(f"flt:{key}"),
        "field": _col_field(entity, prop),
        "type": "Categorical",
        "filter": {
            "Version": 2,
            "From": [{"Name": "f", "Entity": entity, "Type": 0}],
            "Where": [
                {
                    "Condition": {
                        "Not": {
                            "Expression": {
                                "In": {
                                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": prop}}],
                                    "Values": [[{"Literal": {"Value": f"'{v}'"}}] for v in bad_vals],
                                }
                            }
                        }
                    }
                }
            ],
        },
        "howCreated": "User",
    }


def pbir_visual(
    key: str,
    x: int,
    y: int,
    w: int,
    h: int,
    vtype: str,
    title: str,
    query_state: dict[str, Any],
    extra_objects: dict[str, Any] | None = None,
    filters: list[dict[str, Any]] | None = None,
    sort_by: tuple[str, str, str, str] | None = None,
    title_size: float = 10.0,
) -> dict[str, Any]:
    vid = stable_vid(key)
    query: dict[str, Any] = {"queryState": query_state}
    if sort_by:
        skind, sent, sprop, sdir = sort_by
        sfield = _meas_field(sent, sprop) if skind == "meas" else _col_field(sent, sprop)
        query["sortDefinition"] = {"sort": [{"field": sfield, "direction": sdir}]}

    visual_obj: dict[str, Any] = {
        "visualType": vtype,
        "query": query,
        "drillFilterOtherVisuals": True,
        "visualContainerObjects": {
            "title": [
                {
                    "properties": {
                        "show": _lit_bool(bool(title)),
                        "text": _lit_text(title),
                        "fontColor": {"solid": {"color": _lit_text("#12355B")}},
                        "fontSize": _lit_num(title_size),
                        "fontFamily": _lit_text("Segoe UI Semibold"),
                    }
                }
            ],
            "border": [
                {
                    "properties": {
                        "show": _lit_bool(True),
                        "color": {"solid": {"color": _lit_text("#DCE4EE")}},
                        "radius": _lit_num(6),
                    }
                }
            ],
            "dropShadow": [
                {
                    "properties": {
                        "show": _lit_bool(True),
                        "color": {"solid": {"color": _lit_text("#12355B")}},
                        "transparency": _lit_num(95),
                        "shadowBlur": _lit_num(4),
                        "shadowSpread": _lit_num(0),
                        "shadowDistance": _lit_num(1),
                        "angle": _lit_num(90),
                    }
                }
            ],
            "background": [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text("#FFFFFF")}}}}],
        },
    }
    if extra_objects:
        visual_obj["objects"] = extra_objects

    doc: dict[str, Any] = {
        "$schema": VC_SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0},
        "visual": visual_obj,
    }
    if filters:
        doc["filterConfig"] = {"filters": filters}
    return doc


def pbir_textbox(
    key: str,
    x: int,
    y: int,
    w: int,
    h: int,
    text: str,
    bg: str = "#12355B",
    fg: str = "#FFFFFF",
    size: str = "11.5pt",
    subtitle: str | None = None,
) -> dict[str, Any]:
    vid = stable_vid(key)
    paragraphs: list[dict[str, Any]] = [
        {
            "textRuns": [
                {
                    "value": text,
                    "textStyle": {
                        "fontFamily": "Segoe UI Semibold",
                        "fontWeight": "bold",
                        "fontSize": size,
                        "color": fg,
                    },
                }
            ]
        }
    ]
    if subtitle:
        paragraphs.append(
            {
                "textRuns": [
                    {
                        "value": subtitle,
                        "textStyle": {
                            "fontFamily": "Segoe UI",
                            "fontSize": "8pt",
                            "color": "#CBD5E1",
                        },
                    }
                ]
            }
        )
    return {
        "$schema": VC_SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0},
        "visual": {
            "visualType": "textbox",
            "drillFilterOtherVisuals": True,
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": paragraphs
                        }
                    }
                ]
            },
            "visualContainerObjects": {
                "background": [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text(bg)}}}}],
                "border": [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text(bg)}}, "radius": _lit_num(6)}}],
                "title": [{"properties": {"show": _lit_bool(False)}}],
            },
        },
    }


def pbir_action_button(
    key: str,
    x: int,
    y: int,
    w: int,
    h: int,
    label: str,
    url: str,
    tooltip: str,
    bg: str = "#DFEEFF",
    border_color: str = "#4A7BD0",
    text_color: str = "#12355B",
) -> dict[str, Any]:
    vid = stable_vid(key)
    return {
        "$schema": VC_SCHEMA,
        "name": vid,
        "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0},
        "visual": {
            "visualType": "actionButton",
            "drillFilterOtherVisuals": True,
            "objects": {
                "icon": [
                    {
                        "properties": {"shapeType": _lit_text("blank")},
                        "selector": {"id": "default"},
                    }
                ],
                "text": [
                    {"properties": {"show": _lit_bool(True)}},
                    {
                        "properties": {
                            "text": _lit_text(label),
                            "fontColor": {"solid": {"color": _lit_text(text_color)}},
                            "fontSize": _lit_num(8.5),
                            "fontFamily": _lit_text("Segoe UI Semibold"),
                        },
                        "selector": {"id": "default"},
                    },
                ],
                "fill": [
                    {"properties": {"show": _lit_bool(True)}},
                    {
                        "properties": {
                            "fillColor": {"solid": {"color": _lit_text(bg)}},
                            "transparency": _lit_num(0),
                        },
                        "selector": {"id": "default"},
                    },
                ],
                "outline": [
                    {"properties": {"show": _lit_bool(True)}},
                    {
                        "properties": {
                            "lineColor": {"solid": {"color": _lit_text(border_color)}},
                            "weight": _lit_num(1),
                            "roundEdge": _lit_num(6),
                        },
                        "selector": {"id": "default"},
                    },
                ],
            },
            "visualContainerObjects": {
                "title": [{"properties": {"show": _lit_bool(False)}}],
                "background": [{"properties": {"show": _lit_bool(False)}}],
                "border": [{"properties": {"show": _lit_bool(False)}}],
                "visualLink": [
                    {
                        "properties": {
                            "show": _lit_bool(True),
                            "type": _lit_text("WebUrl"),
                            "webUrl": _lit_text(url),
                            "tooltip": _lit_text(tooltip),
                        }
                    }
                ],
            },
        },
    }


def pbir_slicer(
    key: str,
    x: int,
    y: int,
    w: int,
    h: int,
    entity: str,
    prop: str,
    title: str,
    filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return pbir_visual(
        key,
        x, y, w, h,
        vtype="slicer",
        title=title,
        title_size=9.5,
        query_state={"Values": {"projections": [_proj_col(entity, prop, active=True)]}},
        extra_objects={
            "data": [{"properties": {"mode": _lit_text("Dropdown")}}],
            "header": [{"properties": {"show": _lit_bool(False)}}],
        },
        filters=filters,
    )


def pbir_card(
    key: str,
    x: int,
    y: int,
    w: int,
    h: int,
    measure_name: str,
    title: str,
    font_size: float = 20.0,
    value_color: str = "#12355B",
) -> dict[str, Any]:
    doc = pbir_visual(
        key,
        x, y, w, h,
        vtype="card",
        title=title,
        title_size=8.5,
        query_state={"Values": {"projections": [_proj_meas(measure_name)]}},
        extra_objects={
            "categoryLabels": [{"properties": {"show": _lit_bool(False)}}],
            "labels": [
                {
                    "properties": {
                        "fontFamily": _lit_text("Segoe UI Bold"),
                        "fontSize": _lit_num(font_size),
                        "color": {"solid": {"color": _lit_text(value_color)}},
                    }
                }
            ],
        },
    )
    doc["visual"]["visualContainerObjects"]["title"][0]["properties"]["fontColor"] = {
        "solid": {"color": _lit_text("#475569")}
    }
    doc["visual"]["visualContainerObjects"]["title"][0]["properties"]["alignment"] = _lit_text("center")
    return doc


def pbir_narrative_card(
    key: str,
    x: int,
    y: int,
    w: int,
    h: int,
    measure_name: str,
    title: str,
    font_size: float = 9.0,
    bg_color: str = "#EDF5FF",
    border_color: str = "#4A7BD0",
) -> dict[str, Any]:
    """Executive ice-blue AI/Narrative card (tableEx with hidden header + full multi-line word wrap, ZERO '...' truncation)."""
    doc = pbir_visual(
        key,
        x, y, w, h,
        vtype="tableEx",
        title=title,
        title_size=9.5,
        query_state={"Values": {"projections": [_proj_meas(measure_name)]}},
        extra_objects={
            "total": [{"properties": {"totals": _lit_bool(False)}}],
            "grid": [
                {
                    "properties": {
                        "gridHorizontal": _lit_bool(False),
                        "gridVertical": _lit_bool(False),
                        "outlineColor": {"solid": {"color": _lit_text(bg_color)}},
                        "outlineWeight": _lit_num(0),
                    }
                }
            ],
            "columnHeaders": [
                {
                    "properties": {
                        "fontFamily": _lit_text("Segoe UI"),
                        "fontSize": _lit_num(8),
                        "fontColor": {"solid": {"color": _lit_text(bg_color)}},
                        "backColor": {"solid": {"color": _lit_text(bg_color)}},
                        "wordWrap": _lit_bool(False),
                    }
                }
            ],
            "values": [
                {
                    "properties": {
                        "fontFamily": _lit_text("Segoe UI"),
                        "fontSize": _lit_num(font_size),
                        "fontColorPrimary": {"solid": {"color": _lit_text("#1F2937")}},
                        "backColorPrimary": {"solid": {"color": _lit_text(bg_color)}},
                        "backColorSecondary": {"solid": {"color": _lit_text(bg_color)}},
                        "wordWrap": _lit_bool(True),
                    }
                }
            ],
        },
    )
    vco = doc["visual"]["visualContainerObjects"]
    vco["background"] = [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text(bg_color)}}}}]
    vco["border"] = [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text(border_color)}}, "radius": _lit_num(8)}}]
    return doc


def build_6_pages_pbir() -> list[dict[str, Any]]:
    # Unified 1280x820 Executive Canvas: Full-width Header -> Slicers (56px) -> KPI/Charts -> 108px Bottom Summary Strip (0 clipping, 0 scrollbar!)
    # --- PAGE 1: 1. Tổng quan vận hành ---
    p1_visuals = [
        pbir_textbox(
            "p1_hdr", 14, 8, 1252, 56,
            "PHÂN TÍCH VẬN HÀNH & DOANH THU TAXI NYC (2024–2025) — TỔNG QUAN ĐIỀU HÀNH",
            size="11.5pt",
            subtitle="Trả lời BR-01, BR-02, BR-06, BR-07 & BR-08 | Dữ liệu NYC TLC 01/2024 – 12/2025 (89,89 triệu chuyến hợp lệ · 4 Hãng xe · 265 Vùng)",
        ),
        # Row 2: 5 Full-Width Conformed Slicers (56px -> crisp breathing room under 'All v')
        pbir_slicer("p1_s_yr", 14, 70, 244, 56, "dim_year_month", "Năm", "Năm"),
        pbir_slicer("p1_s_mo", 266, 70, 244, 56, "dim_year_month", "Tên tháng", "Tháng"),
        pbir_slicer("p1_s_bo", 518, 70, 244, 56, "dim_borough", "Quận", "Quận đón"),
        pbir_slicer("p1_s_vn", 770, 70, 244, 56, "dim_vendor", "Nhà cung cấp", "Nhà cung cấp"),
        pbir_slicer("p1_s_py", 1022, 70, 244, 56, "cube_trip_revenue", "Hình thức thanh toán", "Hình thức thanh toán"),
        # Row 3: 5 Color-Coded Executive KPI Cards
        pbir_card("p1_k_trips", 14, 132, 244, 58, "Số chuyến", "Tổng số chuyến", 18, "#1B4F72"),
        pbir_card("p1_k_rev", 266, 132, 244, 58, "Doanh thu thực (USD)", "Tổng doanh thu thực", 18, "#0D9488"),
        pbir_card("p1_k_pax", 518, 132, 244, 58, "Lượt hành khách", "Hành khách ghi nhận", 18, "#2563EB"),
        pbir_card("p1_k_rpt", 770, 132, 244, 58, "Doanh thu BQ/chuyến", "Bình quân mỗi chuyến", 18, "#D97706"),
        pbir_card("p1_k_miss", 1022, 132, 244, 58, "Tỷ lệ khuyết hành khách", "Tỷ lệ khuyết hành khách", 18, "#E11D48"),
        # Row 4: Combo Chart + Donut 4 Hãng xe
        pbir_visual(
            "p1_combo", 14, 196, 758, 246,
            vtype="lineClusteredColumnComboChart",
            title="Xu hướng số chuyến và doanh thu thực qua 24 tháng (Drill-down: Năm → Quý → Tháng)",
            query_state={
                "Category": {
                    "projections": [
                        _proj_col("dim_year_month", "Năm hiển thị", True),
                        _proj_col("dim_year_month", "Quý", True),
                        _proj_col("dim_year_month", "Tháng–Năm", True),
                    ]
                },
                "Y": {"projections": [_proj_meas("Số chuyến")]},
                "Y2": {"projections": [_proj_meas("Doanh thu thực (USD)", display_name="DT (USD)")]},
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Chuyến")}}],
                "y2Axis": [{"properties": {"show": _lit_bool(True), "showAxisTitle": _lit_bool(True), "titleText": _lit_text("DT (USD)")}}],
            },
        ),
        pbir_visual(
            "p1_donut", 782, 196, 484, 246,
            vtype="donutChart",
            title="Cơ cấu doanh thu theo 4 nhà cung cấp (chuột phải Drill-through Trang 5)",
            query_state={
                "Category": {"projections": [_proj_col("dim_vendor", "Nhà cung cấp", True)]},
                "Y": {"projections": [_proj_meas("Doanh thu thực (USD)")]},
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("RightCenter"), "showTitle": _lit_bool(False)}}],
                "labels": [{"properties": {"show": _lit_bool(True), "labelStyle": _lit_text("Data value, percent of total")}}],
            },
        ),
        # Row 5: Dynamic Top 15 Popular Routes + Revenue by Borough
        pbir_visual(
            "p1_routes", 14, 448, 758, 248,
            vtype="tableEx",
            title="Top 15 tuyến · Không lọc theo nhà cung cấp hoặc thanh toán",
            query_state={
                "Values": {
                    "projections": [
                        _proj_meas("Hạng (Top 15)", display_name="Hạng"),
                        _proj_col("agg_routes_monthly", "Tuyến đường (Đón → Trả)"),
                        _proj_meas("Lượt di chuyển (Top 15)", display_name="Số chuyến"),
                        _proj_meas("Doanh thu tuyến (Top 15)", display_name="Doanh thu"),
                        _proj_meas("Bình quân/chuyến (Top 15)", display_name="BQ/chuyến"),
                    ]
                }
            },
            sort_by=("meas", "_Measures", "Lượt di chuyển (Top 15)", "Descending"),
        ),
        pbir_visual(
            "p1_boro", 782, 448, 484, 248,
            vtype="clusteredBarChart",
            title="Tổng doanh thu thực theo quận đón (chuột phải Drill-through Trang 4/5)",
            query_state={
                "Category": {"projections": [_proj_col("dim_borough", "Quận", True)]},
                "Y": {"projections": [_proj_meas("Doanh thu thực (USD)")]},
            },
            sort_by=("meas", "_Measures", "Doanh thu thực (USD)", "Descending"),
            extra_objects={
                "labels": [{"properties": {"show": _lit_bool(True)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu (USD)")}}],
            },
        ),
        # Bottom Summary Strip (108px -> ZERO clipping, ZERO scrollbar) + Soft Ice-Blue AI Button nestled inside top-right (exact reference UI!)
        pbir_narrative_card(
            "p1_narr", 14, 704, 1252, 108,
            "Tóm tắt điều hành AI (Gemini)",
            "Tóm tắt Điều hành AI — Tổng quan Điều hành (Gemini 3.5 Flash-Lite · Tự động fallback DAX)",
            font_size=8.5,
        ),
        pbir_action_button(
            "p1_ai_btn", 1054, 710, 204, 24,
            "Hỏi đáp sâu với Gemini AI ↗",
            "http://localhost:8501",
            "Mở ứng dụng web Hỏi–Đáp Gemini AI Copilot (Streamlit: http://localhost:8501)",
        ),
    ]

    # --- PAGE 2: 2. Bản đồ GIS & Thời gian ---
    p2_visuals = [
        pbir_textbox("p2_hdr", 16, 8, 464, 56, "PHÂN BỐ KHÔNG GIAN GIS & NHỊP ĐỘ VẬN HÀNH", size="11.5pt"),
        pbir_slicer("p2_s_yr", 488, 8, 96, 56, "dim_year_month", "Năm", "Năm"),
        pbir_slicer("p2_s_mo", 592, 8, 102, 56, "dim_year_month", "Tên tháng", "Tháng"),
        pbir_slicer("p2_s_bo", 702, 8, 120, 56, "dim_borough", "Quận", "Quận"),
        pbir_slicer("p2_s_rl", 830, 8, 134, 56, "dim_role", "Vai trò", "Đón / Trả khách"),
        pbir_card("p2_k_out", 972, 8, 292, 56, "Ngoài bản đồ (Đón/Trả)", "Vùng ngoài bản đồ (Mã 264 & 265)", font_size=16),
        pbir_visual(
            "p2_map", 16, 72, 548, 308,
            vtype="map",
            title="Bản đồ mật độ Đón / Trả tại 263 khu vực NYC (tâm hình học Shapely WGS84)",
            query_state={
                "Category": {"projections": [_proj_col("agg_zone_spatial", "Khu vực", True)]},
                "Y": {"projections": [_proj_avg("agg_zone_spatial", "Vĩ độ")]},
                "X": {"projections": [_proj_avg("agg_zone_spatial", "Kinh độ")]},
                "Size": {"projections": [_proj_meas("Lượt khu vực (Đón/Trả)")]},
                "Series": {"projections": [_proj_col("dim_borough", "Quận")]},
                "Tooltips": {
                    "projections": [
                        _proj_meas("Lượt đón khu vực"),
                        _proj_meas("Lượt trả khu vực"),
                        _proj_meas("Doanh thu khu vực"),
                    ]
                },
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
            },
        ),
        pbir_visual(
            "p2_mtx_rev", 576, 72, 688, 308,
            vtype="pivotTable",
            title="Ma trận doanh thu thực theo quận qua 12 tháng (USD)",
            query_state={
                "Rows": {"projections": [_proj_col("dim_borough", "Quận", True)]},
                "Columns": {"projections": [_proj_col("dim_year_month", "Tháng ngắn", True)]},
                "Values": {"projections": [_proj_meas("Doanh thu quận (USD)")]},
            },
        ),
        pbir_visual(
            "p2_24h", 16, 388, 584, 306,
            vtype="lineChart",
            title="Đón/trả 24 giờ · Toàn NYC, không lọc quận",
            query_state={
                "Category": {"projections": [_proj_col("cube_pickup_dropoff_time", "Giờ trong ngày", True)]},
                "Series": {"projections": [_proj_col("cube_pickup_dropoff_time", "Loại ngày")]},
                "Y": {"projections": [_proj_meas("Lượt theo giờ")]},
            },
            filters=[_not_in_filter("p2_24h_dt", "cube_pickup_dropoff_time", "Loại ngày", ["ALL"])],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Giờ trong ngày (0–23h)")}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Số lượt")}}],
            },
        ),
        pbir_visual(
            "p2_heat", 612, 388, 652, 306,
            vtype="pivotTable",
            title="Đón/trả theo thứ và khung giờ · Không lọc quận",
            query_state={
                "Rows": {"projections": [_proj_col("cube_pickup_dropoff_time", "Thứ trong tuần", True)]},
                "Columns": {"projections": [_proj_col("cube_pickup_dropoff_time", "Khung giờ", True)]},
                "Values": {"projections": [_proj_meas("Lượt đón & trả")]},
            },
            filters=[
                _not_in_filter("p2_heat_dow", "cube_pickup_dropoff_time", "Thứ trong tuần", ["ALL"]),
                _not_in_filter("p2_heat_tod", "cube_pickup_dropoff_time", "Khung giờ", ["ALL"]),
            ],
        ),
        pbir_narrative_card(
            "p2_narr", 16, 704, 1248, 108,
            "Tóm tắt Trang 2 (GIS & Thời gian)",
            "Tóm tắt Trang 2 — Phân bố Không gian GIS & Nhịp độ Vận hành (Tự động theo bộ lọc)",
            font_size=8.5,
        ),
    ]

    # --- PAGE 3: 3. Thanh toán & Dịch vụ ---
    p3_visuals = [
        pbir_textbox("p3_hdr", 16, 8, 684, 56, "HÀNH VI THANH TOÁN, PHÂN KHÚC HÀNH KHÁCH & CHẤT LƯỢNG DỊCH VỤ", size="11.5pt"),
        pbir_slicer("p3_s_yr", 708, 8, 96, 56, "dim_year_month", "Năm", "Năm"),
        pbir_slicer("p3_s_mo", 812, 8, 112, 56, "dim_year_month", "Tên tháng", "Tháng"),
        pbir_slicer("p3_s_bo", 932, 8, 134, 56, "dim_borough", "Quận", "Quận đón"),
        pbir_slicer("p3_s_rt", 1074, 8, 190, 56, "cube_passenger_rate", "Biểu giá cước", "Biểu giá cước"),
        pbir_visual(
            "p3_pay", 16, 72, 576, 302,
            vtype="hundredPercentStackedColumnChart",
            title="Tỷ trọng thanh toán · Không lọc biểu giá",
            query_state={
                "Category": {"projections": [_proj_col("dim_year_month", "Tháng–Năm", True)]},
                "Series": {"projections": [_proj_col("cube_trip_revenue", "Hình thức thanh toán")]},
                "Y": {"projections": [_proj_meas("Số chuyến")]},
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Tỷ trọng (%)")}}],
            },
        ),
        pbir_visual(
            "p3_pax", 604, 72, 660, 302,
            vtype="pivotTable",
            title="Phân bố số chuyến theo nhóm hành khách và cự ly (lọc đồng bộ theo Quận đón)",
            query_state={
                "Rows": {"projections": [_proj_col("cube_passenger_rate", "Nhóm hành khách", True)]},
                "Columns": {"projections": [_proj_col("cube_passenger_rate", "Phân mức cự ly", True)]},
                "Values": {"projections": [_proj_meas("Sản lượng chuyến")]},
            },
        ),
        pbir_visual(
            "p3_ar01_chart", 16, 382, 576, 312,
            vtype="lineClusteredColumnComboChart",
            title="Tỷ lệ tip gia quyền (thẻ) & tốc độ theo biểu giá (AR-01 · ẩn mẫu n=7)",
            query_state={
                "Category": {"projections": [_proj_col("cube_passenger_rate", "Biểu giá cước", True)]},
                "Y": {"projections": [_proj_meas("Tip TB (Thẻ)")]},
                "Y2": {"projections": [_proj_meas("Tốc độ TB (mph)")]},
            },
            filters=[_not_in_filter("p3_ar01_missing", "cube_passenger_rate", "Biểu giá cước", ["Khuyết mã biểu giá", "Đi ghép nhóm"])],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "labels": [{"properties": {"show": _lit_bool(True)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Tip gia quyền (%)")}}],
                "y2Axis": [{"properties": {"show": _lit_bool(True), "showAxisTitle": _lit_bool(True), "titleText": _lit_text("Tốc độ gia quyền (mph)")}}],
            },
        ),
        pbir_visual(
            "p3_ar01_tbl", 604, 382, 660, 312,
            vtype="tableEx",
            title="Chi tiết quy mô mẫu, Tip gia quyền, Tốc độ gia quyền & Cự ly sạch trên 8 biểu giá",
            query_state={
                "Values": {
                    "projections": [
                        _proj_col("cube_passenger_rate", "Biểu giá cước", display_name="Biểu giá"),
                        _proj_meas("Chuyến tính Tip", display_name="Mẫu Tip"),
                        _proj_meas("Tip TB (Thẻ)", display_name="Tip (%)"),
                        _proj_meas("Chuyến tính Tốc độ", display_name="Mẫu Tốc độ"),
                        _proj_meas("Tốc độ TB (mph)", display_name="Tốc độ"),
                        _proj_meas("Cự ly TB sạch (dặm)", display_name="Cự ly (mi)"),
                    ]
                }
            },
            sort_by=("meas", "_Measures", "Chuyến tính Tip", "Descending"),
        ),
        pbir_narrative_card(
            "p3_narr", 16, 704, 1248, 108,
            "Tóm tắt Trang 3 (Thanh toán & Dịch vụ)",
            "Tóm tắt Trang 3 — Hành vi Thanh toán, Phân khúc Hành khách & Chỉ số AR-01 (Tự động theo bộ lọc)",
            font_size=8.5,
        ),
    ]

    # --- PAGE 4: 4. Phân tích chuyên sâu ---
    p4_visuals = [
        pbir_textbox("p4_hdr", 16, 8, 888, 56, "PHÂN TÍCH CHUYÊN SÂU: T5→T6, ĐỘNG LỰC RPT & TĂNG TRƯỞNG MoM/YoY (DRILL-THROUGH)", size="11pt"),
        pbir_slicer("p4_s_yr", 916, 8, 168, 56, "dim_year_month", "Năm hiển thị", "Chọn năm (2024/2025)"),
        pbir_slicer("p4_s_bo", 1096, 8, 168, 56, "dim_borough", "Quận", "Quận đón"),
        pbir_visual(
            "p4_wf", 16, 72, 618, 304,
            vtype="waterfallChart",
            title="Phân rã biến động doanh thu Tháng 5 → Tháng 6 (Cột Tổng = Tháng 6)",
            query_state={
                "Category": {"projections": [_proj_col("_PhanRa_T5_T6", "Thành phần phân rã", True)]},
                "Y": {"projections": [_proj_meas("Giá trị phân rã (T5 → T6)")]},
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "labels": [{"properties": {"show": _lit_bool(True)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu (USD)")}}],
                "sentimentColors": [
                    {
                        "properties": {
                            "increaseFill": {"solid": {"color": _lit_text("#0D9488")}},
                            "decreaseFill": {"solid": {"color": _lit_text("#E11D48")}},
                            "totalFill": {"solid": {"color": _lit_text("#1B4F72")}},
                        }
                    }
                ],
            },
        ),
        pbir_visual(
            "p4_rpt", 646, 72, 618, 304,
            vtype="columnChart",
            title="Cấu phần doanh thu bình quân mỗi chuyến: 2024 vs 2025 (Phí CBD mới)",
            query_state={
                "Category": {"projections": [_proj_col("dim_year_month", "Năm hiển thị", True)]},
                "Y": {
                    "projections": [
                        _proj_meas("Cước cơ bản"),
                        _proj_meas("Tiền tip"),
                        _proj_meas("Phụ phí tắc nghẽn NY"),
                        _proj_meas("Phí CBD mới (2025)"),
                        _proj_meas("Phí cầu đường"),
                        _proj_meas("Phụ phí khác"),
                    ]
                },
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("RightCenter"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"axisType": _lit_text("Categorical"), "innerPadding": _lit_num(48), "showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("USD / chuyến")}}],
                "totalLabels": [{"properties": {"show": _lit_bool(True), "fontSize": _lit_num(10), "color": {"solid": {"color": _lit_text("#0F2942")}}}}],
            },
        ),
        # Full-width 7-Column MoM & YoY Table AR-04
        pbir_visual(
            "p4_momyoy", 16, 384, 1248, 310,
            vtype="tableEx",
            title="Bảng đối chiếu tăng trưởng MoM và YoY: Số chuyến và Doanh thu (24 tháng)",
            query_state={
                "Values": {
                    "projections": [
                        _proj_col("dim_year_month", "Tháng–Năm"),
                        _proj_meas("Số chuyến"),
                        _proj_meas("Chuyến MoM"),
                        _proj_meas("Chuyến YoY"),
                        _proj_meas("Doanh thu thực (USD)"),
                        _proj_meas("Doanh thu MoM"),
                        _proj_meas("Doanh thu YoY"),
                    ]
                }
            },
        ),
        # Bottom Summary Strip: Dynamic DAX Narrative (108px full-width!)
        pbir_narrative_card(
            "p4_narr", 16, 704, 1248, 108,
            "Diễn giải động (T5→T6 & CBD)",
            "Tóm tắt Trang 4 — Diễn giải Định lượng Động T5→T6 & Phí CBD (Theo bộ lọc / Drill-through)",
            font_size=8.5,
        ),
    ]

    # --- PAGE 5: 5. Doanh thu Ngày & Giờ ---
    p5_visuals = [
        pbir_textbox("p5_hdr", 16, 8, 612, 56, "DOANH THU & HÀNH KHÁCH THEO NGÀY (DIM_DATE), 24 GIỜ & NHÀ CUNG CẤP", size="11pt"),
        pbir_slicer("p5_s_yr", 636, 8, 92, 56, "dim_year_month", "Năm", "Năm"),
        pbir_slicer("p5_s_mo", 736, 8, 108, 56, "dim_year_month", "Tên tháng", "Tháng"),
        pbir_slicer("p5_s_bo", 852, 8, 128, 56, "dim_borough", "Quận", "Quận đón"),
        pbir_slicer("p5_s_vn", 988, 8, 134, 56, "dim_vendor", "Nhà cung cấp", "Nhà cung cấp"),
        pbir_slicer("p5_s_hr", 1130, 8, 134, 56, "agg_revenue_location_vendor_hourly", "Giờ trong ngày", "Giờ (0–23h)"),
        pbir_visual(
            "p5_daily", 16, 72, 618, 300,
            vtype="lineClusteredColumnComboChart",
            title="Chuyến, khách và doanh thu theo ngày · Không lọc theo giờ",
            query_state={
                "Category": {
                    "projections": [
                        _proj_col("dim_date", "Năm hiển thị", True),
                        _proj_col("dim_date", "Quý–Năm", True),
                        _proj_col("dim_date", "Tháng–Năm", True),
                        _proj_col("dim_date", "Ngày", True),
                    ]
                },
                "Y": {"projections": [_proj_meas("Số chuyến theo ngày"), _proj_meas("Hành khách theo ngày")]},
                "Y2": {"projections": [_proj_meas("Doanh thu theo ngày")]},
                "Tooltips": {
                    "projections": [
                        _proj_meas("Doanh thu YTD (Ngày)"),
                        _proj_meas("Doanh thu SPLY (Ngày)"),
                        _proj_meas("Tăng trưởng YoY theo ngày (%)"),
                    ]
                },
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Chuyến / Hành khách")}}],
                "y2Axis": [{"properties": {"show": _lit_bool(True), "showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu (USD)")}}],
            },
        ),
        pbir_visual(
            "p5_hourly", 646, 72, 618, 300,
            vtype="columnChart",
            title="Doanh thu theo 24 giờ trong ngày phân tách theo nhà cung cấp",
            query_state={
                "Category": {"projections": [_proj_col("agg_revenue_location_vendor_hourly", "Giờ trong ngày", True)]},
                "Series": {"projections": [_proj_col("dim_vendor", "Nhà cung cấp")]},
                "Y": {"projections": [_proj_meas("Doanh thu theo giờ")]},
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"axisType": _lit_text("Categorical"), "showAxisTitle": _lit_bool(True), "titleText": _lit_text("Giờ trong ngày (0–23h)")}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu (USD)")}}],
            },
        ),
        pbir_visual(
            "p5_tbl", 16, 380, 1248, 314,
            vtype="tableEx",
            title="Bảng tra cứu chi tiết doanh thu theo quận, khu vực đón, nhà cung cấp và giờ cụ thể",
            query_state={
                "Values": {
                    "projections": [
                        _proj_col("dim_borough", "Quận"),
                        _proj_col("agg_revenue_location_vendor_hourly", "Khu vực đón"),
                        _proj_col("dim_vendor", "Nhà cung cấp"),
                        _proj_col("agg_revenue_location_vendor_hourly", "Giờ trong ngày"),
                        _proj_meas("Số chuyến theo giờ"),
                        _proj_meas("Doanh thu theo giờ"),
                        _proj_meas("DT bình quân theo giờ"),
                    ]
                }
            },
            sort_by=("meas", "_Measures", "Doanh thu theo giờ", "Descending"),
        ),
        pbir_narrative_card(
            "p5_narr", 16, 704, 1248, 108,
            "Tóm tắt Trang 5 (Doanh thu Ngày & Giờ)",
            "Tóm tắt Trang 5 — Diễn biến Doanh thu theo Ngày, 24 Giờ & Nhà cung cấp (Tự động theo bộ lọc)",
            font_size=8.5,
        ),
    ]

    # --- PAGE 6: 6. Giám sát ETL & Audit DQ ---
    p6_trips_only_filter = {
        "name": stable_vid("flt:p6_yr_trips_only"),
        "field": _col_field("etl_batch_run", "Bước nạp"),
        "type": "Categorical",
        "filter": {
            "Version": 2,
            "From": [{"Name": "f", "Entity": "etl_batch_run", "Type": 0}],
            "Where": [
                {
                    "Condition": {
                        "In": {
                            "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": "Bước nạp"}}],
                            "Values": [[{"Literal": {"Value": "'stage_trips'"}}]],
                        }
                    }
                }
            ],
        },
        "howCreated": "User",
    }
    p6_visuals = [
        pbir_textbox("p6_hdr", 16, 8, 740, 56, "GIÁM SÁT VẬN HÀNH ETL & KIỂM TOÁN CHẤT LƯỢNG DỮ LIỆU (SEVERITY 1–5)", size="11pt"),
        pbir_slicer("p6_s_yr", 764, 8, 120, 56, "etl_batch_run", "Năm nguồn", "Năm nguồn", filters=[p6_trips_only_filter]),
        pbir_slicer("p6_s_act", 892, 8, 166, 56, "etl_dq_audit_log", "Hành động", "Nhánh (Reject/Suspect)"),
        pbir_slicer("p6_s_grp", 1066, 8, 198, 56, "etl_dq_rules", "Nhóm quy tắc", "Nhóm quy tắc (R/A/F)"),
        pbir_card("p6_k_batches", 16, 72, 240, 68, "Tổng mẻ nạp thành công", "Tệp hiện hành", 19, "#1B4F72"),
        pbir_card("p6_k_raw", 268, 72, 244, 68, "Tổng dòng đọc thô (ETL)", "Tổng dòng đọc thô", 19, "#2563EB"),
        pbir_card("p6_k_clean", 524, 72, 240, 68, "Tỷ lệ dữ liệu sạch (%)", "Tỷ lệ sạch vào DDS", 19, "#0D9488"),
        pbir_card("p6_k_rej", 776, 72, 240, 68, "Dòng cách ly (Reject Sev 4–5)", "Cách ly cứng (Reject 4–5)", 19, "#E11D48"),
        pbir_card("p6_k_sus", 1028, 72, 236, 68, "Lượt nghi ngờ (Suspect Sev 1–3)", "Gắn cờ nghi ngờ (Suspect 1–3)", 19, "#D97706"),
        pbir_visual(
            "p6_bar_rule", 16, 148, 618, 266,
            vtype="clusteredBarChart",
            title="Phân bố lượt phát hiện theo quy tắc DQ & mức độ nghiêm trọng (Severity 1–5)",
            query_state={
                "Category": {"projections": [_proj_col("etl_dq_audit_log", "Mã quy tắc", True)]},
                "Series": {"projections": [_proj_col("etl_dq_audit_log", "Mức độ nghiêm trọng")]},
                "Y": {"projections": [_proj_meas("Lượt vi phạm Audit")]},
            },
            sort_by=("meas", "_Measures", "Lượt vi phạm Audit", "Descending"),
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "labels": [{"properties": {"show": _lit_bool(True)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Số dòng bị ảnh hưởng")}}],
            },
        ),
        pbir_visual(
            "p6_col_ym", 646, 148, 618, 266,
            vtype="columnChart",
            title="Xu hướng cảnh báo DQ theo từng tệp tháng (Reject vs Suspect)",
            query_state={
                "Category": {"projections": [_proj_col("etl_dq_audit_log", "Kỳ tệp", True)]},
                "Series": {"projections": [_proj_col("etl_dq_audit_log", "Hành động")]},
                "Y": {"projections": [_proj_meas("Lượt vi phạm Audit")]},
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"axisType": _lit_text("Categorical"), "showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Số dòng ghi nhận")}}],
            },
        ),
        pbir_visual(
            "p6_tbl_rules", 16, 422, 618, 272,
            vtype="tableEx",
            title="Danh mục quy tắc chất lượng dữ liệu động (etl.dq_rules · Nhóm R/A/F · Severity 1–5)",
            query_state={
                "Values": {
                    "projections": [
                        _proj_col("etl_dq_rules", "Mã quy tắc"),
                        _proj_col("etl_dq_rules", "Mức độ (1–5)"),
                        _proj_col("etl_dq_rules", "Hành động"),
                        _proj_col("etl_dq_rules", "Đang bật"),
                        _proj_meas("Lượt vi phạm Audit"),
                        _proj_col("etl_dq_rules", "Mô tả quy tắc"),
                    ]
                }
            },
            sort_by=("col", "etl_dq_rules", "Mức độ (1–5)", "Descending"),
        ),
        pbir_visual(
            "p6_tbl_batch", 646, 422, 618, 272,
            vtype="tableEx",
            title="Lịch sử nạp theo tệp · Gồm cả các lần nạp lại",
            query_state={
                "Values": {
                    "projections": [
                        _proj_col("etl_batch_run", "Kỳ tệp", display_name="Kỳ"),
                        _proj_col("etl_batch_run", "Bước nạp", display_name="Bước"),
                        _proj_col("etl_batch_run", "Trạng thái", display_name="TT"),
                        _proj_meas("Dòng đọc mẻ", display_name="Đọc thô"),
                        _proj_meas("Dòng nạp sạch mẻ", display_name="Nạp sạch"),
                        _proj_meas("Dòng cách ly mẻ", display_name="Cách ly"),
                        _proj_col("etl_batch_run", "Thời điểm hoàn tất", display_name="Hoàn tất"),
                    ]
                }
            },
            extra_objects={"total": [{"properties": {"totals": _lit_bool(False)}}]},
            sort_by=("col", "etl_batch_run", "Kỳ tệp", "Descending"),
        ),
        pbir_narrative_card(
            "p6_narr", 16, 704, 1248, 108,
            "Tóm tắt Trang 6 (Audit DQ)",
            "Tóm tắt Trang 6 — Giám sát Vận hành ETL & Kiểm toán Chất lượng Dữ liệu (Severity 1–5)",
            font_size=8.5,
        ),
    ]

    # Drill-through configs for Page 4 and Page 5
    p4_dt_filters = [
        {"name": "dt_p4_borough", "field": _col_field("dim_borough", "Quận"), "type": "Categorical", "howCreated": "Drillthrough"},
        {"name": "dt_p4_ym", "field": _col_field("dim_year_month", "Tháng–Năm"), "type": "Categorical", "howCreated": "Drillthrough"},
    ]
    p4_dt_binding = {
        "name": "DrillthroughPage4",
        "type": "Drillthrough",
        "parameters": [
            {"name": "param_p4_borough", "boundFilter": "dt_p4_borough", "fieldExpr": _col_field("dim_borough", "Quận")},
            {"name": "param_p4_ym", "boundFilter": "dt_p4_ym", "fieldExpr": _col_field("dim_year_month", "Tháng–Năm")},
        ],
    }

    p5_dt_filters = [
        {"name": "dt_p5_borough", "field": _col_field("dim_borough", "Quận"), "type": "Categorical", "howCreated": "Drillthrough"},
        {"name": "dt_p5_vendor", "field": _col_field("dim_vendor", "Nhà cung cấp"), "type": "Categorical", "howCreated": "Drillthrough"},
        {"name": "dt_p5_ym", "field": _col_field("dim_year_month", "Tháng–Năm"), "type": "Categorical", "howCreated": "Drillthrough"},
    ]
    p5_dt_binding = {
        "name": "DrillthroughPage5",
        "type": "Drillthrough",
        "parameters": [
            {"name": "param_p5_borough", "boundFilter": "dt_p5_borough", "fieldExpr": _col_field("dim_borough", "Quận")},
            {"name": "param_p5_vendor", "boundFilter": "dt_p5_vendor", "fieldExpr": _col_field("dim_vendor", "Nhà cung cấp")},
            {"name": "param_p5_ym", "boundFilter": "dt_p5_ym", "fieldExpr": _col_field("dim_year_month", "Tháng–Năm")},
        ],
    }

    # --- PAGE 7: 7. Dự báo AI & Bất thường ---
    p7_anom_filter = {
        "name": stable_vid("flt:p7_only_anom"),
        "field": _col_field("ai_daily_forecast_anomaly", "Ngày bất thường"),
        "type": "Categorical",
        "filter": {
            "Version": 2,
            "From": [{"Name": "f", "Entity": "ai_daily_forecast_anomaly", "Type": 0}],
            "Where": [
                {
                    "Condition": {
                        "In": {
                            "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": "Ngày bất thường"}}],
                            "Values": [[{"Literal": {"Value": "true"}}]],
                        }
                    }
                }
            ],
        },
        "howCreated": "User",
    }
    p7_visuals = [
        pbir_textbox(
            "p7_hdr", 16, 8, 748, 56,
            "DỰ BÁO AI 30 NGÀY ĐẦU 2026 (ML) & PHÁT HIỆN BẤT THƯỜNG",
            size="10.5pt",
            subtitle="Ridge mùa vụ + AR Lags · IsolationForest + Z-score · 18 Tóm tắt Gemini 3.5 Flash-Lite",
        ),
        pbir_slicer("p7_s_geo", 772, 8, 236, 56, "ai_daily_forecast_anomaly", "Quận dự báo", "Phạm vi địa lý"),
        pbir_slicer("p7_s_typ", 1016, 8, 248, 56, "ai_daily_forecast_anomaly", "Loại bản ghi", "Giai đoạn dữ liệu"),
        pbir_card("p7_k_rev", 16, 72, 304, 68, "Dự báo DT 30 ngày 01/2026", "Dự báo Doanh thu 30 ngày 01/2026", 19, "#0D9488"),
        pbir_card("p7_k_trp", 332, 72, 304, 68, "Dự báo Chuyến 30 ngày 01/2026", "Dự báo Số chuyến 30 ngày 01/2026", 19, "#1B4F72"),
        pbir_card("p7_k_map", 648, 72, 304, 68, "Sai số Backtest Q4 (wMAPE %)", "Sai số Backtest Q4 (wMAPE · 1-step)", 19, "#D97706"),
        pbir_card("p7_k_anm", 964, 72, 300, 68, "Số ngày bất thường (AI)", "Ngày biến động bất thường (2024–2025)", 19, "#E11D48"),
        pbir_visual(
            "p7_line", 16, 148, 1248, 256,
            vtype="lineChart",
            title="So sánh Doanh thu Thực tế (2024–2025) & Đường Dự báo ML (30 ngày đầu 2026 · Dải sai số ~90% trong Tooltip)",
            query_state={
                "Category": {"projections": [_proj_col("ai_daily_forecast_anomaly", "Ngày", True)]},
                "Y": {
                    "projections": [
                        _proj_meas("Doanh thu thực tế (AI)"),
                        _proj_meas("Doanh thu dự báo (AI)"),
                    ]
                },
                "Tooltips": {
                    "projections": [
                        _proj_meas("Biên dưới dự báo (90%)"),
                        _proj_meas("Biên trên dự báo (90%)"),
                    ]
                },
            },
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu ngày (USD)")}}],
            },
        ),
        pbir_visual(
            "p7_tbl_anom", 16, 412, 670, 282,
            vtype="tableEx",
            title="Danh sách Ngày Biến động Bất thường (IsolationForest + Z-score · Đã loại giao dịch lỗi F04)",
            query_state={
                "Values": {
                    "projections": [
                        _proj_col("ai_daily_forecast_anomaly", "Ngày", display_name="Ngày"),
                        _proj_col("ai_daily_forecast_anomaly", "Quận dự báo", display_name="Khu vực"),
                        _proj_meas("Doanh thu thực tế (AI)", display_name="DT thực"),
                        _proj_meas("Doanh thu dự báo (AI)", display_name="DT dự báo"),
                        _proj_meas("Chuyến thực tế (AI)", display_name="Chuyến"),
                        _proj_col("ai_daily_forecast_anomaly", "Chỉ số Z-score", display_name="Z"),
                        _proj_col("ai_daily_forecast_anomaly", "Nguyên nhân bất thường", display_name="Nguyên nhân"),
                    ]
                }
            },
            filters=[p7_anom_filter],
            sort_by=("col", "ai_daily_forecast_anomaly", "Ngày", "Descending"),
        ),
        pbir_visual(
            "p7_tbl_ai", 698, 412, 566, 282,
            vtype="tableEx",
            title="Kho Tóm tắt Điều hành AI (18 lát cắt Toàn NYC & 5 Quận · Không lọc theo slicer)",
            query_state={
                "Values": {
                    "projections": [
                        _proj_col("ai_executive_summary", "Năm lát cắt"),
                        _proj_col("ai_executive_summary", "Quận lát cắt"),
                        _proj_col("ai_executive_summary", "Chế độ sinh AI"),
                        _proj_col("ai_executive_summary", "Nhận định AI (Grounded)"),
                    ]
                }
            },
        ),
        pbir_narrative_card(
            "p7_narr", 16, 704, 1248, 108,
            "Tóm tắt Trang 7 (Dự báo AI)",
            "Tóm tắt Trang 7 — Dự báo Doanh thu 30 Ngày Đầu 2026 & Phát hiện Bất thường (Tự động theo địa bàn)",
            font_size=8.5,
        ),
        pbir_action_button(
            "p7_ai_btn", 1054, 710, 202, 24,
            "Hỏi đáp sâu với Gemini AI ↗",
            "http://localhost:8501",
            "Mở ứng dụng web Hỏi–Đáp Gemini AI Copilot (Streamlit: http://localhost:8501)",
        ),
    ]

    return [
        {"name": "ReportSection01", "displayName": "1. Tổng quan vận hành", "visuals": p1_visuals},
        {"name": "ReportSection02", "displayName": "2. Bản đồ GIS & Thời gian", "visuals": p2_visuals},
        {"name": "ReportSection03", "displayName": "3. Thanh toán & Dịch vụ", "visuals": p3_visuals},
        {"name": "ReportSection04", "displayName": "4. Phân tích chuyên sâu", "visuals": p4_visuals, "filterConfig": {"filters": p4_dt_filters}, "pageBinding": p4_dt_binding},
        {"name": "ReportSection05", "displayName": "5. Doanh thu Ngày & Giờ", "visuals": p5_visuals, "filterConfig": {"filters": p5_dt_filters}, "pageBinding": p5_dt_binding},
        {"name": "ReportSection06", "displayName": "6. Giám sát ETL & Audit DQ", "visuals": p6_visuals},
        {"name": "ReportSection07", "displayName": "7. Dự báo AI & Bất thường", "visuals": p7_visuals},
    ]


def write_pbir_report(pages: list[dict[str, Any]]) -> int:
    REPORT_DEF.mkdir(parents=True, exist_ok=True)

    # Remove legacy report.json at Report root if present
    legacy_report = REPORT_DIR / "report.json"
    if legacy_report.exists():
        legacy_report.unlink()

    # Keep definition.pbir at v4.0
    (REPORT_DIR / "definition.pbir").write_text(
        json.dumps(
            {
                "version": "4.0",
                "datasetReference": {"byPath": {"path": "../NYC_Taxi_BI_Nhom08.SemanticModel"}},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Clean old pages directory and rewrite cleanly
    if PAGES_DIR.exists():
        shutil.rmtree(PAGES_DIR)
    PAGES_DIR.mkdir(parents=True, exist_ok=True)

    (PAGES_DIR / "pages.json").write_text(
        json.dumps(
            {
                "$schema": PAGES_META_SCHEMA,
                "pageOrder": [p["name"] for p in pages],
                "activePageName": pages[0]["name"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    total_visuals = 0
    for p in pages:
        pdir = PAGES_DIR / p["name"]
        vdir = pdir / "visuals"
        vdir.mkdir(parents=True, exist_ok=True)
        page_json: dict[str, Any] = {
            "$schema": PAGE_SCHEMA,
            "name": p["name"],
            "displayName": p["displayName"],
            "displayOption": "FitToPage",
            "height": 820,
            "width": 1280,
        }
        if p.get("filterConfig"):
            page_json["filterConfig"] = p["filterConfig"]
        if p.get("pageBinding"):
            page_json["pageBinding"] = p["pageBinding"]
        (pdir / "page.json").write_text(json.dumps(page_json, indent=2, ensure_ascii=False), encoding="utf-8")

        for idx, vis in enumerate(p["visuals"]):
            z_val = idx * 1000
            vis["position"]["z"] = z_val
            vis["position"]["tabOrder"] = z_val
            vsub = vdir / vis["name"]
            vsub.mkdir(parents=True, exist_ok=True)
            (vsub / "visual.json").write_text(json.dumps(vis, indent=2, ensure_ascii=False), encoding="utf-8")
            total_visuals += 1

    return total_visuals


def write_synced_dax_reference(tables: list[dict[str, Any]]) -> int:
    """Keep dashboards/dax/nyc_taxi_measures.dax 100% synchronized with _Measures.tmdl."""
    meas_tbl = next(t for t in tables if t["name"] == "_Measures")
    measures = meas_tbl["measures"]

    lines = [
        "/* ==============================================================================",
        "   BỘ CÔNG THỨC DAX CHUẨN — NYC YELLOW TAXI BI 2024–2025 (NHÓM 08 - CSC12107)",
        "   ĐỒNG BỘ TỰ ĐỘNG 100% VỚI _Measures.tmdl (scripts/build_powerbi_project.py)",
        "   Nguồn dữ liệu: 22 tệp xuất trong data/exports/parquet/ (Parquet ZSTD + GIS + AI)",
        "   Lưu ý: Power Query đã lọc sẵn mức lá (leaf grain) trên các bảng OLAP Cube,",
        "          Dim_Date đã lọc DateKey 20240101..20251231 & bật Mark as Date Table.",
        "   ============================================================================== */",
        "",
    ]
    current_folder = None
    for m in measures:
        if m["displayFolder"] != current_folder:
            current_folder = m["displayFolder"]
            lines.append(f"/* ------------------------------------------------------------------------------")
            lines.append(f"   {current_folder.upper()}")
            lines.append(f"   ------------------------------------------------------------------------------ */")
            lines.append("")
        if m.get("doc"):
            lines.append(f"// {m['doc']}")
        lines.append(f"{m['name']} =")
        lines.append(m["expression"])
        lines.append(f"// Format: {m['formatString']}")
        lines.append("")

    DAX_REF_PATH.parent.mkdir(parents=True, exist_ok=True)
    DAX_REF_PATH.write_text("\n".join(lines), encoding="utf-8")
    return len(measures)


def main() -> int:
    tables, rels = build_semantic_model_spec()
    write_tmdl_semantic_model(tables, rels)

    pages = build_6_pages_pbir()
    total_visuals = write_pbir_report(pages)

    total_measures = write_synced_dax_reference(tables)

    print(f"[PASS] Built Native v4.2 TMDL + v4.0 PBIR Power BI Project: {(PBI_DIR / 'NYC_Taxi_BI_Nhom08.pbip').relative_to(ROOT).as_posix()}")
    print(f"  - SemanticModel (TMDL v4.2): {len(tables)} tables (0 LocalDateTable, dim_date Mark as Date Table), {len(rels)} relationships, {total_measures} Vietnamese DAX measures")
    print(f"  - Report (PBIR v4.0): {len(pages)} pages (Drill-through on Page 4 & 5 + Page 6 Audit DQ + Page 7 AI Forecast), {total_visuals} visuals")
    print(f"  - Synced DAX reference: {DAX_REF_PATH.relative_to(ROOT).as_posix()} ({total_measures} measures)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
