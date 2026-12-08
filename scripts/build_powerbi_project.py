"""Build an executive-grade, zero-defect Power BI Project (.pbip) for NYC Yellow Taxi BI 2024-2025:
  dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip
  - True RegisteredResources customTheme (NYC_Taxi_Executive_Theme.json) so Power BI applies:
      * Cohesive, colorblind-safe NYC Taxi palette (Navy #1B365D, Gold #E69F00, Teal #008080, Coral #D55E00)
      * 100% Vietnamese-safe Segoe UI typography (replaces DIN everywhere!)
      * Crisp soft-slate canvas (#F4F6F9) with white rounded cards (#FFFFFF)
  - 100% consistent natural Vietnamese across all 11 tables, 52 measures, 5 pages, and 49 visuals
  - Explicit axis types (Categorical vs Continuous), non-truncating legends, clean axis titles, zero overflow
"""
from __future__ import annotations

import json
import subprocess
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PBI_DIR = ROOT / "dashboards" / "powerbi"
EXPORT_DIR_WIN = str((ROOT / "data" / "exports" / "parquet").resolve())
MODEL_DIR = PBI_DIR / "NYC_Taxi_BI_Nhom08.SemanticModel"
REPORT_DIR = PBI_DIR / "NYC_Taxi_BI_Nhom08.Report"
BASE_THEME_PATH = REPORT_DIR / "StaticResources" / "SharedResources" / "BaseThemes" / "CY26SU11.json"
CUSTOM_THEME_NAME = "NYC_Taxi_Executive_Theme.json"
CUSTOM_THEME_PATH = REPORT_DIR / "StaticResources" / "RegisteredResources" / CUSTOM_THEME_NAME


def uid() -> str:
    return uuid.uuid4().hex[:20]


def make_col(
    name: str,
    dtype: str,
    source_col: str | None = None,
    fmt: str | None = None,
    summarize: str = "none",
    data_cat: str | None = None,
    sort_by: str | None = None,
    hidden: bool = False,
) -> dict[str, Any]:
    col: dict[str, Any] = {
        "name": name,
        "dataType": dtype,
        "sourceColumn": source_col or name,
        "summarizeBy": summarize,
    }
    if fmt:
        col["formatString"] = fmt
    if data_cat:
        col["dataCategory"] = data_cat
    if sort_by:
        col["sortByColumn"] = sort_by
    if hidden:
        col["isHidden"] = True
    return col


def make_m_parquet_partition(
    table_name: str,
    filename: str,
    filter_expr: str | None = None,
    add_ym_key: bool = False,
    extra_m: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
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

    steps = ["let"]
    for idx, line in enumerate(assigns):
        steps.append(line + ("," if idx < len(assigns) - 1 else ""))
    steps.append("in")
    steps.append(f"    {prev}")
    return {
        "name": table_name,
        "mode": "import",
        "source": {"type": "m", "expression": steps},
    }


def make_measure(name: str, expr: str, fmt: str = "#,0", folder: str = "01. Chỉ tiêu chính") -> dict[str, Any]:
    return {
        "name": name,
        "expression": [ln for ln in expr.strip().splitlines()],
        "formatString": fmt,
        "displayFolder": folder,
    }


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


def build_model_bim() -> dict[str, Any]:
    # --- 1. dim_year_month ---
    t_dim_ym = {
        "name": "dim_year_month",
        "columns": [
            make_col("year_month_key", "int64", hidden=True),
            make_col("Năm", "int64", source_col="year"),
            make_col("Năm hiển thị", "string", source_col="year_label_vi", sort_by="Năm"),
            make_col("Tháng", "int64", source_col="month"),
            make_col("Tháng–Năm", "string", source_col="year_month", sort_by="year_month_key"),
            make_col("Tên tháng", "string", source_col="month_name_vi", sort_by="Tháng"),
            make_col("Tháng ngắn", "string", source_col="month_short_vi", sort_by="Tháng"),
            make_col("Quý", "string", source_col="quarter_name"),
            make_col("yq_order", "int64", source_col="yq_order", hidden=True),
            make_col("Quý–Năm", "string", source_col="year_quarter_vi", sort_by="yq_order"),
            make_col("Số quý", "int64", source_col="quarter", hidden=True),
        ],
        "partitions": [
            make_m_parquet_partition(
                "dim_year_month",
                "dim_year_month.parquet",
                extra_m=[
                    ("AddedYearLbl", 'Table.AddColumn({prev}, "year_label_vi", each "Năm " & Text.From([year]), type text)'),
                    ("AddedMonthVi", 'Table.AddColumn({prev}, "month_name_vi", each "Tháng " & Text.From([month]), type text)'),
                    ("AddedMonthShort", 'Table.AddColumn({prev}, "month_short_vi", each "T" & Text.From([month]), type text)'),
                    ("AddedYQOrd", 'Table.AddColumn({prev}, "yq_order", each Int64.From([year]) * 10 + Int64.From([quarter]), Int64.Type)'),
                    ("AddedYQVi", 'Table.AddColumn({prev}, "year_quarter_vi", each Text.From([year]) & "-" & Text.From([quarter_name]), type text)'),
                ],
            )
        ],
    }

    # --- 2. dim_location ---
    t_dim_loc = {
        "name": "dim_location",
        "columns": [
            make_col("LocationKey", "int64", hidden=True),
            make_col("Mã khu vực", "int64", source_col="LocationID"),
            make_col("Quận", "string", source_col="borough_vi"),
            make_col("Khu vực", "string", source_col="Zone"),
            make_col("Phân vùng dịch vụ", "string", source_col="ServiceZone"),
            make_col("Có đa giác bản đồ", "boolean", source_col="HasPolygonGeometry"),
            make_col("Vĩ độ", "double", source_col="centroid_lat", data_cat="Latitude", summarize="average"),
            make_col("Kinh độ", "double", source_col="centroid_lon", data_cat="Longitude", summarize="average"),
        ],
        "partitions": [
            make_m_parquet_partition(
                "dim_location",
                "dim_location.parquet",
                extra_m=[("AddedBoroughVi", _borough_vi_m("Borough", "borough_vi"))],
            )
        ],
    }

    # --- 3. cube_trip_revenue ---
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
            make_col("date_level", "string", hidden=True),
            make_col("Năm", "int64", source_col="year", hidden=True),
            make_col("Quý", "int64", source_col="quarter", hidden=True),
            make_col("Tháng", "int64", source_col="month", hidden=True),
            make_col("year_month_key", "int64", hidden=True),
            make_col("location_level", "string", hidden=True),
            make_col("Quận", "string", source_col="borough_vi"),
            make_col("Mã khu vực đón", "int64", source_col="pickup_location_id"),
            make_col("Khu vực đón", "string", source_col="pickup_zone"),
            make_col("Nhà cung cấp", "string", source_col="vendor_abbr"),
            make_col("Hình thức thanh toán", "string", source_col="payment_vi"),
            make_col("grouping_id", "int64", hidden=True),
            make_col("trip_count", "int64", summarize="sum", hidden=True),
            make_col("valid_kpi_trips", "int64", summarize="sum", hidden=True),
            make_col("passenger_valid_trips", "int64", summarize="sum", hidden=True),
            make_col("recorded_passengers", "double", summarize="sum", hidden=True),
            make_col("missing_passenger_trips", "int64", summarize="sum", hidden=True),
            make_col("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("fare_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("congestion_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("airport_fee_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("cbd_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("distance_valid_trips", "int64", summarize="sum", hidden=True),
            make_col("duration_valid_trips", "int64", summarize="sum", hidden=True),
            make_col("total_amount_sum", "double", summarize="sum", hidden=True),
            make_col("gross_total_amount_sum", "double", summarize="sum", hidden=True),
            make_col("fare_amount_sum", "double", summarize="sum", hidden=True),
            make_col("tip_amount_sum", "double", summarize="sum", hidden=True),
            make_col("tolls_amount_sum", "double", summarize="sum", hidden=True),
            make_col("extra_sum", "double", summarize="sum", hidden=True),
            make_col("mta_tax_sum", "double", summarize="sum", hidden=True),
            make_col("improvement_surcharge_sum", "double", summarize="sum", hidden=True),
            make_col("congestion_surcharge_sum", "double", summarize="sum", hidden=True),
            make_col("airport_fee_sum", "double", summarize="sum", hidden=True),
            make_col("cbd_congestion_fee_sum", "double", summarize="sum", hidden=True),
            make_col("trip_distance_sum", "double", summarize="sum", hidden=True),
            make_col("duration_minutes_sum", "double", summarize="sum", hidden=True),
        ],
        "partitions": [
            make_m_parquet_partition(
                "cube_trip_revenue",
                "cube_trip_revenue.parquet",
                filter_expr='[date_level] = "Month" and [location_level] = "Zone" and [vendor_abbr] <> "ALL" and [payment_type_name] <> "ALL"',
                add_ym_key=True,
                extra_m=[
                    ("AddedPayVi", pay_vi_expr),
                    ("AddedBoroughVi", _borough_vi_m("pickup_borough", "borough_vi")),
                ],
            )
        ],
    }

    # --- 4. cube_pickup_dropoff_time ---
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
            make_col("Vai trò", "string", source_col="role_vi"),
            make_col("date_level", "string", hidden=True),
            make_col("Năm", "int64", source_col="year", hidden=True),
            make_col("Quý", "int64", source_col="quarter", hidden=True),
            make_col("Tháng", "int64", source_col="month", hidden=True),
            make_col("year_month_key", "int64", hidden=True),
            make_col("Ngày", "dateTime", source_col="full_date", fmt="yyyy-MM-dd", hidden=True),
            make_col("day_of_week_iso", "int64", hidden=True),
            make_col("Thứ trong tuần", "string", source_col="day_name_vi", sort_by="day_of_week_iso"),
            make_col("Loại ngày", "string", source_col="day_type_vi"),
            make_col("tod_order", "int64", hidden=True),
            make_col("Khung giờ", "string", source_col="tod_vi", sort_by="tod_order"),
            make_col("Giờ trong ngày", "int64", source_col="hour"),
            make_col("grouping_id", "int64", hidden=True),
            make_col("event_count", "int64", summarize="sum", hidden=True),
            make_col("passenger_valid_events", "int64", summarize="sum", hidden=True),
            make_col("recorded_passengers", "double", summarize="sum", hidden=True),
            make_col("missing_passenger_events", "int64", summarize="sum", hidden=True),
            make_col("total_amount_nonnull_events", "int64", summarize="sum", hidden=True),
            make_col("total_amount_sum", "double", summarize="sum", hidden=True),
        ],
        "partitions": [
            make_m_parquet_partition(
                "cube_pickup_dropoff_time",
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
            )
        ],
    }

    # --- 5. cube_passenger_rate ---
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
            make_col("date_level", "string", hidden=True),
            make_col("Năm", "int64", source_col="year", hidden=True),
            make_col("Tháng", "int64", source_col="month", hidden=True),
            make_col("year_month_key", "int64", hidden=True),
            make_col("pax_order", "int64", hidden=True),
            make_col("Nhóm hành khách", "string", source_col="pax_vi", sort_by="pax_order"),
            make_col("Biểu giá cước", "string", source_col="rate_vi"),
            make_col("dist_order", "int64", hidden=True),
            make_col("Phân mức cự ly", "string", source_col="dist_vi", sort_by="dist_order"),
            make_col("grouping_id", "int64", hidden=True),
            make_col("trip_count", "int64", summarize="sum", hidden=True),
            make_col("tip_eligible_trips", "int64", summarize="sum", hidden=True),
            make_col("tip_pct_sum", "double", summarize="sum", hidden=True),
            make_col("speed_eligible_trips", "int64", summarize="sum", hidden=True),
            make_col("speed_mph_sum", "double", summarize="sum", hidden=True),
            make_col("distance_valid_trips", "int64", summarize="sum", hidden=True),
            make_col("trip_distance_sum", "double", summarize="sum", hidden=True),
            make_col("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("total_amount_sum", "double", summarize="sum", hidden=True),
        ],
        "partitions": [
            make_m_parquet_partition(
                "cube_passenger_rate",
                "cube_passenger_rate.parquet",
                filter_expr='[date_level] = "Month" and [passenger_group_name] <> "ALL" and [rate_code_name] <> "ALL" and [trip_distance_bucket] <> "ALL"',
                add_ym_key=True,
                extra_m=[
                    ("AddedRateVi", rate_vi_expr),
                    ("AddedDistVi", dist_vi_expr),
                    ("AddedDistOrd", dist_ord_expr),
                    ("AddedPaxVi", pax_vi_expr),
                    ("AddedPaxOrd", pax_ord_expr),
                ],
            )
        ],
    }

    # --- 6. agg_revenue_daily_borough_vendor ---
    t_agg_daily = {
        "name": "agg_revenue_daily_borough_vendor",
        "columns": [
            make_col("Năm", "int64", source_col="year", hidden=True),
            make_col("Tháng", "int64", source_col="month", hidden=True),
            make_col("year_month_key", "int64", hidden=True),
            make_col("Ngày", "dateTime", source_col="full_date", fmt="yyyy-MM-dd"),
            make_col("Quận", "string", source_col="borough_vi"),
            make_col("Nhà cung cấp", "string", source_col="vendor_abbr"),
            make_col("trip_count", "int64", summarize="sum", hidden=True),
            make_col("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("total_amount_sum", "double", summarize="sum", hidden=True),
            make_col("gross_total_amount_sum", "double", summarize="sum", hidden=True),
            make_col("fare_amount_sum", "double", summarize="sum", hidden=True),
        ],
        "partitions": [
            make_m_parquet_partition(
                "agg_revenue_daily_borough_vendor",
                "agg_revenue_daily_borough_vendor.parquet",
                add_ym_key=True,
                extra_m=[("AddedBoroughVi", _borough_vi_m("pickup_borough", "borough_vi"))],
            )
        ],
    }

    # --- 7. agg_revenue_location_vendor_hourly ---
    t_agg_hourly = {
        "name": "agg_revenue_location_vendor_hourly",
        "columns": [
            make_col("Năm", "int64", source_col="year", hidden=True),
            make_col("Tháng", "int64", source_col="month", hidden=True),
            make_col("year_month_key", "int64", hidden=True),
            make_col("Quận", "string", source_col="borough_vi"),
            make_col("Mã khu vực đón", "int64", source_col="pickup_location_id"),
            make_col("Khu vực đón", "string", source_col="pickup_zone"),
            make_col("Nhà cung cấp", "string", source_col="vendor_abbr"),
            make_col("Khung giờ", "string", source_col="tod_vi"),
            make_col("Giờ trong ngày", "int64", source_col="hour"),
            make_col("trip_count", "int64", summarize="sum", hidden=True),
            make_col("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("total_amount_sum", "double", summarize="sum", hidden=True),
            make_col("gross_total_amount_sum", "double", summarize="sum", hidden=True),
            make_col("fare_amount_sum", "double", summarize="sum", hidden=True),
        ],
        "partitions": [
            make_m_parquet_partition(
                "agg_revenue_location_vendor_hourly",
                "agg_revenue_location_vendor_hourly.parquet",
                add_ym_key=True,
                extra_m=[
                    ("AddedBoroughVi", _borough_vi_m("pickup_borough", "borough_vi")),
                    ("AddedTodVi", _tod_vi_m("time_of_day", "tod_vi")),
                ],
            )
        ],
    }

    # --- 8. agg_routes_monthly ---
    t_agg_routes = {
        "name": "agg_routes_monthly",
        "columns": [
            make_col("Năm", "int64", source_col="year", hidden=True),
            make_col("Tháng", "int64", source_col="month", hidden=True),
            make_col("year_month_key", "int64", hidden=True),
            make_col("Mã khu vực đón", "int64", source_col="pickup_location_id", hidden=True),
            make_col("Quận đón", "string", source_col="pu_borough_vi"),
            make_col("Khu vực đón", "string", source_col="pickup_zone"),
            make_col("Mã khu vực trả", "int64", source_col="dropoff_location_id", hidden=True),
            make_col("Quận trả", "string", source_col="do_borough_vi"),
            make_col("Khu vực trả", "string", source_col="dropoff_zone"),
            make_col("Tuyến đường (Đón → Trả)", "string", source_col="route_label"),
            make_col("route_trip_count", "int64", summarize="sum", hidden=True),
            make_col("total_amount_nonnull_trips", "int64", summarize="sum", hidden=True),
            make_col("route_total_revenue", "double", summarize="sum", hidden=True),
        ],
        "partitions": [
            make_m_parquet_partition(
                "agg_routes_monthly",
                "agg_routes_monthly.parquet",
                add_ym_key=True,
                extra_m=[
                    ("AddedPuBoroVi", _borough_vi_m("pickup_borough", "pu_borough_vi")),
                    ("AddedDoBoroVi", _borough_vi_m("dropoff_borough", "do_borough_vi")),
                    ("AddedRoute", 'Table.AddColumn({prev}, "route_label", each Text.From([pickup_zone]) & " → " & Text.From([dropoff_zone]), type text)'),
                ],
            )
        ],
    }

    # --- 9. agg_zone_spatial ---
    t_agg_spatial = {
        "name": "agg_zone_spatial",
        "columns": [
            make_col("Năm", "int64", source_col="year", hidden=True),
            make_col("Tháng", "int64", source_col="month", hidden=True),
            make_col("year_month_key", "int64", hidden=True),
            make_col("Mã khu vực", "int64", source_col="LocationID"),
            make_col("Quận", "string", source_col="borough_vi"),
            make_col("Khu vực", "string", source_col="Zone"),
            make_col("Có đa giác bản đồ", "boolean", source_col="HasPolygonGeometry"),
            make_col("pickup_count", "int64", summarize="sum", hidden=True),
            make_col("dropoff_count", "int64", summarize="sum", hidden=True),
            make_col("pickup_revenue", "double", summarize="sum", hidden=True),
            make_col("Vĩ độ", "double", source_col="centroid_lat", data_cat="Latitude", summarize="average"),
            make_col("Kinh độ", "double", source_col="centroid_lon", data_cat="Longitude", summarize="average"),
        ],
        "partitions": [
            make_m_parquet_partition(
                "agg_zone_spatial",
                "agg_zone_spatial.parquet",
                filter_expr="[year] >= 2024 and [year] <= 2025",
                add_ym_key=False,
                extra_m=[("AddedBoroughVi", _borough_vi_m("Borough", "borough_vi"))],
            )
        ],
    }

    # --- 10. _Measures (100% natural Vietnamese business labels) ---
    measures = [
        make_measure("Số chuyến", "SUM(cube_trip_revenue[trip_count])", "#,0", "01. Chỉ tiêu chính"),
        make_measure("Doanh thu thực (USD)", "SUM(cube_trip_revenue[total_amount_sum])", "$#,0.00", "01. Chỉ tiêu chính"),
        make_measure("Doanh thu quận (USD)", "SUM(cube_trip_revenue[total_amount_sum])", "$#,0", "01. Chỉ tiêu chính"),
        make_measure("Doanh thu gộp (USD)", "SUM(cube_trip_revenue[gross_total_amount_sum])", "$#,0.00", "01. Chỉ tiêu chính"),
        make_measure("Lượt hành khách", "SUM(cube_trip_revenue[recorded_passengers])", "#,0", "01. Chỉ tiêu chính"),
        make_measure("Chuyến thiếu số khách", "SUM(cube_trip_revenue[missing_passenger_trips])", "#,0", "01. Chỉ tiêu chính"),
        make_measure("Tỷ lệ khuyết hành khách", "DIVIDE([Chuyến thiếu số khách], [Số chuyến], 0)", "0.00%", "01. Chỉ tiêu chính"),
        make_measure("Doanh thu BQ/chuyến", "DIVIDE([Doanh thu thực (USD)], SUM(cube_trip_revenue[total_amount_nonnull_trips]), BLANK())", "$#,0.00", "01. Chỉ tiêu chính"),
        make_measure("Tỷ trọng thanh toán", "DIVIDE([Số chuyến], CALCULATE([Số chuyến], REMOVEFILTERS(cube_trip_revenue[Hình thức thanh toán])), 0)", "0.00%", "01. Chỉ tiêu chính"),
        # 02. Spatial & Temporal
        make_measure(
            "Lượt theo giờ",
            'VAR _role = SELECTEDVALUE(cube_pickup_dropoff_time[Vai trò], "Đón khách")\nRETURN CALCULATE(\n    SUM(cube_pickup_dropoff_time[event_count]),\n    cube_pickup_dropoff_time[Vai trò] = _role,\n    KEEPFILTERS(NOT ISBLANK(cube_pickup_dropoff_time[Giờ trong ngày])),\n    KEEPFILTERS(cube_pickup_dropoff_time[Khung giờ] <> "ALL"),\n    KEEPFILTERS(cube_pickup_dropoff_time[Loại ngày] <> "ALL")\n)',
            "#,0",
            "02. Không gian & Thời gian",
        ),
        make_measure(
            "Lượt đón & trả",
            'VAR _role = SELECTEDVALUE(cube_pickup_dropoff_time[Vai trò], "Đón khách")\nRETURN CALCULATE(\n    SUM(cube_pickup_dropoff_time[event_count]),\n    cube_pickup_dropoff_time[Vai trò] = _role,\n    KEEPFILTERS(NOT ISBLANK(cube_pickup_dropoff_time[day_of_week_iso])),\n    KEEPFILTERS(cube_pickup_dropoff_time[Khung giờ] <> "ALL"),\n    ISBLANK(cube_pickup_dropoff_time[Giờ trong ngày])\n)',
            "#,0",
            "02. Không gian & Thời gian",
        ),
        make_measure("Doanh thu theo ngày", "SUM(agg_revenue_daily_borough_vendor[total_amount_sum])", "$#,0.00", "02. Không gian & Thời gian"),
        make_measure("Số chuyến theo ngày", "SUM(agg_revenue_daily_borough_vendor[trip_count])", "#,0", "02. Không gian & Thời gian"),
        make_measure("Doanh thu theo giờ", "SUM(agg_revenue_location_vendor_hourly[total_amount_sum])", "$#,0.00", "02. Không gian & Thời gian"),
        make_measure("Số chuyến theo giờ", "SUM(agg_revenue_location_vendor_hourly[trip_count])", "#,0", "02. Không gian & Thời gian"),
        make_measure("DT bình quân theo giờ", "DIVIDE([Doanh thu theo giờ], SUM(agg_revenue_location_vendor_hourly[total_amount_nonnull_trips]), BLANK())", "$#,0.00", "02. Không gian & Thời gian"),
        make_measure("Lượt đón khu vực", "SUM(agg_zone_spatial[pickup_count])", "#,0", "02. Không gian & Thời gian"),
        make_measure("Lượt trả khu vực", "SUM(agg_zone_spatial[dropoff_count])", "#,0", "02. Không gian & Thời gian"),
        make_measure("Doanh thu khu vực", "SUM(agg_zone_spatial[pickup_revenue])", "$#,0.00", "02. Không gian & Thời gian"),
        make_measure("Lượt đón ngoài bản đồ", "CALCULATE([Lượt đón khu vực], agg_zone_spatial[Có đa giác bản đồ] = FALSE())", "#,0", "02. Không gian & Thời gian"),
        # 03. Routes & Segments
        make_measure("Lượt di chuyển", "SUM(agg_routes_monthly[route_trip_count])", "#,0", "03. Tuyến & Dịch vụ"),
        make_measure("Doanh thu tuyến", "SUM(agg_routes_monthly[route_total_revenue])", "$#,0.00", "03. Tuyến & Dịch vụ"),
        make_measure("Bình quân/chuyến", "DIVIDE([Doanh thu tuyến], SUM(agg_routes_monthly[total_amount_nonnull_trips]), BLANK())", "$#,0.00", "03. Tuyến & Dịch vụ"),
        make_measure("Sản lượng chuyến", "SUM(cube_passenger_rate[trip_count])", "#,0", "03. Tuyến & Dịch vụ"),
        make_measure("Chuyến tính Tip", "SUM(cube_passenger_rate[tip_eligible_trips])", "#,0", "03. Tuyến & Dịch vụ"),
        make_measure("Tip TB (Thẻ)", "DIVIDE(SUM(cube_passenger_rate[tip_pct_sum]), [Chuyến tính Tip], BLANK()) / 100.0", "0.00%", "03. Tuyến & Dịch vụ"),
        make_measure("Chuyến tính Tốc độ", "SUM(cube_passenger_rate[speed_eligible_trips])", "#,0", "03. Tuyến & Dịch vụ"),
        make_measure("Tốc độ TB (mph)", "DIVIDE(SUM(cube_passenger_rate[speed_mph_sum]), [Chuyến tính Tốc độ], BLANK())", "0.00", "03. Tuyến & Dịch vụ"),
        # 04. Root-Cause AR-02, AR-03, AR-04
        make_measure("Doanh thu Tháng 5", "CALCULATE([Doanh thu thực (USD)], REMOVEFILTERS(dim_year_month[Tháng], dim_year_month[Tháng–Năm], dim_year_month[Tên tháng], dim_year_month[Tháng ngắn]), dim_year_month[Tháng] = 5)", "$#,0.00", "04. Phân tích chuyên sâu"),
        make_measure("Doanh thu Tháng 6", "CALCULATE([Doanh thu thực (USD)], REMOVEFILTERS(dim_year_month[Tháng], dim_year_month[Tháng–Năm], dim_year_month[Tên tháng], dim_year_month[Tháng ngắn]), dim_year_month[Tháng] = 6)", "$#,0.00", "04. Phân tích chuyên sâu"),
        make_measure("Số chuyến Tháng 5", "CALCULATE([Số chuyến], REMOVEFILTERS(dim_year_month[Tháng], dim_year_month[Tháng–Năm], dim_year_month[Tên tháng], dim_year_month[Tháng ngắn]), dim_year_month[Tháng] = 5)", "#,0", "04. Phân tích chuyên sâu"),
        make_measure("Số chuyến Tháng 6", "CALCULATE([Số chuyến], REMOVEFILTERS(dim_year_month[Tháng], dim_year_month[Tháng–Năm], dim_year_month[Tên tháng], dim_year_month[Tháng ngắn]), dim_year_month[Tháng] = 6)", "#,0", "04. Phân tích chuyên sâu"),
        make_measure("Mức chênh lệch (T6 − T5)", "[Doanh thu Tháng 6] - [Doanh thu Tháng 5]", "$+#,0.00;-$#,0.00;$0.00", "04. Phân tích chuyên sâu"),
        make_measure("Tác động từ lượng chuyến", "VAR _q5 = [Số chuyến Tháng 5]\nVAR _q6 = [Số chuyến Tháng 6]\nVAR _p5 = DIVIDE([Doanh thu Tháng 5], _q5)\nRETURN (_q6 - _q5) * _p5", "$+#,0.00;-$#,0.00;$0.00", "04. Phân tích chuyên sâu"),
        make_measure("Tác động từ giá bình quân", "VAR _q5 = [Số chuyến Tháng 5]\nVAR _p5 = DIVIDE([Doanh thu Tháng 5], _q5)\nVAR _p6 = DIVIDE([Doanh thu Tháng 6], [Số chuyến Tháng 6])\nRETURN _q5 * (_p6 - _p5)", "$+#,0.00;-$#,0.00;$0.00", "04. Phân tích chuyên sâu"),
        make_measure("Tác động tương tác", "VAR _q5 = [Số chuyến Tháng 5]\nVAR _q6 = [Số chuyến Tháng 6]\nVAR _p5 = DIVIDE([Doanh thu Tháng 5], _q5)\nVAR _p6 = DIVIDE([Doanh thu Tháng 6], _q6)\nRETURN (_q6 - _q5) * (_p6 - _p5)", "$+#,0.00;-$#,0.00;$0.00", "04. Phân tích chuyên sâu"),
        # AR-03 RPT components (concise labels so Legend NEVER truncates!)
        make_measure("Cước cơ bản", "DIVIDE(SUM(cube_trip_revenue[fare_amount_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        make_measure("Tiền tip", "DIVIDE(SUM(cube_trip_revenue[tip_amount_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        make_measure("Phụ phí tắc nghẽn NY", "DIVIDE(SUM(cube_trip_revenue[congestion_surcharge_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        make_measure("Phí CBD mới (2025)", "DIVIDE(SUM(cube_trip_revenue[cbd_congestion_fee_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        make_measure("Phí cầu đường", "DIVIDE(SUM(cube_trip_revenue[tolls_amount_sum]), [Số chuyến])", "$#,0.00", "04. Phân tích chuyên sâu"),
        make_measure("Phụ phí khác", "[Doanh thu BQ/chuyến] - [Cước cơ bản] - [Tiền tip] - [Phụ phí tắc nghẽn NY] - [Phí CBD mới (2025)] - [Phí cầu đường]", "$#,0.00", "04. Phân tích chuyên sâu"),
        # AR-02 Waterfall dynamic measure
        make_measure(
            "Giá trị phân rã (T5 → T6)",
            "SWITCH(\n    SELECTEDVALUE(_PhanRa_T5_T6[STT]),\n    1, [Doanh thu Tháng 5],\n    2, [Tác động từ lượng chuyến],\n    3, [Tác động từ giá bình quân],\n    4, [Tác động tương tác]\n)",
            "$#,0.00",
            "04. Phân tích chuyên sâu",
        ),
        # AR-04 MoM & YoY (Trips + Revenue)
        make_measure(
            "Chuyến tháng trước",
            "VAR _yr = SELECTEDVALUE(dim_year_month[Năm])\nVAR _mo = SELECTEDVALUE(dim_year_month[Tháng])\nVAR _prevKey = IF(_mo = 1, (_yr - 1) * 100 + 12, _yr * 100 + (_mo - 1))\nRETURN IF(ISBLANK(_yr) || ISBLANK(_mo) || (_yr = 2024 && _mo = 1), BLANK(), CALCULATE([Số chuyến], REMOVEFILTERS(dim_year_month), dim_year_month[year_month_key] = _prevKey))",
            "#,0",
            "04. Phân tích chuyên sâu",
        ),
        make_measure(
            "Chuyến MoM",
            'VAR _prev = [Chuyến tháng trước]\nRETURN IF(ISBLANK(_prev), "Chưa có dữ liệu", FORMAT(DIVIDE([Số chuyến] - _prev, _prev), "+0.00%;-0.00%;0.00%"))',
            "@",
            "04. Phân tích chuyên sâu",
        ),
        make_measure(
            "Chuyến cùng kỳ năm trước",
            "VAR _yr = SELECTEDVALUE(dim_year_month[Năm])\nVAR _mo = SELECTEDVALUE(dim_year_month[Tháng])\nVAR _prevKey = (_yr - 1) * 100 + _mo\nRETURN IF(ISBLANK(_yr) || ISBLANK(_mo) || _yr = 2024, BLANK(), CALCULATE([Số chuyến], REMOVEFILTERS(dim_year_month), dim_year_month[year_month_key] = _prevKey))",
            "#,0",
            "04. Phân tích chuyên sâu",
        ),
        make_measure(
            "Chuyến YoY",
            'VAR _prev = [Chuyến cùng kỳ năm trước]\nRETURN IF(ISBLANK(_prev), "Chưa có dữ liệu", FORMAT(DIVIDE([Số chuyến] - _prev, _prev), "+0.00%;-0.00%;0.00%"))',
            "@",
            "04. Phân tích chuyên sâu",
        ),
        make_measure(
            "Doanh thu tháng trước",
            "VAR _yr = SELECTEDVALUE(dim_year_month[Năm])\nVAR _mo = SELECTEDVALUE(dim_year_month[Tháng])\nVAR _prevKey = IF(_mo = 1, (_yr - 1) * 100 + 12, _yr * 100 + (_mo - 1))\nRETURN IF(ISBLANK(_yr) || ISBLANK(_mo) || (_yr = 2024 && _mo = 1), BLANK(), CALCULATE([Doanh thu thực (USD)], REMOVEFILTERS(dim_year_month), dim_year_month[year_month_key] = _prevKey))",
            "$#,0.00",
            "04. Phân tích chuyên sâu",
        ),
        make_measure(
            "Doanh thu MoM",
            'VAR _prev = [Doanh thu tháng trước]\nRETURN IF(ISBLANK(_prev), "Chưa có dữ liệu", FORMAT(DIVIDE([Doanh thu thực (USD)] - _prev, _prev), "+0.00%;-0.00%;0.00%"))',
            "@",
            "04. Phân tích chuyên sâu",
        ),
        make_measure(
            "Doanh thu cùng kỳ năm trước",
            "VAR _yr = SELECTEDVALUE(dim_year_month[Năm])\nVAR _mo = SELECTEDVALUE(dim_year_month[Tháng])\nVAR _prevKey = (_yr - 1) * 100 + _mo\nRETURN IF(ISBLANK(_yr) || ISBLANK(_mo) || _yr = 2024, BLANK(), CALCULATE([Doanh thu thực (USD)], REMOVEFILTERS(dim_year_month), dim_year_month[year_month_key] = _prevKey))",
            "$#,0.00",
            "04. Phân tích chuyên sâu",
        ),
        make_measure(
            "Doanh thu YoY",
            'VAR _prev = [Doanh thu cùng kỳ năm trước]\nRETURN IF(ISBLANK(_prev), "Chưa có dữ liệu", FORMAT(DIVIDE([Doanh thu thực (USD)] - _prev, _prev), "+0.00%;-0.00%;0.00%"))',
            "@",
            "04. Phân tích chuyên sâu",
        ),
    ]

    t_waterfall_steps = {
        "name": "_PhanRa_T5_T6",
        "columns": [
            make_col("STT", "int64", hidden=True),
            make_col("Thành phần phân rã", "string", sort_by="STT"),
        ],
        "partitions": [
            {
                "name": "_PhanRa_T5_T6",
                "mode": "import",
                "source": {
                    "type": "m",
                    "expression": [
                        "let",
                        '    Source = #table(type table [STT = Int64.Type, #"Thành phần phân rã" = text], {{1, "Doanh thu T5"}, {2, "Lượng chuyến"}, {3, "Giá bình quân"}, {4, "Tương tác"}})',
                        "in",
                        "    Source",
                    ],
                },
            }
        ],
    }

    t_measures = {
        "name": "_Measures",
        "columns": [make_col("Dummy", "string", hidden=True)],
        "measures": measures,
        "partitions": [
            {
                "name": "_Measures",
                "mode": "import",
                "source": {"type": "m", "expression": ["let", '    Source = #table({"Dummy"}, {{"1"}})', "in", "    Source"]},
            }
        ],
    }

    rels = [
        {
            "name": f"rel_ym_{fact_tbl}",
            "fromTable": fact_tbl,
            "fromColumn": "year_month_key",
            "toTable": "dim_year_month",
            "toColumn": "year_month_key",
        }
        for fact_tbl in (
            "cube_trip_revenue",
            "cube_pickup_dropoff_time",
            "cube_passenger_rate",
            "agg_revenue_daily_borough_vendor",
            "agg_revenue_location_vendor_hourly",
            "agg_routes_monthly",
            "agg_zone_spatial",
        )
    ] + [
        {
            "name": "rel_loc_spatial",
            "fromTable": "agg_zone_spatial",
            "fromColumn": "Mã khu vực",
            "toTable": "dim_location",
            "toColumn": "Mã khu vực",
        }
    ]

    return {
        "name": "NYC_Taxi_BI_Nhom08",
        "compatibilityLevel": 1567,
        "model": {
            "culture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "sourceQueryCulture": "en-US",
            "expressions": [
                {
                    "name": "ExportFolderPath",
                    "kind": "m",
                    "expression": [
                        f'"{EXPORT_DIR_WIN}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'
                    ],
                }
            ],
            "tables": [
                t_dim_ym,
                t_dim_loc,
                t_cube_rev,
                t_cube_time,
                t_cube_rate,
                t_agg_daily,
                t_agg_hourly,
                t_agg_routes,
                t_agg_spatial,
                t_waterfall_steps,
                t_measures,
            ],
            "relationships": rels,
        },
    }


# ------------------------------------------------------------------------------
# Theme Setup: Clean Microsoft BaseTheme + Registered Custom Executive Theme
# ------------------------------------------------------------------------------
def write_themes() -> None:
    BASE_THEME_PATH.parent.mkdir(parents=True, exist_ok=True)
    CUSTOM_THEME_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Restore unmodified official CY26SU11.json as baseTheme (so Power BI never complains)
    try:
        ps = (
            "$pkg=(Get-AppxPackage Microsoft.MicrosoftPowerBIDesktop).InstallLocation;"
            "$p=Get-ChildItem -Path $pkg -Recurse -Filter 'CY26SU11.json' -ErrorAction SilentlyContinue | Select-Object -First 1;"
            "if($p){[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Content $p.FullName -Raw}"
        )
        raw = subprocess.check_output(["powershell", "-NoProfile", "-Command", ps], text=True, encoding="utf-8")
        if raw.strip().startswith("{"):
            BASE_THEME_PATH.write_text(raw, encoding="utf-8")
    except Exception:
        pass

    # True CustomTheme in RegisteredResources (ACTUALLY applied by Power BI Desktop!)
    custom_theme = {
        "name": "NYC_Taxi_Executive_Theme",
        "dataColors": [
            "#1B365D",  # Deep Navy (Primary)
            "#E69F00",  # NYC Taxi Amber Gold (High-contrast accent)
            "#008080",  # Teal
            "#D55E00",  # Burnt Coral/Orange (Highlights CBD Fee 2025 & negative deltas)
            "#4A90D9",  # Sky Blue
            "#2E8B57",  # Emerald Green
            "#8C564B",  # Warm Brown
            "#6B7280",  # Cool Slate Gray
            "#3B5998",
            "#C88A04",
            "#00A896",
            "#B03A2E",
        ],
        "foreground": "#1F2937",
        "foregroundNeutralSecondary": "#4B5563",
        "foregroundNeutralTertiary": "#9CA3AF",
        "background": "#FFFFFF",
        "backgroundLight": "#F4F6F9",
        "backgroundNeutral": "#CBD5E1",
        "tableAccent": "#1B365D",
        "good": "#2E8B57",
        "neutral": "#E69F00",
        "bad": "#D55E00",
        "maximum": "#1B365D",
        "center": "#E69F00",
        "minimum": "#DCE7F5",
        "textClasses": {
            "callout": {"fontSize": 21, "fontFace": "Segoe UI Bold", "color": "#1B365D"},
            "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": "#1B365D"},
            "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": "#1F2937"},
            "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": "#374151"},
        },
        "visualStyles": {
            "*": {
                "*": {
                    "title": [
                        {
                            "fontFamily": "Segoe UI Semibold",
                            "fontSize": 10.5,
                            "fontColor": {"solid": {"color": "#1B365D"}},
                        }
                    ],
                    "legend": [
                        {
                            "fontFamily": "Segoe UI",
                            "fontSize": 9,
                            "labelColor": {"solid": {"color": "#374151"}},
                        }
                    ],
                    "categoryAxis": [
                        {
                            "fontFamily": "Segoe UI",
                            "fontSize": 9,
                            "labelColor": {"solid": {"color": "#374151"}},
                            "titleFontFamily": "Segoe UI Semibold",
                            "titleFontSize": 9,
                            "titleColor": {"solid": {"color": "#4B5563"}},
                        }
                    ],
                    "valueAxis": [
                        {
                            "fontFamily": "Segoe UI",
                            "fontSize": 9,
                            "labelColor": {"solid": {"color": "#374151"}},
                            "titleFontFamily": "Segoe UI Semibold",
                            "titleFontSize": 9,
                            "titleColor": {"solid": {"color": "#4B5563"}},
                        }
                    ],
                }
            },
            "page": {
                "*": {
                    "background": [{"color": {"solid": {"color": "#F4F6F9"}}, "transparency": 0}],
                    "outspace": [{"color": {"solid": {"color": "#E9EEF5"}}}],
                }
            },
            "card": {
                "*": {
                    "labels": [{"fontFamily": "Segoe UI Bold", "fontSize": 21, "color": {"solid": {"color": "#1B365D"}}}],
                    "title": [{"fontFamily": "Segoe UI Semibold", "fontSize": 9.5, "alignment": "center", "fontColor": {"solid": {"color": "#4B5563"}}}],
                }
            },
            "donutChart": {
                "*": {
                    "legend": [{"show": True, "position": "RightCenter", "showTitle": False}],
                    "slices": [{"innerRadiusRatio": 62}],
                    "labels": [{"labelStyle": "Data value, percent of total", "fontFamily": "Segoe UI", "fontSize": 9}],
                }
            },
            "waterfallChart": {
                "*": {
                    "sentimentColors": [
                        {
                            "increaseFill": {"solid": {"color": "#2E8B57"}},
                            "decreaseFill": {"solid": {"color": "#D55E00"}},
                            "totalFill": {"solid": {"color": "#1B365D"}},
                        }
                    ],
                    "labels": [{"show": True, "fontFamily": "Segoe UI Semibold", "fontSize": 9}],
                }
            },
            "slicer": {
                "*": {
                    "items": [{"fontFamily": "Segoe UI", "fontSize": 9.5, "fontColor": {"solid": {"color": "#1F2937"}}}],
                }
            },
            "tableEx": {
                "*": {
                    "columnHeaders": [{"fontFamily": "Segoe UI Semibold", "fontSize": 9, "fontColor": {"solid": {"color": "#1B365D"}}, "backColor": {"solid": {"color": "#EEF2F7"}}}],
                    "values": [{"fontFamily": "Segoe UI", "fontSize": 9, "fontColorPrimary": {"solid": {"color": "#1F2937"}}, "backColorSecondary": {"solid": {"color": "#F9FAFB"}}}],
                    "total": [{"fontFamily": "Segoe UI Bold", "fontSize": 9, "fontColor": {"solid": {"color": "#1B365D"}}, "backColor": {"solid": {"color": "#EEF2F7"}}}],
                }
            },
            "pivotTable": {
                "*": {
                    "columnHeaders": [{"fontFamily": "Segoe UI Semibold", "fontSize": 9, "fontColor": {"solid": {"color": "#1B365D"}}, "backColor": {"solid": {"color": "#EEF2F7"}}}],
                    "rowHeaders": [{"fontFamily": "Segoe UI Semibold", "fontSize": 9, "fontColor": {"solid": {"color": "#1F2937"}}}],
                    "values": [{"fontFamily": "Segoe UI", "fontSize": 9, "fontColorPrimary": {"solid": {"color": "#1F2937"}}, "backColorSecondary": {"solid": {"color": "#F9FAFB"}}}],
                    "total": [{"fontFamily": "Segoe UI Bold", "fontSize": 9, "fontColor": {"solid": {"color": "#1B365D"}}, "backColor": {"solid": {"color": "#EEF2F7"}}}],
                }
            },
        },
    }
    CUSTOM_THEME_PATH.write_text(json.dumps(custom_theme, indent=2, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------------------
# Report Layout Builder
# ------------------------------------------------------------------------------
def _col_ref(entity: str, prop: str) -> dict[str, Any]:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def _lit_text(val: str) -> dict[str, Any]:
    escaped = str(val).replace("'", "''")
    return {"expr": {"Literal": {"Value": f"'{escaped}'"}}}


def _lit_bool(val: bool) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": "true" if val else "false"}}}


def _lit_num(val: float) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": f"{val}D"}}}


def _not_in_filter(entity: str, prop: str, bad_vals: list[str]) -> dict[str, Any]:
    return {
        "name": uid(),
        "expression": _col_ref(entity, prop),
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
        "howCreated": 0,
    }


def _visual_container(
    x: int,
    y: int,
    w: int,
    h: int,
    vtype: str,
    title: str,
    projections: dict[str, list[dict[str, Any]]],
    select_items: list[tuple[str, str, str]],
    extra_objects: dict[str, Any] | None = None,
    filters: list[dict[str, Any]] | None = None,
    order_by: tuple[str, str, str, int] | None = None,
    title_size: float = 10.5,
) -> dict[str, Any]:
    name = uid()
    entities = sorted({ent for _, ent, _ in select_items})
    alias_map = {ent: f"t{idx}" for idx, ent in enumerate(entities)}

    proto_select = []
    for kind, ent, prop in select_items:
        if kind == "meas":
            proto_select.append({"Measure": {"Expression": {"SourceRef": {"Source": alias_map[ent]}}, "Property": prop}, "Name": f"{ent}.{prop}"})
        elif kind == "avg":
            proto_select.append(
                {
                    "Aggregation": {
                        "Expression": {"Column": {"Expression": {"SourceRef": {"Source": alias_map[ent]}}, "Property": prop}},
                        "Function": 1,
                    },
                    "Name": f"Avg({ent}.{prop})",
                }
            )
        else:
            proto_select.append({"Column": {"Expression": {"SourceRef": {"Source": alias_map[ent]}}, "Property": prop}, "Name": f"{ent}.{prop}"})

    proto_query: dict[str, Any] = {
        "Version": 2,
        "From": [{"Name": alias_map[ent], "Entity": ent, "Type": 0} for ent in entities],
        "Select": proto_select,
    }
    if order_by:
        okind, oent, oprop, odir = order_by
        oexpr = (
            {"Measure": {"Expression": {"SourceRef": {"Source": alias_map[oent]}}, "Property": oprop}}
            if okind == "meas"
            else {"Column": {"Expression": {"SourceRef": {"Source": alias_map[oent]}}, "Property": oprop}}
        )
        proto_query["OrderBy"] = [{"Direction": odir, "Expression": oexpr}]

    vc_objects: dict[str, Any] = {
        "title": [
            {
                "properties": {
                    "show": _lit_bool(bool(title)),
                    "text": _lit_text(title),
                    "fontColor": {"solid": {"color": _lit_text("#1B365D")}},
                    "fontSize": _lit_num(title_size),
                    "fontFamily": _lit_text("Segoe UI Semibold"),
                }
            }
        ],
        "border": [
            {
                "properties": {
                    "show": _lit_bool(True),
                    "color": {"solid": {"color": _lit_text("#DCE3EE")}},
                    "radius": _lit_num(6),
                }
            }
        ],
        "background": [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text("#FFFFFF")}}}}],
    }

    sv: dict[str, Any] = {
        "visualType": vtype,
        "projections": projections,
        "prototypeQuery": proto_query,
        "drillFilterOtherVisuals": True,
        "vcObjects": vc_objects,
    }
    if extra_objects:
        sv["objects"] = extra_objects

    cfg = {
        "name": name,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0}}],
        "singleVisual": sv,
    }
    return {
        "x": x,
        "y": y,
        "z": 0,
        "width": w,
        "height": h,
        "config": json.dumps(cfg, ensure_ascii=False),
        "filters": json.dumps(filters or [], ensure_ascii=False),
    }


def _textbox(x: int, y: int, w: int, h: int, text: str, bg: str = "#1B365D", fg: str = "#FFFFFF", size: str = "12pt") -> dict[str, Any]:
    name = uid()
    cfg = {
        "name": name,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0}}],
        "singleVisual": {
            "visualType": "textbox",
            "drillFilterOtherVisuals": True,
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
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
                        }
                    }
                ]
            },
            "vcObjects": {
                "background": [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text(bg)}}}}],
                "border": [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text(bg)}}, "radius": _lit_num(6)}}],
                "title": [{"properties": {"show": _lit_bool(False)}}],
            },
        },
    }
    return {"x": x, "y": y, "z": 0, "width": w, "height": h, "config": json.dumps(cfg, ensure_ascii=False), "filters": "[]"}


def _slicer(
    x: int,
    y: int,
    w: int,
    h: int,
    entity: str,
    prop: str,
    title: str,
    filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return _visual_container(
        x, y, w, h,
        vtype="slicer",
        title=title,
        title_size=9.5,
        projections={"Values": [{"queryRef": f"{entity}.{prop}"}]},
        select_items=[("col", entity, prop)],
        extra_objects={
            "data": [{"properties": {"mode": _lit_text("Dropdown")}}],
            "header": [{"properties": {"show": _lit_bool(False)}}],
        },
        filters=filters,
    )


def _card(x: int, y: int, w: int, h: int, measure_name: str, title: str, font_size: float = 21) -> dict[str, Any]:
    return _visual_container(
        x, y, w, h,
        vtype="card",
        title=title,
        title_size=9.5,
        projections={"Values": [{"queryRef": f"_Measures.{measure_name}"}]},
        select_items=[("meas", "_Measures", measure_name)],
        extra_objects={
            "categoryLabels": [{"properties": {"show": _lit_bool(False)}}],
            "labels": [
                {
                    "properties": {
                        "fontFamily": _lit_text("Segoe UI Bold"),
                        "fontSize": _lit_num(font_size),
                        "color": {"solid": {"color": _lit_text("#1B365D")}},
                    }
                }
            ],
        },
    )


def _narrative_box(x: int, y: int, w: int, h: int, title: str, bullets: list[tuple[str, str]]) -> dict[str, Any]:
    name = uid()
    paragraphs = [
        {
            "textRuns": [
                {
                    "value": title,
                    "textStyle": {
                        "fontFamily": "Segoe UI Semibold",
                        "fontWeight": "bold",
                        "fontSize": "10.5pt",
                        "color": "#1B365D",
                    },
                }
            ]
        }
    ]
    for lead, body in bullets:
        paragraphs.append(
            {
                "textRuns": [
                    {
                        "value": lead + " ",
                        "textStyle": {
                            "fontFamily": "Segoe UI Semibold",
                            "fontWeight": "bold",
                            "fontSize": "9pt",
                            "color": "#1B365D",
                        },
                    },
                    {
                        "value": body,
                        "textStyle": {
                            "fontFamily": "Segoe UI",
                            "fontSize": "9pt",
                            "color": "#1F2937",
                        },
                    },
                ]
            }
        )
    cfg = {
        "name": name,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": 0, "width": w, "height": h, "tabOrder": 0}}],
        "singleVisual": {
            "visualType": "textbox",
            "drillFilterOtherVisuals": True,
            "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]},
            "vcObjects": {
                "background": [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text("#FFFFFF")}}}}],
                "border": [{"properties": {"show": _lit_bool(True), "color": {"solid": {"color": _lit_text("#DCE3EE")}}, "radius": _lit_num(6)}}],
                "title": [{"properties": {"show": _lit_bool(False)}}],
            },
        },
    }
    return {"x": x, "y": y, "z": 0, "width": w, "height": h, "config": json.dumps(cfg, ensure_ascii=False), "filters": "[]"}


def build_report_json() -> dict[str, Any]:
    # --- PAGE 1: Tổng quan Vận hành & Doanh thu ---
    p1_visuals = [
        _textbox(16, 10, 604, 56, "TỔNG QUAN VẬN HÀNH & DOANH THU TAXI NYC (2024–2025)", size="11.5pt"),
        _slicer(628, 10, 96, 56, "dim_year_month", "Năm", "Năm"),
        _slicer(732, 10, 112, 56, "dim_year_month", "Tên tháng", "Tháng"),
        _slicer(852, 10, 128, 56, "cube_trip_revenue", "Quận", "Quận đón"),
        _slicer(988, 10, 134, 56, "cube_trip_revenue", "Nhà cung cấp", "Nhà cung cấp"),
        _slicer(1130, 10, 134, 56, "cube_trip_revenue", "Hình thức thanh toán", "Thanh toán"),
        # 5 KPI Cards
        _card(16, 76, 240, 80, "Số chuyến", "Tổng số chuyến"),
        _card(268, 76, 244, 80, "Doanh thu thực (USD)", "Tổng doanh thu thực"),
        _card(524, 76, 240, 80, "Lượt hành khách", "Hành khách ghi nhận"),
        _card(776, 76, 240, 80, "Doanh thu BQ/chuyến", "Bình quân mỗi chuyến"),
        _card(1028, 76, 236, 80, "Tỷ lệ khuyết hành khách", "Tỷ lệ khuyết hành khách"),
        # Combo Chart (Opens on 24 months immediately, supports Drill-up/down Năm -> Quý-Năm -> Tháng-Năm)
        _visual_container(
            16, 166, 756, 262,
            vtype="lineClusteredColumnComboChart",
            title="Xu hướng số chuyến và doanh thu thực qua 24 tháng (Drill-down: Năm → Quý → Tháng)",
            projections={
                "Category": [
                    {"queryRef": "dim_year_month.Năm hiển thị", "active": True},
                    {"queryRef": "dim_year_month.Quý–Năm", "active": True},
                    {"queryRef": "dim_year_month.Tháng–Năm", "active": True},
                ],
                "Y": [{"queryRef": "_Measures.Số chuyến"}],
                "Y2": [{"queryRef": "_Measures.Doanh thu thực (USD)"}],
            },
            select_items=[
                ("col", "dim_year_month", "Năm hiển thị"),
                ("col", "dim_year_month", "Quý–Năm"),
                ("col", "dim_year_month", "Tháng–Năm"),
                ("meas", "_Measures", "Số chuyến"),
                ("meas", "_Measures", "Doanh thu thực (USD)"),
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Số chuyến")}}],
                "y2Axis": [{"properties": {"show": _lit_bool(True), "showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu (USD)")}}],
            },
        ),
        # Donut: Revenue by Vendor
        _visual_container(
            784, 166, 480, 262,
            vtype="donutChart",
            title="Cơ cấu doanh thu theo 4 nhà cung cấp",
            projections={
                "Category": [{"queryRef": "cube_trip_revenue.Nhà cung cấp", "active": True}],
                "Y": [{"queryRef": "_Measures.Doanh thu thực (USD)"}],
            },
            select_items=[
                ("col", "cube_trip_revenue", "Nhà cung cấp"),
                ("meas", "_Measures", "Doanh thu thực (USD)"),
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("RightCenter"), "showTitle": _lit_bool(False)}}],
                "labels": [{"properties": {"show": _lit_bool(True), "labelStyle": _lit_text("Data value, percent of total")}}],
            },
        ),
        # Table: Top Popular Routes
        _visual_container(
            16, 440, 756, 266,
            vtype="tableEx",
            title="Các tuyến đường có mật độ di chuyển cao nhất (Đón → Trả)",
            projections={
                "Values": [
                    {"queryRef": "agg_routes_monthly.Tuyến đường (Đón → Trả)"},
                    {"queryRef": "_Measures.Lượt di chuyển"},
                    {"queryRef": "_Measures.Doanh thu tuyến"},
                    {"queryRef": "_Measures.Bình quân/chuyến"},
                ]
            },
            select_items=[
                ("col", "agg_routes_monthly", "Tuyến đường (Đón → Trả)"),
                ("meas", "_Measures", "Lượt di chuyển"),
                ("meas", "_Measures", "Doanh thu tuyến"),
                ("meas", "_Measures", "Bình quân/chuyến"),
            ],
            order_by=("meas", "_Measures", "Lượt di chuyển", 2),
        ),
        # Bar Chart: Revenue by Borough (with data labels so small boroughs are crisp!)
        _visual_container(
            784, 440, 480, 266,
            vtype="clusteredBarChart",
            title="Tổng doanh thu thực theo quận đón khách",
            projections={
                "Category": [{"queryRef": "cube_trip_revenue.Quận", "active": True}],
                "Y": [{"queryRef": "_Measures.Doanh thu thực (USD)"}],
            },
            select_items=[
                ("col", "cube_trip_revenue", "Quận"),
                ("meas", "_Measures", "Doanh thu thực (USD)"),
            ],
            order_by=("meas", "_Measures", "Doanh thu thực (USD)", 2),
            extra_objects={
                "labels": [{"properties": {"show": _lit_bool(True)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu thực (USD)")}}],
            },
        ),
    ]

    # --- PAGE 2: Phân bố Không gian GIS & Nhịp độ Thời gian ---
    p2_visuals = [
        _textbox(16, 10, 588, 62, "PHÂN BỐ KHÔNG GIAN GIS & NHỊP ĐỘ VẬN HÀNH", size="12pt"),
        _slicer(612, 10, 92, 62, "dim_year_month", "Năm", "Năm"),
        _slicer(712, 10, 108, 62, "dim_year_month", "Tên tháng", "Tháng"),
        _slicer(828, 10, 134, 62, "cube_pickup_dropoff_time", "Vai trò", "Đón / Trả khách"),
        _card(970, 10, 294, 62, "Lượt đón ngoài bản đồ", "Vùng ngoài bản đồ (Mã 264 & 265)", font_size=17),
        # Spatial Map (263 NYC Zones)
        _visual_container(
            16, 82, 548, 308,
            vtype="map",
            title="Bản đồ mật độ đón khách tại 263 khu vực NYC",
            projections={
                "Category": [{"queryRef": "agg_zone_spatial.Khu vực", "active": True}],
                "Y": [{"queryRef": "Avg(agg_zone_spatial.Vĩ độ)"}],
                "X": [{"queryRef": "Avg(agg_zone_spatial.Kinh độ)"}],
                "Size": [{"queryRef": "_Measures.Lượt đón khu vực"}],
                "Series": [{"queryRef": "agg_zone_spatial.Quận"}],
                "Tooltips": [
                    {"queryRef": "_Measures.Lượt trả khu vực"},
                    {"queryRef": "_Measures.Doanh thu khu vực"},
                ],
            },
            select_items=[
                ("col", "agg_zone_spatial", "Khu vực"),
                ("avg", "agg_zone_spatial", "Vĩ độ"),
                ("avg", "agg_zone_spatial", "Kinh độ"),
                ("col", "agg_zone_spatial", "Quận"),
                ("meas", "_Measures", "Lượt đón khu vực"),
                ("meas", "_Measures", "Lượt trả khu vực"),
                ("meas", "_Measures", "Doanh thu khu vực"),
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
            },
        ),
        # Matrix: Revenue Borough x 12 Months (Compact T1..T12 + integer USD)
        _visual_container(
            576, 82, 688, 308,
            vtype="pivotTable",
            title="Ma trận doanh thu thực theo quận qua 12 tháng (USD)",
            projections={
                "Rows": [{"queryRef": "cube_trip_revenue.Quận", "active": True}],
                "Columns": [{"queryRef": "dim_year_month.Tháng ngắn", "active": True}],
                "Values": [{"queryRef": "_Measures.Doanh thu quận (USD)"}],
            },
            select_items=[
                ("col", "cube_trip_revenue", "Quận"),
                ("col", "dim_year_month", "Tháng ngắn"),
                ("meas", "_Measures", "Doanh thu quận (USD)"),
            ],
        ),
        # Line Chart: 24-Hour Trend (Weekday vs Weekend)
        _visual_container(
            16, 402, 584, 304,
            vtype="lineChart",
            title="Biến động lượt đón/trả theo 24 giờ: Ngày thường và Cuối tuần",
            projections={
                "Category": [{"queryRef": "cube_pickup_dropoff_time.Giờ trong ngày", "active": True}],
                "Series": [{"queryRef": "cube_pickup_dropoff_time.Loại ngày"}],
                "Y": [{"queryRef": "_Measures.Lượt theo giờ"}],
            },
            select_items=[
                ("col", "cube_pickup_dropoff_time", "Giờ trong ngày"),
                ("col", "cube_pickup_dropoff_time", "Loại ngày"),
                ("meas", "_Measures", "Lượt theo giờ"),
            ],
            filters=[_not_in_filter("cube_pickup_dropoff_time", "Loại ngày", ["ALL"])],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Giờ trong ngày (0–23h)")}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Số lượt")}}],
            },
        ),
        # Matrix: DayOfWeek x TimeOfDay (5 compact buckets — fits with ZERO horizontal scroll!)
        _visual_container(
            612, 402, 652, 304,
            vtype="pivotTable",
            title="Mật độ lượt đón/trả theo thứ trong tuần và khung giờ",
            projections={
                "Rows": [{"queryRef": "cube_pickup_dropoff_time.Thứ trong tuần", "active": True}],
                "Columns": [{"queryRef": "cube_pickup_dropoff_time.Khung giờ", "active": True}],
                "Values": [{"queryRef": "_Measures.Lượt đón & trả"}],
            },
            select_items=[
                ("col", "cube_pickup_dropoff_time", "Thứ trong tuần"),
                ("col", "cube_pickup_dropoff_time", "Khung giờ"),
                ("meas", "_Measures", "Lượt đón & trả"),
            ],
            filters=[
                _not_in_filter("cube_pickup_dropoff_time", "Thứ trong tuần", ["ALL"]),
                _not_in_filter("cube_pickup_dropoff_time", "Khung giờ", ["ALL"]),
            ],
        ),
    ]

    # --- PAGE 3: Hành vi Thanh toán, Hành khách & Chất lượng Dịch vụ ---
    p3_visuals = [
        _textbox(16, 10, 684, 56, "HÀNH VI THANH TOÁN, PHÂN KHÚC HÀNH KHÁCH & CHẤT LƯỢNG DỊCH VỤ", size="11.5pt"),
        _slicer(708, 10, 96, 56, "dim_year_month", "Năm", "Năm"),
        _slicer(812, 10, 112, 56, "dim_year_month", "Tên tháng", "Tháng"),
        _slicer(932, 10, 134, 56, "cube_trip_revenue", "Quận", "Quận đón"),
        _slicer(1074, 10, 190, 56, "cube_passenger_rate", "Biểu giá cước", "Biểu giá cước"),
        # 100% Stacked Column: Payment Mix over 24 Months
        _visual_container(
            16, 76, 576, 298,
            vtype="hundredPercentStackedColumnChart",
            title="Tỷ trọng hình thức thanh toán qua 24 tháng",
            projections={
                "Category": [{"queryRef": "dim_year_month.Tháng–Năm", "active": True}],
                "Series": [{"queryRef": "cube_trip_revenue.Hình thức thanh toán"}],
                "Y": [{"queryRef": "_Measures.Số chuyến"}],
            },
            select_items=[
                ("col", "dim_year_month", "Tháng–Năm"),
                ("col", "cube_trip_revenue", "Hình thức thanh toán"),
                ("meas", "_Measures", "Số chuyến"),
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Tỷ trọng (%)")}}],
            },
        ),
        # Matrix: Passenger Group x Distance Bucket (compact labels -> ZERO horizontal scroll!)
        _visual_container(
            604, 76, 660, 298,
            vtype="pivotTable",
            title="Phân bố số chuyến theo nhóm hành khách và cự ly",
            projections={
                "Rows": [{"queryRef": "cube_passenger_rate.Nhóm hành khách", "active": True}],
                "Columns": [{"queryRef": "cube_passenger_rate.Phân mức cự ly", "active": True}],
                "Values": [{"queryRef": "_Measures.Sản lượng chuyến"}],
            },
            select_items=[
                ("col", "cube_passenger_rate", "Nhóm hành khách"),
                ("col", "cube_passenger_rate", "Phân mức cự ly"),
                ("meas", "_Measures", "Sản lượng chuyến"),
            ],
        ),
        # Combo Chart: Tip % (Card) & Speed across the 4 major metered/flat rate classes
        _visual_container(
            16, 386, 576, 320,
            vtype="lineClusteredColumnComboChart",
            title="Tỷ lệ tiền tip (thẻ) và tốc độ trung bình theo 4 biểu giá chính",
            projections={
                "Category": [{"queryRef": "cube_passenger_rate.Biểu giá cước", "active": True}],
                "Y": [{"queryRef": "_Measures.Tip TB (Thẻ)"}],
                "Y2": [{"queryRef": "_Measures.Tốc độ TB (mph)"}],
            },
            select_items=[
                ("col", "cube_passenger_rate", "Biểu giá cước"),
                ("meas", "_Measures", "Tip TB (Thẻ)"),
                ("meas", "_Measures", "Tốc độ TB (mph)"),
            ],
            filters=[
                _not_in_filter(
                    "cube_passenger_rate",
                    "Biểu giá cước",
                    ["Đi ghép nhóm", "Cước thỏa thuận", "Khuyết mã biểu giá", "Biểu giá chưa rõ"],
                )
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "labels": [{"properties": {"show": _lit_bool(True)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Tỷ lệ tip (%)")}}],
                "y2Axis": [{"properties": {"show": _lit_bool(True), "showAxisTitle": _lit_bool(True), "titleText": _lit_text("Tốc độ TB (mph)")}}],
            },
        ),
        # Full Transparency Table (ALL 8 rate classes including outliers + exact denominators)
        _visual_container(
            604, 386, 660, 320,
            vtype="tableEx",
            title="Chi tiết quy mô mẫu, tỷ lệ tip và tốc độ trên toàn bộ 8 biểu giá",
            projections={
                "Values": [
                    {"queryRef": "cube_passenger_rate.Biểu giá cước"},
                    {"queryRef": "_Measures.Chuyến tính Tip"},
                    {"queryRef": "_Measures.Tip TB (Thẻ)"},
                    {"queryRef": "_Measures.Chuyến tính Tốc độ"},
                    {"queryRef": "_Measures.Tốc độ TB (mph)"},
                ]
            },
            select_items=[
                ("col", "cube_passenger_rate", "Biểu giá cước"),
                ("meas", "_Measures", "Chuyến tính Tip"),
                ("meas", "_Measures", "Tip TB (Thẻ)"),
                ("meas", "_Measures", "Chuyến tính Tốc độ"),
                ("meas", "_Measures", "Tốc độ TB (mph)"),
            ],
            order_by=("meas", "_Measures", "Chuyến tính Tip", 2),
        ),
    ]

    # --- PAGE 4: Phân tích Chuyên sâu Nguyên nhân (100% Hình 4 Báo cáo GĐ 2) ---
    p4_visuals = [
        _textbox(16, 10, 888, 56, "PHÂN TÍCH CHUYÊN SÂU: BIẾN ĐỘNG T5→T6, ĐỘNG LỰC RPT & TĂNG TRƯỞNG CÙNG KỲ", size="11.5pt"),
        _slicer(916, 10, 168, 56, "dim_year_month", "Năm hiển thị", "Chọn năm (2024/2025)"),
        _slicer(1096, 10, 168, 56, "cube_trip_revenue", "Quận", "Quận đón"),
        # TOP-LEFT: Waterfall Decomposition (AR-02)
        _visual_container(
            16, 76, 618, 298,
            vtype="waterfallChart",
            title="Phân rã biến động doanh thu Tháng 5 → Tháng 6 (Cột Tổng = Tháng 6)",
            projections={
                "Category": [{"queryRef": "_PhanRa_T5_T6.Thành phần phân rã", "active": True}],
                "Y": [{"queryRef": "_Measures.Giá trị phân rã (T5 → T6)"}],
            },
            select_items=[
                ("col", "_PhanRa_T5_T6", "Thành phần phân rã"),
                ("meas", "_Measures", "Giá trị phân rã (T5 → T6)"),
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "labels": [{"properties": {"show": _lit_bool(True)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu (USD)")}}],
                "sentimentColors": [
                    {
                        "properties": {
                            "increaseFill": {"solid": {"color": _lit_text("#2E8B57")}},
                            "decreaseFill": {"solid": {"color": _lit_text("#D55E00")}},
                            "totalFill": {"solid": {"color": _lit_text("#1B365D")}},
                        }
                    }
                ],
            },
        ),
        # TOP-RIGHT: Stacked Components / Trip (AR-03: Categorical string axis + RightCenter Legend + Total labels!)
        _visual_container(
            646, 76, 618, 298,
            vtype="columnChart",
            title="Cấu phần doanh thu bình quân mỗi chuyến: 2024 vs 2025 (Phí CBD mới)",
            projections={
                "Category": [{"queryRef": "dim_year_month.Năm hiển thị", "active": True}],
                "Y": [
                    {"queryRef": "_Measures.Cước cơ bản"},
                    {"queryRef": "_Measures.Tiền tip"},
                    {"queryRef": "_Measures.Phụ phí tắc nghẽn NY"},
                    {"queryRef": "_Measures.Phí CBD mới (2025)"},
                    {"queryRef": "_Measures.Phí cầu đường"},
                    {"queryRef": "_Measures.Phụ phí khác"},
                ],
            },
            select_items=[
                ("col", "dim_year_month", "Năm hiển thị"),
                ("meas", "_Measures", "Cước cơ bản"),
                ("meas", "_Measures", "Tiền tip"),
                ("meas", "_Measures", "Phụ phí tắc nghẽn NY"),
                ("meas", "_Measures", "Phí CBD mới (2025)"),
                ("meas", "_Measures", "Phí cầu đường"),
                ("meas", "_Measures", "Phụ phí khác"),
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("RightCenter"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"axisType": _lit_text("Categorical"), "innerPadding": _lit_num(48), "showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("USD / chuyến")}}],
                "totalLabels": [{"properties": {"show": _lit_bool(True), "fontSize": _lit_num(10), "color": {"solid": {"color": _lit_text("#1B365D")}}}}],
            },
        ),
        # BOTTOM-LEFT: Full 7-Column MoM & YoY Table (AR-04)
        _visual_container(
            16, 386, 834, 320,
            vtype="tableEx",
            title="Bảng đối chiếu tăng trưởng MoM và YoY: Số chuyến và Doanh thu",
            projections={
                "Values": [
                    {"queryRef": "dim_year_month.Tháng–Năm"},
                    {"queryRef": "_Measures.Số chuyến"},
                    {"queryRef": "_Measures.Chuyến MoM"},
                    {"queryRef": "_Measures.Chuyến YoY"},
                    {"queryRef": "_Measures.Doanh thu thực (USD)"},
                    {"queryRef": "_Measures.Doanh thu MoM"},
                    {"queryRef": "_Measures.Doanh thu YoY"},
                ]
            },
            select_items=[
                ("col", "dim_year_month", "Tháng–Năm"),
                ("meas", "_Measures", "Số chuyến"),
                ("meas", "_Measures", "Chuyến MoM"),
                ("meas", "_Measures", "Chuyến YoY"),
                ("meas", "_Measures", "Doanh thu thực (USD)"),
                ("meas", "_Measures", "Doanh thu MoM"),
                ("meas", "_Measures", "Doanh thu YoY"),
            ],
        ),
        # BOTTOM-RIGHT: Executive Narrative Card (compact 9pt -> ZERO vertical scrollbar!)
        _narrative_box(
            862, 386, 402, 320,
            "DIỄN GIẢI ĐỊNH LƯỢNG TRỌNG TÂM",
            [
                (
                    "1. Biến động T5 → T6:",
                    "Tháng 6 giảm ở cả 2 năm do lượng chuyến giảm và ít hơn 1 ngày lịch (30 vs 31 ngày). Năm 2024 giảm -$6,81M (-6,44%: lượng -$5,24M, giá -$1,65M). Năm 2025 giảm nhẹ hơn (-$5,04M / -4,08%) nhờ giá tăng +$2,33M bù gần 1/3 mức giảm sản lượng (-$7,23M); doanh thu bình quân ngày gần như đi ngang (-0,89%).",
                ),
                (
                    "2. Động lực RPT & Phí CBD:",
                    "Phí tắc nghẽn CBD mới (2025) đóng góp +$0,53/chuyến toàn thành phố ($25,80M). Dù vậy, RPT bình quân giảm nhẹ ($27,83 → $26,91) do tỷ trọng Cước linh hoạt (RPT thấp $22,97) tăng mạnh từ 9,94% lên 23,83%.",
                ),
                (
                    "3. Tăng trưởng YoY:",
                    "Năm 2025 đạt 48,72M chuyến (+18,34% YoY) và $1,311 tỷ doanh thu (+14,42% YoY). Các kỳ ngoài phạm vi 2024–2025 hiển thị minh bạch 'Chưa có dữ liệu'.",
                ),
            ],
        ),
    ]

    # --- PAGE 5: Tra cứu Doanh thu Chi tiết theo Ngày & Giờ (BR-02) ---
    p5_visuals = [
        _textbox(16, 10, 612, 56, "DOANH THU CHI TIẾT THEO NGÀY, GIỜ, KHU VỰC VÀ NHÀ CUNG CẤP", size="11.5pt"),
        _slicer(636, 10, 92, 56, "dim_year_month", "Năm", "Năm"),
        _slicer(736, 10, 108, 56, "dim_year_month", "Tên tháng", "Tháng"),
        _slicer(852, 10, 128, 56, "agg_revenue_location_vendor_hourly", "Quận", "Quận đón"),
        _slicer(988, 10, 134, 56, "agg_revenue_location_vendor_hourly", "Nhà cung cấp", "Nhà cung cấp"),
        _slicer(1130, 10, 134, 56, "agg_revenue_location_vendor_hourly", "Giờ trong ngày", "Giờ (0–23h)"),
        # Daily Revenue Trend
        _visual_container(
            16, 76, 618, 290,
            vtype="lineChart",
            title="Diễn biến doanh thu theo từng ngày và nhà cung cấp",
            projections={
                "Category": [{"queryRef": "agg_revenue_daily_borough_vendor.Ngày", "active": True}],
                "Series": [{"queryRef": "agg_revenue_daily_borough_vendor.Nhà cung cấp"}],
                "Y": [{"queryRef": "_Measures.Doanh thu theo ngày"}],
            },
            select_items=[
                ("col", "agg_revenue_daily_borough_vendor", "Ngày"),
                ("col", "agg_revenue_daily_borough_vendor", "Nhà cung cấp"),
                ("meas", "_Measures", "Doanh thu theo ngày"),
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"showAxisTitle": _lit_bool(False)}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu (USD)")}}],
            },
        ),
        # Hourly Revenue by Vendor (Categorical 24h columns!)
        _visual_container(
            646, 76, 618, 290,
            vtype="columnChart",
            title="Doanh thu theo 24 giờ trong ngày phân tách theo nhà cung cấp",
            projections={
                "Category": [{"queryRef": "agg_revenue_location_vendor_hourly.Giờ trong ngày", "active": True}],
                "Series": [{"queryRef": "agg_revenue_location_vendor_hourly.Nhà cung cấp"}],
                "Y": [{"queryRef": "_Measures.Doanh thu theo giờ"}],
            },
            select_items=[
                ("col", "agg_revenue_location_vendor_hourly", "Giờ trong ngày"),
                ("col", "agg_revenue_location_vendor_hourly", "Nhà cung cấp"),
                ("meas", "_Measures", "Doanh thu theo giờ"),
            ],
            extra_objects={
                "legend": [{"properties": {"show": _lit_bool(True), "position": _lit_text("Top"), "showTitle": _lit_bool(False)}}],
                "categoryAxis": [{"properties": {"axisType": _lit_text("Categorical"), "showAxisTitle": _lit_bool(True), "titleText": _lit_text("Giờ trong ngày (0–23h)")}}],
                "valueAxis": [{"properties": {"showAxisTitle": _lit_bool(True), "titleText": _lit_text("Doanh thu (USD)")}}],
            },
        ),
        # Detailed Lookup Table: Borough x Zone x Vendor x Hour
        _visual_container(
            16, 378, 1248, 328,
            vtype="tableEx",
            title="Bảng tra cứu chi tiết doanh thu theo quận, khu vực đón, nhà cung cấp và giờ cụ thể",
            projections={
                "Values": [
                    {"queryRef": "agg_revenue_location_vendor_hourly.Quận"},
                    {"queryRef": "agg_revenue_location_vendor_hourly.Khu vực đón"},
                    {"queryRef": "agg_revenue_location_vendor_hourly.Nhà cung cấp"},
                    {"queryRef": "agg_revenue_location_vendor_hourly.Giờ trong ngày"},
                    {"queryRef": "_Measures.Số chuyến theo giờ"},
                    {"queryRef": "_Measures.Doanh thu theo giờ"},
                    {"queryRef": "_Measures.DT bình quân theo giờ"},
                ]
            },
            select_items=[
                ("col", "agg_revenue_location_vendor_hourly", "Quận"),
                ("col", "agg_revenue_location_vendor_hourly", "Khu vực đón"),
                ("col", "agg_revenue_location_vendor_hourly", "Nhà cung cấp"),
                ("col", "agg_revenue_location_vendor_hourly", "Giờ trong ngày"),
                ("meas", "_Measures", "Số chuyến theo giờ"),
                ("meas", "_Measures", "Doanh thu theo giờ"),
                ("meas", "_Measures", "DT bình quân theo giờ"),
            ],
            order_by=("meas", "_Measures", "Doanh thu theo giờ", 2),
        ),
    ]

    for page_visuals in (p1_visuals, p2_visuals, p3_visuals, p4_visuals, p5_visuals):
        for idx, vc in enumerate(page_visuals):
            z_val = idx * 1000
            vc["z"] = z_val
            cfg = json.loads(vc["config"])
            cfg["layouts"][0]["position"]["z"] = z_val
            cfg["layouts"][0]["position"]["tabOrder"] = z_val
            vc["config"] = json.dumps(cfg, ensure_ascii=False)

    sections = [
        {"id": 0, "name": "ReportSection01", "displayName": "1. Tổng quan vận hành", "displayOption": 1, "width": 1280, "height": 720, "ordinal": 0, "visualContainers": p1_visuals, "config": "{}", "filters": "[]"},
        {"id": 1, "name": "ReportSection02", "displayName": "2. Bản đồ GIS & Thời gian", "displayOption": 1, "width": 1280, "height": 720, "ordinal": 1, "visualContainers": p2_visuals, "config": "{}", "filters": "[]"},
        {"id": 2, "name": "ReportSection03", "displayName": "3. Thanh toán & Dịch vụ", "displayOption": 1, "width": 1280, "height": 720, "ordinal": 2, "visualContainers": p3_visuals, "config": "{}", "filters": "[]"},
        {"id": 3, "name": "ReportSection04", "displayName": "4. Phân tích chuyên sâu", "displayOption": 1, "width": 1280, "height": 720, "ordinal": 3, "visualContainers": p4_visuals, "config": "{}", "filters": "[]"},
        {"id": 4, "name": "ReportSection05", "displayName": "5. Doanh thu Ngày & Giờ", "displayOption": 1, "width": 1280, "height": 720, "ordinal": 4, "visualContainers": p5_visuals, "config": "{}", "filters": "[]"},
    ]

    report_config = {
        "version": "5.59",
        "themeCollection": {
            "baseTheme": {"name": "CY26SU11", "version": "5.59", "type": 2},
            "customTheme": {"name": CUSTOM_THEME_NAME, "version": "5.59", "type": 1},
        },
        "activeSectionIndex": 0,
        "defaultDrillFilterOtherVisuals": True,
        "linguisticSchemaSyncVersion": 2,
        "settings": {
            "useNewFilterPaneExperience": True,
            "allowChangeFilterNeeded": True,
            "allowInlineExploration": True,
        },
    }

    return {
        "id": 0,
        "config": json.dumps(report_config, ensure_ascii=False),
        "layoutOptimization": 0,
        "resourcePackages": [
            {
                "resourcePackage": {
                    "disabled": False,
                    "items": [{"name": "CY26SU11", "path": "BaseThemes/CY26SU11.json", "type": 202}],
                    "name": "SharedResources",
                    "type": 2,
                }
            },
            {
                "resourcePackage": {
                    "disabled": False,
                    "items": [{"name": CUSTOM_THEME_NAME, "path": CUSTOM_THEME_NAME, "type": 201}],
                    "name": "RegisteredResources",
                    "type": 1,
                }
            },
        ],
        "sections": sections,
    }


def main() -> int:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    write_themes()

    pbip = {
        "version": "1.0",
        "artifacts": [{"report": {"path": "NYC_Taxi_BI_Nhom08.Report"}}],
        "settings": {"enableAutoRecovery": True},
    }
    (PBI_DIR / "NYC_Taxi_BI_Nhom08.pbip").write_text(json.dumps(pbip, indent=2), encoding="utf-8")

    (MODEL_DIR / "definition.pbism").write_text(json.dumps({"version": "1.0", "settings": {}}, indent=2), encoding="utf-8")
    (MODEL_DIR / ".platform").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                "metadata": {"type": "SemanticModel", "displayName": "NYC_Taxi_BI_Nhom08"},
                "config": {"version": "2.0", "logicalId": str(uuid.uuid4())},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    model_bim = build_model_bim()
    (MODEL_DIR / "model.bim").write_text(json.dumps(model_bim, indent=2, ensure_ascii=False), encoding="utf-8")

    (REPORT_DIR / "definition.pbir").write_text(
        json.dumps(
            {"version": "1.0", "datasetReference": {"byPath": {"path": "../NYC_Taxi_BI_Nhom08.SemanticModel"}, "byConnection": None}},
            indent=2,
        ),
        encoding="utf-8",
    )
    (REPORT_DIR / ".platform").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                "metadata": {"type": "Report", "displayName": "NYC_Taxi_BI_Nhom08"},
                "config": {"version": "2.0", "logicalId": str(uuid.uuid4())},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    report_json = build_report_json()
    (REPORT_DIR / "report.json").write_text(json.dumps(report_json, indent=2, ensure_ascii=False), encoding="utf-8")

    total_measures = len(model_bim["model"]["tables"][-1]["measures"])
    total_visuals = sum(len(s["visualContainers"]) for s in report_json["sections"])
    print(f"[PASS] Built Executive Power BI Project: {(PBI_DIR / 'NYC_Taxi_BI_Nhom08.pbip').relative_to(ROOT).as_posix()}")
    print(f"  - CustomTheme: RegisteredResources/{CUSTOM_THEME_NAME} (Navy/Gold/Teal/Coral + 100% Segoe UI)")
    print(f"  - SemanticModel: {len(model_bim['model']['tables'])} tables, {len(model_bim['model']['relationships'])} rels, {total_measures} measures")
    print(f"  - Report: {len(report_json['sections'])} pages, {total_visuals} visuals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
