# Kết quả Thực thi OLAP & Phân tích Định lượng 13 Yêu cầu (NYC Yellow Taxi 2024–2025)

Tài liệu được sinh tự động trực tiếp từ `warehouse.duckdb` (`read_only=True`) nhằm đối chiếu số liệu với Power BI Dashboard và đưa vào Báo cáo Giai đoạn 3.

## 1. Kết quả Thực thi 9 Truy vấn OLAP (5 Phép toán OLAP + BR-02 theo Giờ)

| Truy vấn | Số dòng trả về | Thời gian (ms) | Tệp CSV minh chứng |
|---|---:|---:|---|
| 1a. ROLL-UP: Tháng -> Quý | 8 | 7.41 | `docs/reports/phase-03-final/evidence/olap_csv/q01_rollup_quarter.csv` |
| 1b. ROLL-UP: Quý -> Năm | 2 | 2.33 | `docs/reports/phase-03-final/evidence/olap_csv/q02_rollup_year.csv` |
| 2a. DRILL-DOWN: Tháng 05/2025 -> Từng Ngày | 31 | 2.57 | `docs/reports/phase-03-final/evidence/olap_csv/q03_drilldown_may2025_daily.csv` |
| 2b. DRILL-DOWN: Thứ trong tuần x Khung giờ (BR-04) | 70 | 1.72 | `docs/reports/phase-03-final/evidence/olap_csv/q04_drilldown_dow_timeofday.csv` |
| 3. SLICE: Cố định Quận Manhattan theo 24 tháng | 24 | 1.95 | `docs/reports/phase-03-final/evidence/olap_csv/q05_slice_manhattan_monthly.csv` |
| 4a. DICE: 4 chiều (2025, Manhattan/Queens, CMT/VTS, Credit/Cash) | 96 | 2.53 | `docs/reports/phase-03-final/evidence/olap_csv/q06_dice_4dim_2025.csv` |
| 4b. DICE / BR-02: Doanh thu Manhattan x Vendor lúc 08h sáng (2025) | 10 | 5.88 | `docs/reports/phase-03-final/evidence/olap_csv/q07_dice_br02_hourly_8am.csv` |
| 5a. PIVOT (DuckDB native): Borough x 12 Tháng (2025) | 8 | 7.37 | `docs/reports/phase-03-final/evidence/olap_csv/q08_pivot_duckdb_borough_month.csv` |
| 5b. PIVOT (SQL CASE WHEN): Borough x 4 Quý (2025) | 8 | 3.16 | `docs/reports/phase-03-final/evidence/olap_csv/q09_pivot_casewhen_borough_quarter.csv` |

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
| Chênh lệch quy ước / Residual (`total - sum(parts)`) | -0.2767 | 0.2528 | +0.5295 |
| Cự ly TB sạch (`is_speed_eligible`, mile) | 3.4270 | 3.5130 | +0.0860 |
| Thời lượng TB sạch (`is_speed_eligible`, phút) | 17.6000 | 17.6400 | +0.0400 |

## 5. So sánh % Tip (Gia quyền · Trung vị · Trung bình cộng) & Tốc độ Gia quyền theo RateCode (AR-01)

| Biểu giá cước (RateCode) | Tổng chuyến | Chuyến ĐK Tip | **% Tip Gia quyền** | **% Tip Trung vị** | % Tip TB cộng (có outlier) | Chuyến ĐK Tốc độ | **Tốc độ Gia quyền (mph)** | Cự ly sạch (mile) | RPT ($) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Standard rate | 68,942,125 | 57,109,508 | **23.70%** | 26.61% | 26.02% | 67,863,759 | **10.39** | 2.66 | 24.65 |
| Unknown / Missing Rate Code | 15,701,366 | 0 | **N/A** | N/A | N/A | 14,516,775 | **12.17** | 3.66 | 22.97 |
| JFK (Flat Rate) | 2,704,779 | 2,150,526 | **20.03%** | 23.13% | 20.03% | 2,615,173 | **20.18** | 17.69 | 87.65 |
| Null or Unknown rate | 1,271,194 | 1,267,025 | **0.00%** | 0.00% | 0.00% | 1,226,117 | **9.92** | 8.46 | 36.57 |
| Negotiated fare | 770,350 | 630,267 | **14.94%** | 20.23% | 136.44% | 452,749 | **19.78** | 9.02 | 78.38 |
| Newark | 280,641 | 190,024 | **19.39%** | 23.31% | 19.69% | 262,179 | **23.45** | 14.86 | 93.51 |
| Nassau or Westchester | 217,866 | 153,894 | **15.02%** | 20.42% | 16.21% | 216,130 | **27.91** | 20.92 | 123.05 |
| Group ride | 127 | 7 | **267.07%** | 142.86% | 327.28% | 34 | **0.53** | 1.16 | 75.49 |

## 6. Top 10 Tuyến đường Phổ biến nhất 2024–2025 (BR-06 / Basic 7)

| Hạng | Tuyến đường (Pickup -> Dropoff, kèm LocationID) | Số chuyến | Tổng Doanh thu ($) | RPT ($) |
|---:|---|---:|---:|---:|
| 1 | Upper East Side South (Manhattan, #237) -> Upper East Side North (Manhattan, #236) | 582,155 | 8,993,299.37 | 15.45 |
| 2 | Upper East Side North (Manhattan, #236) -> Upper East Side South (Manhattan, #237) | 500,894 | 7,934,182.39 | 15.84 |
| 3 | Upper East Side South (Manhattan, #237) -> Upper East Side South (Manhattan, #237) | 412,662 | 5,642,717.13 | 13.67 |
| 4 | Upper East Side North (Manhattan, #236) -> Upper East Side North (Manhattan, #236) | 389,162 | 5,062,821.45 | 13.01 |
| 5 | Midtown Center (Manhattan, #161) -> Upper East Side South (Manhattan, #237) | 274,950 | 4,835,829.55 | 17.59 |
| 6 | Upper East Side South (Manhattan, #237) -> Midtown Center (Manhattan, #161) | 250,864 | 4,410,970.95 | 17.58 |
| 7 | Midtown Center (Manhattan, #161) -> Upper East Side North (Manhattan, #236) | 225,171 | 5,033,077.95 | 22.35 |
| 8 | Upper East Side South (Manhattan, #237) -> Midtown East (Manhattan, #162) | 214,794 | 3,545,153.82 | 16.50 |
| 9 | JFK Airport (Queens, #132) -> JFK Airport (Queens, #132) | 211,046 | 7,622,628.04 | 36.12 |
| 10 | Lincoln Square East (Manhattan, #142) -> Upper West Side South (Manhattan, #239) | 210,643 | 3,095,747.61 | 14.70 |

## 7. Tổng hợp Kiểm toán Chất lượng Dữ liệu (Severity 1–5: Reject vs Suspect)

| Mã quy tắc | Nhóm | Severity | Hành động | Số dòng ảnh hưởng | Tỷ lệ (%) |
|---|:-:|:-:|---|---:|---:|
| `R02_DROPOFF_BEFORE_PICKUP` | R | 5 | REJECT | 3,810 | 0.0042% |
| `R01_OUTSIDE_SCOPE` | R | 5 | REJECT | 59 | 0.0001% |
| `R03_EXACT_DUPLICATE` | R | 4 | REJECT | 5 | 0.0000% |
| `A01_SPEED_OVER_80_MPH` | A | 3 | SUSPECT | 26,943 | 0.0300% |
| `A02_EXTREME_DISTANCE` | A | 3 | SUSPECT | 4,483 | 0.0050% |
| `F04_EXTREME_TOTAL` | F | 3 | SUSPECT | 9 | 0.0000% |
| `A03_NON_POSITIVE_DISTANCE` | A | 2 | SUSPECT | 2,179,246 | 2.4243% |
| `F01_NON_POSITIVE_TOTAL` | F | 2 | SUSPECT | 1,594,801 | 1.7741% |
| `F03_MISSING_PASSENGER` | F | 1 | SUSPECT | 15,701,366 | 17.4669% |
| `F02_ZERO_PASSENGER` | F | 1 | SUSPECT | 661,400 | 0.7358% |
