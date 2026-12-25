# Quy tắc Xử lý Chất lượng Dữ liệu trong Kho Dữ liệu (Phase 2 Data Cleansing Rules – DuckDB + dbt)

Tài liệu này quy định bộ quy tắc làm sạch và kiểm soát chất lượng dữ liệu áp dụng tại các tầng của kho dữ liệu **NYC Yellow Taxi (DuckDB + dbt + Mage.ai)**, phân tách rõ 3 lớp phòng vệ: **Cách ly cứng (Hard Quarantine)**, **Gắn cờ cảnh báo (Soft Quality Flags)** và **Cờ & Bộ lọc chỉ số nghiệp vụ (KPI Eligibility Flags)**.

---

## 1. Phân cấp 3 Tầng Kiểm soát Chất lượng

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ LỚP 1: CÁCH LY VẬT LÝ (Hard Quarantine → stage.quarantine_tripdata)      │
│   • 3 quy tắc bất khả kháng (3.874 dòng vi phạm trên 89.892.322 dòng)    │
│   • Không nạp vào DDS, lưu nguyên bản kèm quarantine_reason để kiểm toán │
├──────────────────────────────────────────────────────────────────────────┤
│ LỚP 2: GẮN CỜ CẢNH BÁO (Soft Flags → lưu trong dds.Fact_Taxi_Trip)       │
│   • Giữ nguyên giá trị tiền tệ/khoảng cách/NULL gốc (không tự ý xóa/điền)│
│   • Gắn quality_flags + source_has_cbd_column + sentinel Unknown (-1)    │
├──────────────────────────────────────────────────────────────────────────┤
│ LỚP 3: CỜ & BỘ LỌC NGHIỆP VỤ (is_tip_eligible, is_speed_eligible, ...)   │
│   • Cài đặt nhất quán tại dbt DDS, OLAP Cube và DAX Measures Power BI    │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Chi tiết Quy tắc Xử lý

### 2.1. Lớp 1 — Cách ly vật lý (`stage.quarantine_tripdata`, `Reject · Severity 4–5`) & Bảng Quy tắc động `etl.dq_rules`
Toàn bộ 10 quy tắc DQ (3 quy tắc **Reject** mức độ `4–5` nhóm `R` và 7 quy tắc **Suspect** mức độ `1–3` nhóm `A/F`) được quản trị động trong bảng `etl.dq_rules(rule_code, rule_name, rule_group, severity_level, action, threshold_value, is_enabled)` và ghi nhận số lượng vi phạm theo từng mẻ tệp vào `etl.dq_audit_log` (phục vụ Trang 6 Power BI). Cột `action` quyết định nhánh xử lý, nên đổi `SUSPECT` thành `REJECT` sẽ đưa dòng vi phạm vào `stage.quarantine_tripdata`. Quy tắc `F04_EXTREME_TOTAL` (`total_amount_usd > 10000`) gắn cờ 9 chuyến lỗi ghi nhận giá trị.
Ba quy tắc cách ly cứng (`Reject`):
1. **`R01_OUTSIDE_SCOPE` — `pickup_outside_2024_2025_scope` (`Severity 5`, 59 dòng):** `tpep_pickup_datetime < SCOPE_START_DATE` (`2024-01-01`) hoặc `>= SCOPE_END_DATE` (`2026-01-01`) hoặc `NULL`.
2. **`R02_DROPOFF_BEFORE_PICKUP` — `dropoff_before_pickup` (`Severity 5`, 3.810 dòng):** `tpep_dropoff_datetime < tpep_pickup_datetime` hoặc `tpep_dropoff_datetime IS NULL`.
3. **`R03_EXACT_DUPLICATE` — `exact_duplicate_surplus` (`Severity 4`, 5 dòng dư / 10 dòng tham gia):** Trùng lặp 100% trên toàn bộ cột nguồn (so sánh NULL-safe sau khi chuẩn hóa schema 2024/2025); giữ lại dòng đầu tiên theo `(source_file, source_row_number)`, đẩy 5 dòng dư sang `stage.quarantine_tripdata`.

→ Tổng dòng hợp lệ vào `stage.yellow_tripdata` và `dds.Fact_Taxi_Trip`: **89.892.322 − 3.874 = 89.888.448 dòng**. Sáu quy tắc **Suspect (`Severity 1–3`)** (`A01_SPEED_OVER_80_MPH`, `A02_EXTREME_DISTANCE`, `A03_NON_POSITIVE_DISTANCE`, `F01_NON_POSITIVE_TOTAL`, `F02_ZERO_PASSENGER`, `F03_MISSING_PASSENGER`) giữ nguyên dòng vào DW, gắn `quality_flags` ngăn cách bởi `|` và ghi tổng hợp vào `etl.dq_audit_log`.

### 2.2. Lớp 2 — Gắn cờ & Xử lý trong DDS (Không mất dữ liệu)

| Nhóm bất thường (Giai đoạn 1) | Số lượng phát hiện | Nguyên nhân nghiệp vụ | Quy tắc xử lý trong DuckDB / dbt |
| :--- | :---: | :--- | :--- |
| **Lệch schema `cbd_congestion_fee`** | 12 file 2024 | Phí vùng CBD chỉ áp dụng từ năm 2025 | Đọc bằng `union_by_name=true`; gán `cbd_congestion_fee_usd = NULL` và `source_has_cbd_column = FALSE` cho năm 2024. |
| **Thiếu `passenger_count`, `RatecodeID`, `store_and_fwd_flag`, `congestion_surcharge`, `Airport_fee`** | 15.703.126 dòng | Gắn với nhóm thanh toán `payment_type = 0` (Flex Fare) | **Không tự điền 1.** Giữ `NULL` ở Fact; map `PassengerGroupKey = 5 ('missing')`, `RateCodeKey = -1`. Hiển thị `% Missing` song song. |
| **Tiền âm (`fare_amount < 0` / `total_amount < 0`)** | 3.579.644 dòng (fare) | Hoàn tiền, tranh chấp (`Dispute`), điều chỉnh hệ thống | **Giữ nguyên số âm** (kiểu `DOUBLE`) để bảo toàn `Net Revenue`. Gắn cờ `negative_amount`. |
| **Quãng đường `<= 0` hoặc `> 100` mile** | 2.179.263 (=0) / 4.483 (>100) | Hủy chuyến, chờ tại chỗ hoặc nhảy GPS (max ~398.608 mi) | Giữ `DOUBLE` (tránh tràn `DECIMAL`), gắn cờ `zero_distance` / `extreme_distance`; loại khỏi tốc độ qua `is_speed_eligible = FALSE`. |
| **Thời lượng `= 0` giây hoặc `> 180` phút** | 556.004 (=0) | Hủy tức thì hoặc quên tắt đồng hồ | Giữ dòng; gán `speed_mph = NULL` khi `duration_seconds <= 0` để tránh chia cho 0. |
| **Tốc độ `> 80 mph`** | 26.945 dòng | Nhiễu GPS / lỗi đồng hồ quãng đường | Giữ giá trị `speed_mph` (kiểu `DOUBLE`, không tràn số), gắn cờ `speed_over_80_mph` và đặt `is_speed_eligible = FALSE`. |
| **Số hành khách `0`, `< 0` hoặc `> 6`** | 661.416 (=0) | Không nhập hoặc lỗi nhập liệu | Giữ `passenger_count BIGINT` (tránh lỗi tràn `TINYINT`); map sang `zero_or_unspecified` hoặc `out_of_range`. |
| **Vùng không có polygon (`LocationID` 264, 265)** | ~943.768 lượt | `264 = Unknown`, `265 = Outside of NYC` | Giữ đủ trong `dds.Dim_Location` với `HasPolygonGeometry = FALSE`, `GeometryGeoJSON = NULL`; hiển thị thẻ KPI riêng cạnh bản đồ. |

---

## 3. Lớp 3 — Ma trận Cờ & Điều kiện Lọc Chuẩn cho từng KPI

| Chỉ tiêu (KPI) | Biểu thức chuẩn DuckDB / dbt / DAX | Ghi chú bắt buộc |
| :--- | :--- | :--- |
| **Số chuyến (`Trip_Count`)** | `COUNT(*)` | Đếm trên toàn bộ `dds.Fact_Taxi_Trip` (89.888.448 dòng). |
| **Hành khách ghi nhận (`Total_Passengers`)** | `SUM(passenger_count) FILTER (WHERE passenger_count >= 0)` | Loại `NULL` và số âm; đi kèm `Missing_Passenger_Rate`. |
| **Tổng doanh thu (`Total_Revenue` – Net)** | `SUM(total_amount_usd)` | Bảo toàn đối soát Staging ↔ DDS (`sai số <= 0,01 USD`). |
| **Doanh thu gộp (`Gross_Revenue`)** | `SUM(total_amount_usd) FILTER (WHERE total_amount_usd > 0)` | Tách riêng khỏi các giao dịch hoàn/hủy âm. |
| **Tỷ lệ Tip gia quyền (`Weighted_Tip_Pct`)** | `100.0 * SUM(tip_amount_usd) / SUM(fare_amount_usd)` (trên `is_tip_eligible`) | `is_tip_eligible`: `PaymentTypeID = 1` (Credit Card), `fare_amount_usd > 0`, `tip_amount_usd >= 0`. Khắc phục triệt để sai số outlier `>100%` từ chuyến `fare=$0.01`; bổ sung **Median Tip % (`PERCENTILE_CONT(0.5)`)** trong báo cáo đối chiếu. |
| **Tốc độ gia quyền (`Weighted_Speed_MPH`)** | `SUM(trip_distance_miles) / (SUM(duration_seconds) / 3600.0)` (trên `is_speed_eligible`) | `is_speed_eligible`: `trip_distance_miles > 0 AND duration_seconds > 0` và không bị cờ `A01` (mặc định 80 mph). Cộng dồn chính xác ở mọi cấp lát cắt OLAP/Power BI. |
| **Cự ly trung bình sạch (`Avg_Clean_Distance`)** | `SUM(trip_distance_miles) / COUNT(*)` (trên `is_speed_eligible`) | Loại bỏ hoàn toàn ngoại lệ nhảy GPS (ví dụ ~398.608 dặm) làm méo quãng đường bình quân. |
| **Doanh thu TB chuyến hợp lệ** | `AVG(total_amount_usd) FILTER (WHERE is_valid_for_kpi)` | `is_valid_for_kpi`: `total_amount_usd > 0 AND is_speed_eligible` và không bị cờ `F04_EXTREME_TOTAL`. |
