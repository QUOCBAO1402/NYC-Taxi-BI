# Kết quả Thực thi OLAP & Phân tích Định lượng 13 Yêu cầu (89.888.448 Chuyến 2024–2025)

Tài liệu được sinh tự động trực tiếp từ `data/duckdb/warehouse.duckdb` (`read_only=True`) nhằm đối chiếu số liệu với Power BI Dashboard và đưa vào Báo cáo Giai đoạn 3.

## 1. Kết quả Thực thi 9 Truy vấn OLAP (5 Phép toán OLAP + BR-02 theo Giờ)

| Truy vấn | Số dòng trả về | Thời gian (ms) | Tệp CSV minh chứng |
|---|---:|---:|---|
| 1a. ROLL-UP: Tháng -> Quý | 8 | 7.89 | `docs/reports/phase-03-final/evidence/olap_csv/q01_rollup_quarter.csv` |
| 1b. ROLL-UP: Quý -> Năm | 2 | 2.20 | `docs/reports/phase-03-final/evidence/olap_csv/q02_rollup_year.csv` |
| 2a. DRILL-DOWN: Tháng 05/2025 -> Từng Ngày | 31 | 3.33 | `docs/reports/phase-03-final/evidence/olap_csv/q03_drilldown_may2025_daily.csv` |
| 2b. DRILL-DOWN: Thứ trong tuần x Khung giờ (BR-04) | 70 | 1.95 | `docs/reports/phase-03-final/evidence/olap_csv/q04_drilldown_dow_timeofday.csv` |
| 3. SLICE: Cố định Quận Manhattan theo 24 tháng | 24 | 2.14 | `docs/reports/phase-03-final/evidence/olap_csv/q05_slice_manhattan_monthly.csv` |
| 4a. DICE: 4 chiều (2025, Manhattan/Queens, CMT/VTS, Credit/Cash) | 96 | 2.99 | `docs/reports/phase-03-final/evidence/olap_csv/q06_dice_4dim_2025.csv` |
| 4b. DICE / BR-02: Doanh thu Manhattan x Vendor lúc 08h sáng (2025) | 10 | 6.27 | `docs/reports/phase-03-final/evidence/olap_csv/q07_dice_br02_hourly_8am.csv` |
| 5a. PIVOT (DuckDB native): Borough x 12 Tháng (2025) | 8 | 8.20 | `docs/reports/phase-03-final/evidence/olap_csv/q08_pivot_duckdb_borough_month.csv` |
| 5b. PIVOT (SQL CASE WHEN): Borough x 4 Quý (2025) | 8 | 3.71 | `docs/reports/phase-03-final/evidence/olap_csv/q09_pivot_casewhen_borough_quarter.csv` |

## 2. Tổng quan Năm 2024 vs 2025 (BR-01 & AR-04)

- **Năm 2024:** `41,168,106` chuyến | Hành khách ghi nhận: `49,458,737` | Thiếu hành khách: `9.94%` | Doanh thu Net: `$1,145,821,189.23` | RPT: `$27.83`
- **Năm 2025:** `48,720,342` chuyến | Hành khách ghi nhận: `48,075,122` | Thiếu hành khách: `23.83%` | Doanh thu Net: `$1,311,004,390.87` | RPT: `$26.91`
- **Tăng trưởng YoY (2025 vs 2024):** Số chuyến `+18.34%` | Doanh thu Net `+14.42%`

## 3. Phân tích Chuyên sâu Tháng 5 vs Tháng 6 (AR-02)

| Năm | Chuyến T5 | Chuyến T6 | Chênh chuyến | Doanh thu T5 ($) | Doanh thu T6 ($) | Δ Doanh thu ($) | Hiệu ứng Sản lượng ($) | Hiệu ứng Giá/Chuyến ($) | Tương tác ($) | DT/ngày T5→T6 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024 | 3,723,801 | 3,539,162 | -4.96% | 105,660,854.84 | 98,854,092.54 | -6,806,762.30 (-6.44%) | -5,239,032.53 | -1,649,518.64 | +81,788.87 | -3.32% |
| 2025 | 4,591,743 | 4,322,718 | -5.86% | 123,427,876.82 | 118,387,668.46 | -5,040,208.36 (-4.08%) | -7,231,498.92 | +2,327,665.86 | -136,375.30 | -0.89% |

## 4. Phân rã Động lực Doanh thu/Chuyến (RPT) 2024 vs 2025 (AR-03)

| Thành phần tiền (USD/chuyến) | Năm 2024 | Năm 2025 | Chênh lệch (2025 − 2024) |
|---|---:|---:|---:|
| **Tổng doanh thu/chuyến (RPT)** | 27.8327 | 26.9088 | -0.9239 |
| Tiền cước gốc (`fare_amount`) | 19.2684 | 18.4195 | -0.8489 |
| Tiền tip (`tip_amount`) | 3.3079 | 2.8423 | -0.4656 |
| **Phí tắc nghẽn trung tâm mới (`cbd_congestion_fee`)** | 0.0000 | 0.5295 | +0.5295 |
| Phụ phí tắc nghẽn NYS (`congestion_surcharge`) | 2.0104 | 1.6629 | -0.3475 |
| Phụ phí giờ cao điểm/đêm (`extra`) | 1.3860 | 1.1644 | -0.2216 |
| Phí cầu đường (`tolls_amount`) | 0.5615 | 0.4988 | -0.0627 |
| Phí sân bay (`airport_fee`) | 0.1324 | 0.1106 | -0.0218 |
| Phụ phí cải thiện (`improvement_surcharge`) | 0.9630 | 0.9503 | -0.0127 |
| Thuế MTA (`mta_tax`) | 0.4798 | 0.4777 | -0.0021 |

## 5. So sánh % Tip (Thẻ) & Tốc độ Trung bình theo RateCode (AR-01)

| Biểu giá cước (RateCode) | Tổng chuyến | Chuyến đủ ĐK Tip | % Tip TB (Thẻ) | Chuyến đủ ĐK Tốc độ | Tốc độ TB (mph) | Cự ly TB (mile) | RPT ($) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard rate | 68,942,125 | 57,109,508 | 26.02% | 67,863,759 | 10.21 | 2.66 | 24.65 |
| Unknown / Missing Rate Code | 15,701,366 | 0 | N/A | 14,516,775 | 11.78 | 3.66 | 22.97 |
| JFK (Flat Rate) | 2,704,779 | 2,150,526 | 20.03% | 2,615,173 | 22.19 | 17.69 | 87.65 |
| Null or Unknown rate | 1,271,194 | 1,267,025 | 0.00% | 1,226,117 | 10.34 | 8.46 | 36.57 |
| Negotiated fare | 770,350 | 630,267 | 136.44% | 452,749 | 21.21 | 9.02 | 78.38 |
| Newark | 280,641 | 190,024 | 19.69% | 262,179 | 24.63 | 14.86 | 93.51 |
| Nassau or Westchester | 217,866 | 153,894 | 16.21% | 216,130 | 29.53 | 20.92 | 123.05 |
| Group ride | 127 | 7 | 327.28% | 34 | 13.98 | 1.16 | 75.49 |

## 6. Top 10 Tuyến đường Phổ biến nhất 2024–2025 (BR-06 / Basic 7)

| Hạng | Tuyến đường (Pickup -> Dropoff) | Số chuyến | Tổng Doanh thu ($) | RPT ($) |
|---:|---|---:|---:|---:|
| 1 | Upper East Side South (Manhattan) -> Upper East Side North (Manhattan) | 582,155 | 8,993,299.37 | 15.45 |
| 2 | Upper East Side North (Manhattan) -> Upper East Side South (Manhattan) | 500,894 | 7,934,182.39 | 15.84 |
| 3 | Upper East Side South (Manhattan) -> Upper East Side South (Manhattan) | 412,662 | 5,642,717.13 | 13.67 |
| 4 | Upper East Side North (Manhattan) -> Upper East Side North (Manhattan) | 389,162 | 5,062,821.45 | 13.01 |
| 5 | Midtown Center (Manhattan) -> Upper East Side South (Manhattan) | 274,950 | 4,835,829.55 | 17.59 |
| 6 | Upper East Side South (Manhattan) -> Midtown Center (Manhattan) | 250,864 | 4,410,970.95 | 17.58 |
| 7 | Midtown Center (Manhattan) -> Upper East Side North (Manhattan) | 225,171 | 5,033,077.95 | 22.35 |
| 8 | Upper East Side South (Manhattan) -> Midtown East (Manhattan) | 214,794 | 3,545,153.82 | 16.50 |
| 9 | JFK Airport (Queens) -> JFK Airport (Queens) | 211,046 | 7,622,628.04 | 36.12 |
| 10 | Lincoln Square East (Manhattan) -> Upper West Side South (Manhattan) | 210,643 | 3,095,747.61 | 14.70 |
