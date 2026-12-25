"""Generate a crisp 300 DPI academic black-and-white Star Schema diagram (Times New Roman, Crow's Foot)
matching textbook ERD styling for dds.Fact_Taxi_Trip and its 7 Conformed Dimensions.
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

OUT_PATH = Path(__file__).resolve().parents[1] / "docs/reports/phase-03-final/figures/fig_dds_star_schema_bw.png"

plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = ["Times New Roman", "DejaVu Serif"]


def draw_table_box(ax, x, y_top, w, title, rows, row_h=0.31, header_h=0.52, lw=1.15, font_sz=9.0, title_sz=10.2):
    """Draw a classic white box with black border, centered bold title, rule, and PK/FK/ETL rows.
    Returns dict mapping row_name -> (y_center, x_left, x_right) and bottom y coordinate.
    """
    total_h = header_h + len(rows) * row_h + 0.16
    y_bot = y_top - total_h
    rect = Rectangle((x, y_bot), w, total_h, facecolor="#FFFFFF", edgecolor="#000000", linewidth=lw, zorder=3)
    ax.add_patch(rect)

    # Header separator line
    y_sep = y_top - header_h
    ax.plot([x, x + w], [y_sep, y_sep], color="#000000", linewidth=lw, zorder=4)

    # Bold centered title
    ax.text(
        x + w / 2.0,
        y_top - header_h / 2.0,
        title,
        ha="center",
        va="center",
        fontsize=title_sz,
        fontweight="bold",
        color="#000000",
        zorder=5,
    )

    row_anchors = {}
    tag_x = x + 0.12
    name_x = x + 0.64
    for idx, (tag, name) in enumerate(rows):
        yc = y_sep - 0.10 - (idx + 0.5) * row_h
        if tag:
            ax.text(
                tag_x,
                yc,
                tag,
                ha="left",
                va="center",
                fontsize=font_sz - 0.4,
                fontweight="bold",
                color="#000000",
                zorder=5,
            )
        ax.text(
            name_x,
            yc,
            name,
            ha="left",
            va="center",
            fontsize=font_sz,
            fontweight="normal",
            color="#000000",
            zorder=5,
        )
        row_anchors[name] = (yc, x, x + w)

    return row_anchors, y_bot


def draw_crows_foot(ax, x_dim, y_dim, x_fact, y_fact, side="left", stub=0.16, lw=0.85):
    """Draw a clean Crow's Foot connector: one-tick '+' on Dimension side, crow's foot '<' on Fact side."""
    direction = 1.0 if side == "left" else -1.0
    x_d1 = x_dim + direction * stub
    x_f1 = x_fact - direction * 0.22

    # Main polyline: dim -> stub -> fact_foot_base -> fact_edge
    ax.plot([x_dim, x_d1, x_f1, x_fact], [y_dim, y_dim, y_fact, y_fact], color="#000000", linewidth=lw, zorder=2)

    # One-side vertical bar ("1") near Dimension edge
    tx = x_dim + direction * 0.09
    ax.plot([tx, tx], [y_dim - 0.08, y_dim + 0.08], color="#000000", linewidth=lw, zorder=4)

    # Many-side crow's foot ("<") at Fact edge
    ax.plot([x_f1, x_fact], [y_fact, y_fact + 0.095], color="#000000", linewidth=lw, zorder=4)
    ax.plot([x_f1, x_fact], [y_fact, y_fact - 0.095], color="#000000", linewidth=lw, zorder=4)


def main():
    fig, ax = plt.subplots(figsize=(10.5, 11.2), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 13.4)
    ax.axis("off")

    # Center Fact table
    fact_rows = [
        ("PK", "TripKey"),
        ("FK", "PickupDateKey"),
        ("FK", "DropoffDateKey"),
        ("FK", "PickupTimeKey"),
        ("FK", "DropoffTimeKey"),
        ("FK", "PickupLocationKey"),
        ("FK", "DropoffLocationKey"),
        ("FK", "VendorKey"),
        ("FK", "PaymentTypeKey"),
        ("FK", "RateCodeKey"),
        ("FK", "PassengerGroupKey"),
        ("", "passenger_count"),
        ("", "trip_distance_miles"),
        ("", "trip_distance_bucket"),
        ("", "fare_amount_usd"),
        ("", "extra_usd"),
        ("", "mta_tax_usd"),
        ("", "tip_amount_usd"),
        ("", "tolls_amount_usd"),
        ("", "improvement_surcharge_usd"),
        ("", "congestion_surcharge_usd"),
        ("", "airport_fee_usd"),
        ("", "cbd_congestion_fee_usd"),
        ("", "total_amount_usd"),
        ("", "duration_seconds"),
        ("", "duration_minutes"),
        ("", "speed_mph"),
        ("", "store_and_forward_flag"),
        ("", "source_has_cbd_column"),
        ("", "is_tip_eligible"),
        ("", "is_speed_eligible"),
        ("", "is_valid_for_kpi"),
        ("", "quality_flags"),
        ("ETL", "source_file"),
        ("ETL", "source_row_number"),
        ("ETL", "dw_loaded_at"),
    ]
    fact_anchors, _ = draw_table_box(
        ax,
        x=4.35,
        y_top=12.95,
        w=3.90,
        title="Fact_Taxi_Trip",
        rows=fact_rows,
        row_h=0.315,
        header_h=0.56,
        lw=1.35,
        font_sz=9.0,
        title_sz=10.6,
    )

    # Left Dimensions (4 boxes)
    left_x, left_w = 0.25, 3.25
    dim_date_anchors, y_bot = draw_table_box(
        ax, left_x, 13.10, left_w, "Dim_Date",
        [
            ("PK", "DateKey"),
            ("", "FullDate"),
            ("", "Year"),
            ("", "Quarter"),
            ("", "QuarterName"),
            ("", "Month"),
            ("", "YearMonth"),
            ("", "DayOfWeekISO"),
            ("", "IsWeekend"),
            ("", "IsHoliday"),
        ],
        row_h=0.295, header_h=0.48, font_sz=8.8, title_sz=10.0,
    )
    dim_time_anchors, y_bot = draw_table_box(
        ax, left_x, y_bot - 0.36, left_w, "Dim_Time",
        [
            ("PK", "TimeKey"),
            ("", "TimeValue"),
            ("", "Hour"),
            ("", "Minute"),
            ("", "TimeLabel"),
            ("", "TimeOfDay"),
            ("", "IsRushHour"),
        ],
        row_h=0.295, header_h=0.48, font_sz=8.8, title_sz=10.0,
    )
    dim_loc_anchors, y_bot = draw_table_box(
        ax, left_x, y_bot - 0.36, left_w, "Dim_Location",
        [
            ("PK", "LocationKey"),
            ("", "LocationID"),
            ("", "Borough"),
            ("", "Zone"),
            ("", "ServiceZone"),
            ("", "HasPolygonGeometry"),
            ("", "GeometryGeoJSON"),
        ],
        row_h=0.295, header_h=0.48, font_sz=8.8, title_sz=10.0,
    )
    dim_vendor_anchors, _ = draw_table_box(
        ax, left_x, y_bot - 0.36, left_w, "Dim_Vendor",
        [
            ("PK", "VendorKey"),
            ("", "VendorID"),
            ("", "VendorName"),
            ("", "VendorAbbreviation"),
        ],
        row_h=0.295, header_h=0.48, font_sz=8.8, title_sz=10.0,
    )

    # Right Dimensions (3 boxes, cleanly balanced vertically)
    right_x, right_w = 9.10, 3.25
    dim_pay_anchors, _ = draw_table_box(
        ax, right_x, 12.15, right_w, "Dim_PaymentType",
        [
            ("PK", "PaymentTypeKey"),
            ("", "PaymentTypeID"),
            ("", "PaymentTypeName"),
            ("", "IsDigitalPayment"),
        ],
        row_h=0.31, header_h=0.50, font_sz=8.8, title_sz=10.0,
    )
    dim_rate_anchors, _ = draw_table_box(
        ax, right_x, 9.25, right_w, "Dim_RateCode",
        [
            ("PK", "RateCodeKey"),
            ("", "RateCodeID"),
            ("", "RateCodeName"),
            ("", "IsFlatRate"),
        ],
        row_h=0.31, header_h=0.50, font_sz=8.8, title_sz=10.0,
    )
    dim_pax_anchors, _ = draw_table_box(
        ax, right_x, 6.35, right_w, "Dim_PassengerGroup",
        [
            ("PK", "PassengerGroupKey"),
            ("", "GroupCode"),
            ("", "GroupName"),
            ("", "MinPassengers"),
            ("", "MaxPassengers"),
        ],
        row_h=0.31, header_h=0.50, font_sz=8.8, title_sz=10.0,
    )

    # Draw 7 left-side Crow's Foot lines (3 Role-Playing pairs + Vendor)
    left_links = [
        (dim_date_anchors["DateKey"], fact_anchors["PickupDateKey"], 0.16),
        (dim_date_anchors["DateKey"], fact_anchors["DropoffDateKey"], 0.16),
        (dim_time_anchors["TimeKey"], fact_anchors["PickupTimeKey"], 0.18),
        (dim_time_anchors["TimeKey"], fact_anchors["DropoffTimeKey"], 0.18),
        (dim_loc_anchors["LocationKey"], fact_anchors["PickupLocationKey"], 0.20),
        (dim_loc_anchors["LocationKey"], fact_anchors["DropoffLocationKey"], 0.20),
        (dim_vendor_anchors["VendorKey"], fact_anchors["VendorKey"], 0.22),
    ]
    for (yd, _, xdr), (yf, xfl, _), st in left_links:
        draw_crows_foot(ax, xdr, yd, xfl, yf, side="left", stub=st)

    # Draw 3 right-side Crow's Foot lines
    right_links = [
        (dim_pay_anchors["PaymentTypeKey"], fact_anchors["PaymentTypeKey"], 0.18),
        (dim_rate_anchors["RateCodeKey"], fact_anchors["RateCodeKey"], 0.18),
        (dim_pax_anchors["PassengerGroupKey"], fact_anchors["PassengerGroupKey"], 0.18),
    ]
    for (yd, xdl, _), (yf, _, xfr), st in right_links:
        draw_crows_foot(ax, xdl, yd, xfr, yf, side="right", stub=st)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    plt.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    fig.savefig(OUT_PATH, dpi=300, facecolor="#FFFFFF", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    print(f"Generated {OUT_PATH}")


if __name__ == "__main__":
    main()
