"""Generate 4 publication-quality PNG diagrams for Phase 2 report:
1. 01_architecture_duckdb_dbt_mage.png  (Overall Architecture: Source -> Stage -> DDS -> OLAP -> Power BI)
2. 02_dds_star_schema.png               (Star Schema: Fact_Taxi_Trip + 7 Dimensions, clean layout)
3. 03_etl_pipeline_dag.png              (Automated ETL Pipeline DAG: Mage.ai + dbt + Parquet Export)
4. 04_dashboard_wireframe.png           (4-Page Power BI Dashboard Wireframe)
"""
from __future__ import annotations
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs/reports/phase-02-dds-design/figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "savefig.facecolor": "white",
    "axes.facecolor": "white",
})

NAVY = "#1B365D"
BLUE_FILL = "#EDF3FA"
BLUE_EDGE = "#3A6EA5"
FACT_FILL = "#DCE8F7"
TEAL_FILL = "#E8F5F2"
TEAL_EDGE = "#2A7B6F"
AMBER_FILL = "#FFF7E6"
AMBER_EDGE = "#B87A14"
GRAY_FILL = "#F5F6F8"
GRAY_EDGE = "#6C7A89"
PURPLE_FILL = "#F2EEFA"
PURPLE_EDGE = "#6B4C9A"
TEXT_DARK = "#1A1A1A"
TEXT_MUTED = "#4A5568"


def draw_box(ax, x, y, w, h, title, body="", fc=BLUE_FILL, ec=BLUE_EDGE,
             title_size=9.5, body_size=7.8, lw=1.4, header_h=None, title_color=NAVY):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2
    )
    ax.add_patch(box)
    if header_h:
        hdr = FancyBboxPatch(
            (x, y + h - header_h), w, header_h,
            boxstyle="round,pad=0.012,rounding_size=0.018",
            facecolor=ec, edgecolor=ec, linewidth=0.8, zorder=3
        )
        ax.add_patch(hdr)
        ax.text(x + w / 2, y + h - header_h / 2, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color="white", zorder=4)
        if body:
            ax.text(x + 0.015, y + h - header_h - 0.018, body, ha="left", va="top",
                    fontsize=body_size, color=TEXT_DARK, linespacing=1.32, zorder=4)
    else:
        if body:
            ax.text(x + w / 2, y + h - 0.022, title, ha="center", va="top",
                    fontsize=title_size, fontweight="bold", color=title_color, zorder=4)
            ax.text(x + w / 2, y + h / 2 - 0.016, body, ha="center", va="center",
                    fontsize=body_size, color=TEXT_DARK, linespacing=1.3, zorder=4)
        else:
            ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                    fontsize=title_size, fontweight="bold", color=title_color, zorder=4)


def arrow(ax, p1, p2, color="#3A506B", lw=1.5, style="-|>", ls="-", rad=0.0):
    arr = FancyArrowPatch(
        p1, p2,
        arrowstyle=style, mutation_scale=12,
        color=color, linewidth=lw, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}", zorder=5
    )
    ax.add_patch(arr)


def make_architecture():
    fig, ax = plt.subplots(figsize=(11.8, 8.0))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.985, "KIẾN TRÚC KHO DỮ LIỆU NYC YELLOW TAXI 2024–2025",
            ha="center", va="top", fontsize=13.2, fontweight="bold", color=NAVY)
    ax.text(0.5, 0.950, "DuckDB (In-Process OLAP)  +  dbt (Transform & Tests)  +  Mage.ai (Orchestrator)  +  Parquet → Power BI",
            ha="center", va="top", fontsize=9.0, color=TEXT_MUTED)

    # Tier 1: Sources (top: 0.905, plenty of gap below subtitle)
    draw_box(ax, 0.02, 0.775, 0.96, 0.13, "TIER 1: NGUỒN DỮ LIỆU GỐC (data/)", "",
             fc=GRAY_FILL, ec=GRAY_EDGE, title_size=9.2, header_h=0.032)
    draw_box(ax, 0.04, 0.788, 0.34, 0.078, "24 Tệp Parquet Yellow Taxi",
             "2024 (19 cột) & 2025 (20 cột + CBD)\n89.892.322 bản ghi (~1,52 GB)", fc="white", ec=GRAY_EDGE, title_size=8.4, body_size=7.2)
    draw_box(ax, 0.41, 0.788, 0.25, 0.078, "Taxi Zones Lookup (CSV)",
             "taxi+_zone_lookup.csv\n265 LocationID (5 Quận + EWR/N/A)", fc="white", ec=GRAY_EDGE, title_size=8.4, body_size=7.2)
    draw_box(ax, 0.69, 0.788, 0.27, 0.078, "Taxi Zones Boundary (Shapefile)",
             "taxi_zones.shp / .dbf / .prj\n263 Polygons (EPSG:2263)", fc="white", ec=GRAY_EDGE, title_size=8.4, body_size=7.2)

    # DuckDB container (top 0.735, title sits cleanly in its own band 0.700-0.730)
    outer = FancyBboxPatch((0.02, 0.155), 0.96, 0.58, boxstyle="round,pad=0.008,rounding_size=0.015",
                           facecolor="#FAFBFD", edgecolor=NAVY, linewidth=1.6, linestyle="--", zorder=1)
    ax.add_patch(outer)
    ax.text(0.035, 0.722, "DUCKDB WAREHOUSE  (data/duckdb/warehouse.duckdb  •  memory_limit='4GB', temp_directory='./tmp/duckdb_spill')",
            ha="left", va="center", fontsize=8.2, fontweight="bold", color=NAVY,
            bbox=dict(boxstyle="round,pad=0.18", fc="#FAFBFD", ec="none"), zorder=6)

    # Control / ETL Metadata (top 0.680 — clear gap under container title)
    draw_box(ax, 0.035, 0.505, 0.22, 0.175, "CONTROL (schema: etl)",
             "• etl.metadata\n  (source_name, lset, cet)\n• etl.batch_run\n  (SHA-256, rows, status)\n\nĐiều phối: Mage.ai",
             fc=AMBER_FILL, ec=AMBER_EDGE, title_size=8.3, body_size=7.2, header_h=0.032)

    # Tier 2: Staging
    draw_box(ax, 0.28, 0.505, 0.685, 0.175, "TIER 2: STAGING LAYER  (schema: stage — DuckDB native read_parquet / spatial)", "",
             fc=BLUE_FILL, ec=BLUE_EDGE, title_size=8.4, header_h=0.032)
    draw_box(ax, 0.295, 0.518, 0.22, 0.118, "stage.yellow_tripdata",
             "89.888.448 dòng hợp lệ\nChuẩn hóa 19/20 cột\n+ SHA-256 & RowNumber", fc="white", ec=BLUE_EDGE, title_size=7.9, body_size=6.9)
    draw_box(ax, 0.528, 0.518, 0.185, 0.118, "stage.quarantine_tripdata",
             "3.874 dòng cách ly:\n• Ngoài 2024–25 (59)\n• Drop<Pick (3.810)\n• Trùng 100% (5)", fc="white", ec="#C0392B", title_size=7.6, body_size=6.7, title_color="#922B21")
    draw_box(ax, 0.726, 0.518, 0.225, 0.118, "stage.taxi_zone_lookup\n& taxi_zone_boundary",
             "265 vùng CSV + 263\nGeoJSON (EPSG:4326)", fc="white", ec=BLUE_EDGE, title_size=7.7, body_size=6.8)

    # Tier 3: DDS
    draw_box(ax, 0.035, 0.320, 0.93, 0.140, "TIER 3: DIMENSIONAL DATA STORE — STAR SCHEMA  (schema: dds — dbt-duckdb + Automated Tests)", "",
             fc=TEAL_FILL, ec=TEAL_EDGE, title_size=8.4, header_h=0.031)
    draw_box(ax, 0.05, 0.332, 0.54, 0.085, "7 Conformed Dimensions (Sentinel Unknown = -1)",
             "Dim_Date (763: 2024→01/2026)  •  Dim_Time (1.441)  •  Dim_Location (266 + GeoJSON)\nDim_Vendor (5)  •  Dim_PaymentType (8)  •  Dim_RateCode (8)  •  Dim_PassengerGroup (7)",
             fc="white", ec=TEAL_EDGE, title_size=8.0, body_size=7.0)
    draw_box(ax, 0.615, 0.332, 0.335, 0.085, "dds.Fact_Taxi_Trip (Transactional Fact)",
             "PK: TripKey (SHA-256) • 10 FKs NOT NULL\nMeasures (DOUBLE) • Flags KPI • Lineage",
             fc=FACT_FILL, ec=NAVY, title_size=8.0, body_size=7.0)

    # Tier 4: OLAP Cube
    draw_box(ax, 0.035, 0.172, 0.93, 0.108, "TIER 4: OLAP CUBE LAYER  (schema: olap — dbt SQL: ROLLUP / CUBE / GROUPING SETS / GROUPING())", "",
             fc=PURPLE_FILL, ec=PURPLE_EDGE, title_size=8.3, header_h=0.030)
    draw_box(ax, 0.05, 0.181, 0.295, 0.060, "olap.cube_trip_revenue",
             "ROLLUP Time/Zone × CUBE Vendor/Pay", fc="white", ec=PURPLE_EDGE, title_size=7.7, body_size=6.8)
    draw_box(ax, 0.36, 0.181, 0.295, 0.060, "olap.cube_pickup_dropoff_time",
             "ROLLUP Date × TimeOfDay/Hour/Weekend", fc="white", ec=PURPLE_EDGE, title_size=7.7, body_size=6.8)
    draw_box(ax, 0.67, 0.181, 0.28, 0.060, "olap.cube_passenger_rate + Aggs",
             "CUBE Group/Rate/Distance + Routes/GIS", fc="white", ec=PURPLE_EDGE, title_size=7.7, body_size=6.8)

    # BI Consumption Layer
    draw_box(ax, 0.02, 0.018, 0.96, 0.102, "TẦNG KHAI THÁC BI & PHÂN TÍCH  (Mage.ai Data Exporter: COPY ... TO PARQUET)", "",
             fc=AMBER_FILL, ec=AMBER_EDGE, title_size=8.4, header_h=0.029)
    draw_box(ax, 0.04, 0.028, 0.30, 0.055, "data/exports/parquet/*.parquet",
             "Nén ZSTD + taxi_zones_wgs84.geojson", fc="white", ec=AMBER_EDGE, title_size=7.9, body_size=6.9)
    draw_box(ax, 0.37, 0.028, 0.30, 0.055, "Power BI Desktop (4 Trang)",
             "Get Data → Parquet • DAX • GIS Map", fc="white", ec=AMBER_EDGE, title_size=7.9, body_size=6.9)
    draw_box(ax, 0.70, 0.028, 0.26, 0.055, "5 Phép toán OLAP (DuckDB)",
             "Roll-up, Drill-down, Slice, Dice, Pivot", fc="white", ec=AMBER_EDGE, title_size=7.9, body_size=6.9)

    # Clean vertical arrows placed to the right of the DuckDB Warehouse title label (x >= 0.86) or routing straight into the DuckDB border
    arrow(ax, (0.21, 0.775), (0.21, 0.737))
    arrow(ax, (0.535, 0.775), (0.535, 0.737))
    arrow(ax, (0.825, 0.775), (0.825, 0.737))
    arrow(ax, (0.255, 0.59), (0.28, 0.59), ls="--", color=AMBER_EDGE)
    arrow(ax, (0.50, 0.505), (0.50, 0.462))
    arrow(ax, (0.59, 0.374), (0.615, 0.374), color=NAVY)
    arrow(ax, (0.50, 0.320), (0.50, 0.282))
    arrow(ax, (0.19, 0.172), (0.19, 0.123))
    arrow(ax, (0.34, 0.055), (0.37, 0.055), color=AMBER_EDGE)
    arrow(ax, (0.83, 0.172), (0.83, 0.123), color=PURPLE_EDGE)

    plt.tight_layout(pad=0.3)
    plt.savefig(FIG_DIR / "01_architecture_duckdb_dbt_mage.png", dpi=240, bbox_inches="tight")
    plt.close()


def make_star_schema():
    fig, ax = plt.subplots(figsize=(12.0, 8.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.975, "MÔ HÌNH HÌNH SAO DDS (STAR SCHEMA — DUCKDB / DBT)",
            ha="center", va="top", fontsize=13.5, fontweight="bold", color=NAVY)
    ax.text(0.5, 0.942, "Grain: 1 cuốc xe Yellow Taxi hoàn tất (89.888.448 dòng)  •  10 Khóa ngoại NOT NULL  •  Sentinel Unknown (-1)",
            ha="center", va="top", fontsize=9.0, color=TEXT_MUTED)

    # Center Fact
    fact_body = (
        "PK  TripKey  VARCHAR(64) [SHA-256]\n"
        "FK  PickupDateKey, DropoffDateKey  INT\n"
        "FK  PickupTimeKey, DropoffTimeKey  INT\n"
        "FK  PickupLocationKey, DropoffLocationKey\n"
        "FK  VendorKey, PaymentTypeKey  INT\n"
        "FK  RateCodeKey, PassengerGroupKey  INT\n"
        "──────────────────────────────────────\n"
        "Measures (Base — BIGINT / DOUBLE):\n"
        "  passenger_count, trip_distance_miles\n"
        "  trip_distance_bucket (6 mức cự ly)\n"
        "  fare_amount_usd, extra_usd, mta_tax_usd\n"
        "  tip_amount_usd, tolls_amount_usd\n"
        "  improvement_surcharge_usd, airport_fee_usd\n"
        "  congestion_surcharge_usd, cbd_congestion_fee_usd\n"
        "  total_amount_usd\n"
        "──────────────────────────────────────\n"
        "Derived & Flags & Lineage:\n"
        "  duration_seconds, duration_minutes, speed_mph\n"
        "  is_tip_eligible, is_speed_eligible, is_valid_for_kpi\n"
        "  source_has_cbd_column, store_and_forward_flag\n"
        "  quality_flags, source_file, source_row_number"
    )
    draw_box(ax, 0.345, 0.18, 0.31, 0.68, "dds.Fact_Taxi_Trip", fact_body,
             fc=FACT_FILL, ec=NAVY, title_size=10.0, body_size=7.4, lw=2.0, header_h=0.044)

    # Left Dims (Role-playing!)
    draw_box(ax, 0.02, 0.66, 0.25, 0.25, "dds.Dim_Date  (763 dòng)",
             "PK  DateKey INT (YYYYMMDD, -1)\nAK  FullDate (2024-01→2026-01)\n     Year, Quarter, QuarterName\n     Month, MonthName, YearMonth\n     Day, DayOfWeekISO, DayName\n     IsWeekend, IsHoliday",
             fc=BLUE_FILL, ec=BLUE_EDGE, title_size=8.8, body_size=7.3, header_h=0.036)

    draw_box(ax, 0.02, 0.39, 0.25, 0.22, "dds.Dim_Time  (1.441 dòng)",
             "PK  TimeKey INT (HHMM, -1)\n     TimeValue TIME\n     Hour (0–23), Minute (0–59)\n     TimeLabel ('HH:MM')\n     TimeOfDay (5 khung giờ)\n     IsRushHour BOOLEAN",
             fc=BLUE_FILL, ec=BLUE_EDGE, title_size=8.8, body_size=7.3, header_h=0.036)

    draw_box(ax, 0.02, 0.10, 0.25, 0.24, "dds.Dim_Location  (266 dòng)",
             "PK  LocationKey INT (-1, 1..265)\nAK  LocationID INT\n     Borough (5 Quận, EWR, N/A)\n     Zone, ServiceZone\n     HasPolygonGeometry BOOLEAN\n     GeometryGeoJSON (EPSG:4326)",
             fc=BLUE_FILL, ec=BLUE_EDGE, title_size=8.8, body_size=7.3, header_h=0.036)

    # Right Dims
    draw_box(ax, 0.73, 0.72, 0.25, 0.19, "dds.Dim_Vendor  (5 dòng)",
             "PK  VendorKey INT (-1, 1..4)\nAK  VendorID (1, 2, 6, 7)\n     VendorName\n     VendorAbbreviation\n     (CMT, VTS/Curb, Myle, Helix)",
             fc=TEAL_FILL, ec=TEAL_EDGE, title_size=8.8, body_size=7.3, header_h=0.036)

    draw_box(ax, 0.73, 0.50, 0.25, 0.18, "dds.Dim_PaymentType  (8 dòng)",
             "PK  PaymentTypeKey INT (-1,1..7)\nAK  PaymentTypeID (0..6)\n     PaymentTypeName\n     IsDigitalPayment BOOLEAN",
             fc=TEAL_FILL, ec=TEAL_EDGE, title_size=8.8, body_size=7.3, header_h=0.036)

    draw_box(ax, 0.73, 0.28, 0.25, 0.18, "dds.Dim_RateCode  (8 dòng)",
             "PK  RateCodeKey INT (-1, 1..7)\nAK  RateCodeID (1..6, 99)\n     RateCodeName\n     IsFlatRate BOOLEAN",
             fc=TEAL_FILL, ec=TEAL_EDGE, title_size=8.8, body_size=7.3, header_h=0.036)

    draw_box(ax, 0.73, 0.06, 0.25, 0.18, "dds.Dim_PassengerGroup (7)",
             "PK  PassengerGroupKey (-1,1..6)\nAK  GroupCode (solo, 2_4, 5+...)\n     GroupName\n     MinPassengers, MaxPassengers",
             fc=TEAL_FILL, ec=TEAL_EDGE, title_size=8.6, body_size=7.3, header_h=0.036)

    # Clean orthogonal connectors with non-overlapping pill labels
    def rel(p1, p2, label, lx, ly):
        arrow(ax, p1, p2, color="#34495E", lw=1.4)
        ax.text(lx, ly, label, ha="center", va="center", fontsize=6.9, color=NAVY,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#CBD5E0", lw=0.8), zorder=6)

    rel((0.27, 0.77), (0.345, 0.75), "1 → N\nPickup/Dropoff\nDateKey", 0.307, 0.815)
    rel((0.27, 0.50), (0.345, 0.55), "1 → N\nPickup/Dropoff\nTimeKey", 0.307, 0.455)
    rel((0.27, 0.23), (0.345, 0.33), "1 → N\nPickup/Dropoff\nLocationKey", 0.307, 0.215)

    rel((0.73, 0.80), (0.655, 0.76), "1 → N\nVendorKey", 0.693, 0.835)
    rel((0.73, 0.59), (0.655, 0.59), "1 → N\nPaymentKey", 0.693, 0.635)
    rel((0.73, 0.37), (0.655, 0.41), "1 → N\nRateCodeKey", 0.693, 0.345)
    rel((0.73, 0.16), (0.655, 0.24), "1 → N\nPassGroupKey", 0.693, 0.145)

    ax.text(0.5, 0.02, "Ghi chú: 3 chiều bên trái (Dim_Date, Dim_Time, Dim_Location) đóng vai trò Role-Playing (Pickup & Dropoff độc lập). Mã vùng 264–265 có GeometryGeoJSON = NULL.",
            ha="center", va="bottom", fontsize=7.8, style="italic", color=TEXT_MUTED)

    plt.tight_layout(pad=0.25)
    plt.savefig(FIG_DIR / "02_dds_star_schema.png", dpi=240, bbox_inches="tight")
    plt.close()


def make_etl_dag():
    fig, ax = plt.subplots(figsize=(11.5, 5.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.96, "LUỒNG TỰ ĐỘNG HÓA ETL PIPELINE (MAGE.AI + DBT + DUCKDB)",
            ha="center", va="top", fontsize=13, fontweight="bold", color=NAVY)
    ax.text(0.5, 0.905, "Điều phối theo DAG • Quản lý Watermark (etl.metadata) • Chạy DuckDB SQL trực tiếp (không OOM Pandas) • Fail-Fast Gate",
            ha="center", va="top", fontsize=8.8, color=TEXT_MUTED)

    # Row 1 -> Row 2 flow
    draw_box(ax, 0.02, 0.56, 0.17, 0.26, "1. CUSTOM",
             "init_duckdb\n──────────\nTạo 4 schema:\netl, stage, dds, olap\n& etl.metadata",
             fc=AMBER_FILL, ec=AMBER_EDGE, title_size=8.4, body_size=7.3, header_h=0.05)

    draw_box(ax, 0.22, 0.56, 0.17, 0.26, "2. DATA LOADER",
             "get_lset_cet\n──────────\nĐọc watermark\nlset/cet & check\nSHA-256 30 file",
             fc=BLUE_FILL, ec=BLUE_EDGE, title_size=8.4, body_size=7.3, header_h=0.05)

    draw_box(ax, 0.43, 0.69, 0.23, 0.17, "3a. LOADER (DuckDB SQL)",
             "load_stage_trips: read_parquet\n(union_by_name) + Quarantine",
             fc=BLUE_FILL, ec=BLUE_EDGE, title_size=8.0, body_size=7.1, header_h=0.045)
    draw_box(ax, 0.43, 0.48, 0.23, 0.17, "3b & 3c. LOADER (CSV + GIS)",
             "load_stage_zones & boundary\n(ST_Read → GeoJSON EPSG:4326)",
             fc=BLUE_FILL, ec=BLUE_EDGE, title_size=8.0, body_size=7.1, header_h=0.045)

    draw_box(ax, 0.71, 0.56, 0.27, 0.26, "4. DBT MODELS (dds dims)",
             "7 Conformed Dimensions\n────────────────────\nDim_Date, Dim_Time, Dim_Location\nDim_Vendor, Dim_PaymentType\nDim_RateCode, Dim_PassengerGroup",
             fc=TEAL_FILL, ec=TEAL_EDGE, title_size=8.3, body_size=7.2, header_h=0.05)

    # Bottom row (Right to Left or Left to Right — let's do clean Left to Right!)
    draw_box(ax, 0.02, 0.11, 0.22, 0.26, "5. DBT MODEL (dds fact)",
             "fact_taxi_trip\n──────────────\nTripKey SHA-256\n10 FKs COALESCE(-1)\nFlags KPI + ORDER BY",
             fc=FACT_FILL, ec=NAVY, title_size=8.3, body_size=7.2, header_h=0.05)

    draw_box(ax, 0.275, 0.11, 0.22, 0.26, "6. DBT TEST (Gate)",
             "Quality & Reconcile\n──────────────\n16 Integrity checks\n8 Reconcile (<=0.01$)\nFail-fast nếu lỗi",
             fc="#FDEDEC", ec="#C0392B", title_size=8.3, body_size=7.2, header_h=0.05)

    draw_box(ax, 0.53, 0.11, 0.22, 0.26, "7. DBT OLAP CUBES",
             "Schema: olap\n──────────────\n3 Cubes (ROLLUP/CUBE)\n+ agg_hourly/daily\n+ agg_routes & spatial",
             fc=PURPLE_FILL, ec=PURPLE_EDGE, title_size=8.3, body_size=7.2, header_h=0.05)

    draw_box(ax, 0.785, 0.11, 0.195, 0.26, "8. DATA EXPORTER",
             "export_parquet\n──────────────\nCOPY TO PARQUET\n(ZSTD) + GeoJSON\n→ Power BI Desktop",
             fc=AMBER_FILL, ec=AMBER_EDGE, title_size=8.3, body_size=7.2, header_h=0.05)

    # Top arrows
    arrow(ax, (0.19, 0.69), (0.22, 0.69))
    arrow(ax, (0.39, 0.73), (0.43, 0.77))
    arrow(ax, (0.39, 0.64), (0.43, 0.56))
    arrow(ax, (0.66, 0.77), (0.71, 0.72))
    arrow(ax, (0.66, 0.56), (0.71, 0.63))

    # Connector from Step 4 down-left to Step 5
    ax.plot([0.845, 0.845, 0.13, 0.13], [0.56, 0.425, 0.425, 0.385], color="#3A506B", lw=1.5, zorder=4)
    arrow(ax, (0.13, 0.40), (0.13, 0.37))

    # Bottom arrows
    arrow(ax, (0.24, 0.24), (0.275, 0.24))
    arrow(ax, (0.495, 0.24), (0.53, 0.24))
    arrow(ax, (0.75, 0.24), (0.785, 0.24))

    ax.text(0.5, 0.025, "Trigger: Run@once (Phát triển/Kiểm thử)  •  CRON '0 2 5 * *' (Tự động nạp định kỳ hàng tháng theo etl.metadata)",
            ha="center", va="bottom", fontsize=8.0, style="italic", color=TEXT_MUTED)

    plt.tight_layout(pad=0.25)
    plt.savefig(FIG_DIR / "03_etl_pipeline_dag.png", dpi=240, bbox_inches="tight")
    plt.close()


def make_dashboard_wireframe():
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 6.8))
    fig.suptitle("BỐ CỤC WIREFRAME 4 TRANG DASHBOARD POWER BI (KẾT NỐI PARQUET + GEOJSON)",
                 fontsize=12.5, fontweight="bold", color=NAVY, y=0.98)

    pages = [
        ("Trang 1: Tổng quan Điều hành (BR-01, BR-02, BR-06, AR-04)", [
            (0.03, 0.84, 0.94, 0.11, "Global Slicers: Year | Month | Borough | Vendor | Payment", GRAY_FILL, GRAY_EDGE),
            (0.03, 0.66, 0.22, 0.14, "KPI: Số chuyến\n+ MoM% / YoY%", BLUE_FILL, BLUE_EDGE),
            (0.27, 0.66, 0.22, 0.14, "KPI: Doanh thu\n+ MoM% / YoY%", BLUE_FILL, BLUE_EDGE),
            (0.51, 0.66, 0.22, 0.14, "KPI: Hành khách\n(% Missing)", BLUE_FILL, BLUE_EDGE),
            (0.75, 0.66, 0.22, 0.14, "KPI: USD/Chuyến\n(Avg RPT)", BLUE_FILL, BLUE_EDGE),
            (0.03, 0.34, 0.58, 0.28, "Combo Chart: Chuyến & Doanh thu\nDrill-down: Năm → Quý → Tháng → Ngày", TEAL_FILL, TEAL_EDGE),
            (0.64, 0.34, 0.33, 0.28, "Bar/Donut: Thị phần\n4 Vendor (CMT/VTS/Myle/Helix)", TEAL_FILL, TEAL_EDGE),
            (0.03, 0.04, 0.58, 0.26, "Bảng Top N Tuyến phổ biến (DENSE_RANK)\nPickup Zone → Dropoff Zone | Chuyến | $", AMBER_FILL, AMBER_EDGE),
            (0.64, 0.04, 0.33, 0.26, "Stacked Bar:\nDoanh thu theo Borough", AMBER_FILL, AMBER_EDGE),
        ]),
        ("Trang 2: Bản đồ GIS & Thời gian (BR-04, AR-05a, AR-05b)", [
            (0.03, 0.84, 0.68, 0.11, "Slicers: Year | Month | Vai trò [Pickup/Dropoff] | Borough", GRAY_FILL, GRAY_EDGE),
            (0.73, 0.84, 0.24, 0.11, "Card: Zone 264/265\n(Thiếu Polygon)", "#FDEDEC", "#C0392B"),
            (0.03, 0.40, 0.45, 0.40, "BẢN ĐỒ KHÔNG GIAN GIS\n(263 Polygon EPSG:4326)\nMật độ Lượt đón / Lượt trả\nTooltip: Zone, Chuyến, $", TEAL_FILL, TEAL_EDGE),
            (0.51, 0.40, 0.46, 0.40, "MA TRẬN DOANH THU\nHàng: 5 Quận + EWR/Unknown\nCột: Tháng 1 → Tháng 12\n(Conditional Color Scale)", BLUE_FILL, BLUE_EDGE),
            (0.03, 0.04, 0.56, 0.32, "Line Chart: Xu hướng 24 Giờ (00h–23h)\nTách đường Weekday vs Weekend\n(Lượt đón, Lượt trả, Doanh thu/chuyến)", PURPLE_FILL, PURPLE_EDGE),
            (0.62, 0.04, 0.35, 0.32, "Heatmap Matrix:\nThứ trong tuần × Khung giờ\n(5 TimeOfDay buckets)", AMBER_FILL, AMBER_EDGE),
        ]),
        ("Trang 3: Thanh toán, Nhóm khách & Dịch vụ (BR-03, BR-05, AR-01)", [
            (0.03, 0.84, 0.94, 0.11, "Slicers: Year | Month | Borough | RateCode | PaymentType", GRAY_FILL, GRAY_EDGE),
            (0.03, 0.44, 0.46, 0.36, "100% Stacked Column (BR-03)\nCơ cấu Thanh toán qua 24 Tháng\n(Credit, Cash, Flex Fare=0, Dispute)", BLUE_FILL, BLUE_EDGE),
            (0.52, 0.44, 0.45, 0.36, "Matrix / Clustered Bar (BR-05)\nNhóm khách (Solo, 2–4, 5+, Missing)\n× Loại cước × 6 mức cự ly dặm", TEAL_FILL, TEAL_EDGE),
            (0.03, 0.04, 0.62, 0.36, "Combo / Scatter Chart (AR-01)\nSo sánh % Tip TB (Thẻ) & Tốc độ TB (<=80 mph)\ntheo từng RateCode (Standard, JFK, Newark...)", PURPLE_FILL, PURPLE_EDGE),
            (0.68, 0.04, 0.29, 0.36, "Bảng Mẫu số Minh bạch\nTip_Eligible_Trips\nSpeed_Eligible_Trips\n(% loại ngoại lệ >80 mph)", AMBER_FILL, AMBER_EDGE),
        ]),
        ("Trang 4: Phân tích Chuyên sâu Nguyên nhân (AR-02, AR-03, AR-04)", [
            (0.03, 0.84, 0.94, 0.11, "Slicers: Năm (2024/2025) | Kỳ so sánh (Tháng 5 vs Tháng 6) | Borough", GRAY_FILL, GRAY_EDGE),
            (0.03, 0.44, 0.46, 0.36, "Waterfall Decomposition (AR-02)\nPhân rã Δ Doanh thu Tháng 5 → 6:\nHiệu ứng Số chuyến + Hiệu ứng Giá\n+ Số ngày cuối tuần", PURPLE_FILL, PURPLE_EDGE),
            (0.52, 0.44, 0.45, 0.36, "Stacked Components / Trip (AR-03)\nThành phần USD/chuyến 2024 vs 2025:\nFare + Tip + Tolls + Congestion +\nAirport + CBD Congestion Fee (2025)", AMBER_FILL, AMBER_EDGE),
            (0.03, 0.04, 0.62, 0.36, "Bảng Đối chiếu Tăng trưởng MoM & YoY (AR-04)\nTháng | Chuyến | MoM% | YoY% | Doanh thu | MoM% | YoY%\n(Kỳ thiếu hiển thị 'Chưa có dữ liệu')", BLUE_FILL, BLUE_EDGE),
            (0.68, 0.04, 0.29, 0.36, "Smart Narrative\nDiễn giải định lượng\nđộng lực tăng RPT\n& biến động T5/T6", TEAL_FILL, TEAL_EDGE),
        ]),
    ]

    for ax, (ptitle, rects) in zip(axes.flat, pages):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        frame = FancyBboxPatch((0.005, 0.005), 0.99, 0.99, boxstyle="round,pad=0.005,rounding_size=0.02",
                               facecolor="white", edgecolor=NAVY, linewidth=1.2, zorder=1)
        ax.add_patch(frame)
        ax.set_title(ptitle, fontsize=8.6, fontweight="bold", color=NAVY, pad=6)
        for x, y, w, h, lbl, fc, ec in rects:
            b = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.015",
                               facecolor=fc, edgecolor=ec, linewidth=1.0, zorder=2)
            ax.add_patch(b)
            ax.text(x + w / 2, y + h / 2, lbl, ha="center", va="center",
                    fontsize=6.6, color=TEXT_DARK, linespacing=1.22, zorder=3)

    plt.tight_layout(rect=[0, 0, 1, 0.94], pad=0.8)
    plt.savefig(FIG_DIR / "04_dashboard_wireframe.png", dpi=240, bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    make_architecture()
    make_star_schema()
    make_etl_dag()
    make_dashboard_wireframe()
    print("Generated 4 Phase 2 diagrams in:", FIG_DIR)
