# Đặc tả Thiết kế Mô hình Đa chiều DDS & Tầng OLAP Cube (DuckDB + dbt)

Tài liệu này đặc tả chi tiết mô hình hình sao (**Star Schema**) tại tầng **DDS (`schema: dds`)** và mô hình đa chiều tổng hợp sẵn tại tầng **OLAP Cube (`schema: olap`)** trên nền tảng **DuckDB + dbt (`dbt-duckdb`)**, đáp ứng đầy đủ phương pháp luận Ralph Kimball và 3 tài liệu Seminar môn **CSC12107 (HCMUS)**.

---

## 1. Tổng quan Mô hình Star Schema (Tầng `dds`)

Mô hình gồm **1 bảng Fact trung tâm** (`dds.Fact_Taxi_Trip`) liên kết với **7 bảng Dimension chuẩn hóa** thông qua **10 khóa ngoại (`NOT NULL`)**, trong đó 3 chiều `Dim_Date`, `Dim_Time` và `Dim_Location` hoạt động theo cơ chế **Role-Playing Dimensions** (tách biệt vai trò Đón khách – Pickup và Trả khách – Dropoff).

- **Khóa chính Fact xác định (Deterministic Key):** Thay vì dùng `IDENTITY` phụ thuộc thứ tự nạp, `TripKey` được sinh bằng `sha256(source_file || '/' || CAST(source_row_number AS VARCHAR))` (`VARCHAR(64)`). Thiết kế này bảo đảm **idempotent** tuyệt đối khi chạy lại pipeline trên dbt/Mage.ai.
- **Chính sách Sentinel Unknown (`-1`):** Mọi bảng Dimension đều có bản ghi mặc định `Key = -1`. Mọi khóa ngoại bị `NULL` hoặc không khớp danh mục ở Staging được `COALESCE(..., -1)`, bảo đảm 100% phép `INNER JOIN` trong SQL/OLAP/Power BI không rớt dòng.
- **Kiểu dữ liệu an toàn trên DuckDB:** Dùng `DOUBLE` cho tiền tệ/khoảng cách/vận tốc và `BIGINT` cho `passenger_count` để **tránh tuyệt đối lỗi tràn số (`Arithmetic overflow`)** khi dữ liệu thô có quãng đường tới ~398.608 mile hoặc số hành khách ngoài khoảng `[0..255]`.

---

## 2. Đặc tả Bảng Fact Trung tâm: `dds.Fact_Taxi_Trip`

- **Grain:** 1 dòng = 1 cuốc xe Yellow Taxi hoàn tất sau khi cách ly 3 quy tắc cứng và loại trùng 100% (`89.888.448` dòng trên tập 2024–2025).
- **Materialization trong dbt:** `table`, dựng lại toàn phần theo thứ tự tệp tháng; dữ liệu cùng tháng nằm gần nhau nên Zone Map của DuckDB lọc theo ngày hiệu quả mà không cần `ORDER BY` toàn bảng.

| Nhóm | Tên cột | Kiểu DuckDB | Ràng buộc / Vai trò | Mô tả & Quy tắc nghiệp vụ |
| :--- | :--- | :--- | :--- | :--- |
| **PK** | `TripKey` | `VARCHAR(64)` | `PRIMARY KEY` | `sha256(source_file \|\| '/' \|\| source_row_number)` |
| **FK (10)** | `PickupDateKey` | `INTEGER` | `NOT NULL`, FK `Dim_Date` | Ngày đón `YYYYMMDD` (`-1` nếu NULL/ngoài lịch) |
| | `DropoffDateKey` | `INTEGER` | `NOT NULL`, FK `Dim_Date` | Ngày trả `YYYYMMDD` (`-1` nếu NULL/ngoài lịch) |
| | `PickupTimeKey` | `INTEGER` | `NOT NULL`, FK `Dim_Time` | Giờ phút đón `HH*100+MM` (`-1` nếu NULL) |
| | `DropoffTimeKey` | `INTEGER` | `NOT NULL`, FK `Dim_Time` | Giờ phút trả `HH*100+MM` (`-1` nếu NULL) |
| | `PickupLocationKey` | `INTEGER` | `NOT NULL`, FK `Dim_Location` | Surrogate key vùng đón (`-1` nếu không khớp) |
| | `DropoffLocationKey` | `INTEGER` | `NOT NULL`, FK `Dim_Location` | Surrogate key vùng trả (`-1` nếu không khớp) |
| | `VendorKey` | `INTEGER` | `NOT NULL`, FK `Dim_Vendor` | Surrogate key nhà cung cấp TPEP |
| | `PaymentTypeKey` | `INTEGER` | `NOT NULL`, FK `Dim_PaymentType` | Surrogate key hình thức thanh toán |
| | `RateCodeKey` | `INTEGER` | `NOT NULL`, FK `Dim_RateCode` | Surrogate key biểu giá cước |
| | `PassengerGroupKey` | `INTEGER` | `NOT NULL`, FK `Dim_PassengerGroup` | Surrogate key phân nhóm hành khách |
| **Base Measures** | `passenger_count` | `BIGINT` | `NULL` | Giữ nguyên nguồn (`NULL` ở Flex Fare, không điền 1) |
| | `trip_distance_miles` | `DOUBLE` | `NULL` | Quãng đường (mile) |
| | `trip_distance_bucket` | `VARCHAR` | `NOT NULL` | 6 phân khúc cự ly chuẩn BR-05: `Invalid/Zero`, `< 1 mile`, `1-3 miles`, `3-5 miles`, `5-10 miles`, `> 10 miles` |
| | `fare_amount_usd` | `DOUBLE` | `NULL` | Tiền cước đồng hồ (USD; giữ số âm để tính Net) |
| | `extra_usd` | `DOUBLE` | `NULL` | Phụ phí giờ cao điểm / đêm (USD) |
| | `mta_tax_usd` | `DOUBLE` | `NULL` | Thuế MTA (USD) |
| | `tip_amount_usd` | `DOUBLE` | `NULL` | Tiền tip ghi nhận (USD; chủ yếu từ thẻ) |
| | `tolls_amount_usd` | `DOUBLE` | `NULL` | Phí cầu đường (USD) |
| | `improvement_surcharge_usd` | `DOUBLE` | `NULL` | Phụ phí cải thiện dịch vụ (USD) |
| | `congestion_surcharge_usd` | `DOUBLE` | `NULL` | Phụ phí ùn tắc NYS (USD) |
| | `airport_fee_usd` | `DOUBLE` | `NULL` | Phụ phí sân bay (USD) |
| | `cbd_congestion_fee_usd` | `DOUBLE` | `NULL` | Phí khu vực trung tâm Manhattan (USD; 2024 là `NULL`) |
| | `total_amount_usd` | `DOUBLE` | `NULL` | Tổng tiền ghi nhận (USD; không tự tính lại từ thành phần) |
| **Derived** | `duration_seconds` | `DOUBLE` | `NULL` | `epoch(dropoff_datetime - pickup_datetime)` |
| | `duration_minutes` | `DOUBLE` | `NULL` | `duration_seconds / 60.0` |
| | `speed_mph` | `DOUBLE` | `NULL` | `trip_distance_miles / (duration_seconds / 3600.0)` khi cả hai `> 0`, ngược lại `NULL` |
| **Flags & Lineage** | `store_and_forward_flag` | `VARCHAR(1)` | `NULL` | `'Y'`, `'N'` hoặc `NULL` |
| | `source_has_cbd_column` | `BOOLEAN` | `NOT NULL` | `FALSE` (2024) / `TRUE` (2025) |
| | `is_tip_eligible` | `BOOLEAN` | `NOT NULL` | `payment_type = 1 AND fare > 0 AND tip >= 0` |
| | `is_speed_eligible` | `BOOLEAN` | `NOT NULL` | `distance > 0 AND duration_seconds > 0` và không bị cờ `A01` (ngưỡng trong `etl.dq_rules`, mặc định 80 mph) |
| | `is_valid_for_kpi` | `BOOLEAN` | `NOT NULL` | `total_amount > 0 AND is_speed_eligible` và không bị cờ `F04_EXTREME_TOTAL` (mặc định > 10.000 USD) |
| | `quality_flags` | `VARCHAR` | `NULL` | Chuỗi cờ rà soát ngăn cách bởi `\|` |
| | `source_file` | `VARCHAR` | `NOT NULL` | Đường dẫn/tên tệp Parquet gốc |
| | `source_row_number` | `BIGINT` | `NOT NULL` | Số thứ tự dòng (1-based) trong tệp nguồn |
| | `dw_loaded_at` | `TIMESTAMP` | `NOT NULL` | `CURRENT_TIMESTAMP` lúc nạp vào DDS |

---

## 3. Đặc tả 7 Bảng Dimension Chuẩn hóa (Conformed Dimensions)

| Bảng Dimension | PK / NK | Số dòng | Thuộc tính & Phân cấp chính | Chiến lược nạp dbt |
| :--- | :--- | :---: | :--- | :--- |
| **`dds.Dim_Date`** | PK `DateKey (INT)`<br>AK `FullDate (DATE)` | **763** | `2024-01-01` → **`2026-01-31`** (bảo toàn 774 chuyến trả đầu tháng 01/2026) + `-1` Unknown. Phân cấp: `Year → Quarter → Month → FullDate`; `DayOfWeekISO (1–7)`, `DayName`, `IsWeekend`, `IsHoliday` (đủ ngày lễ cố định & động liên bang Mỹ gồm Memorial Day). | `table` (sinh bằng `generate_series`) |
| **`dds.Dim_Time`** | PK `TimeKey (INT)`<br>`0..2359`, `-1` | **1.441** | `TimeValue (TIME, NULL ở -1)`, `Hour (0–23, -1 cho Unknown để không trộn vào 00h)`, `Minute (0–59, -1)`, `TimeLabel ('HH:MM')`, `TimeOfDay` (5 khung giờ), `IsRushHour (BOOLEAN)`. | `table` (sinh bằng `range(0, 1440)`) |
| **`dds.Dim_Location`** | PK `LocationKey = LocationID` (`INT`)<br>AK `LocationID (INT)` | **266** | 265 mã vùng TLC + `-1`. Phân cấp: `Borough → Zone`, `ServiceZone`, `HasPolygonGeometry` (`GeometryGeoJSON IS NOT NULL` — `TRUE` cho 263 vùng có hình, `FALSE` cho `-1, 264, 265`), `GeometryGeoJSON (VARCHAR, EPSG:4326)` xử lý bằng `pyshp + pyproj + shapely`. | SCD Type 1 (`table`), kèm `dbt snapshot` SCD Type 2 (`dds.snap_dim_location`) |
| **`dds.Dim_Vendor`** | PK `VendorKey (INT)`<br>AK `VendorID (INT)` | **5** | `1 = Creative Mobile Technologies, LLC (CMT)`, `2 = Curb Mobility, LLC (VTS / Curb)`, `6 = Myle Technologies Inc (Myle)`, `7 = Helix (Helix)`, `-1 = Unknown`. | SCD Type 1 (`table`/`incremental`) |
| **`dds.Dim_PaymentType`** | PK `PaymentTypeKey (INT)`<br>AK `PaymentTypeID (INT)` | **8** | Chuẩn TLC 18/03/2025: `0 = Flex Fare trip`, `1 = Credit card`, `2 = Cash`, `3 = No charge`, `4 = Dispute`, `5 = Unknown`, `6 = Voided trip`, `-1 = Unknown`; cờ `IsDigitalPayment`. | SCD Type 1 (`table`/`incremental`) |
| **`dds.Dim_RateCode`** | PK `RateCodeKey (INT)`<br>AK `RateCodeID (INT)` | **8** | Chuẩn TLC 18/03/2025: `1 = Standard rate`, `2 = JFK (Flat Rate)`, `3 = Newark`, `4 = Nassau or Westchester`, `5 = Negotiated fare`, `6 = Group ride`, `99 = Null or Unknown rate`, `-1 = Unknown`; cờ `IsFlatRate`. | SCD Type 1 (`table`/`incremental`) |
| **`dds.Dim_PassengerGroup`** | PK `PassengerGroupKey (INT)`<br>AK `GroupCode (VARCHAR)` | **7** | `solo (1)`, `group_2_4 (2–4)`, `group_5_plus (5–6)`, `out_of_range (>6/<0)`, `zero_or_unspecified (0)`, `missing (NULL)`, `unknown (-1)`; kèm `MinPassengers`, `MaxPassengers`. | `table` (danh mục cố định) |

---

## 4. Đặc tả Tầng OLAP Cube (`schema: olap` — Chuẩn Seminar Topic 3 DuckDB)

Để đáp ứng yêu cầu phân tích đa chiều **OLAP (35% điểm)** và 5 phép toán **ROLL-UP, DRILL-DOWN, SLICE, DICE, PIVOT** trên 89,88 triệu dòng mà không gây bùng nổ tổ hợp, nhóm thiết kế **3 bảng Cube chuyên đề** và **1 bảng tổng hợp tuyến** trong schema `olap` bằng **dbt SQL OLAP**:

### 4.1. `olap.cube_trip_revenue` (Phục vụ BR-02, BR-03, AR-02, AR-03, AR-04, AR-05b)
- **Mệnh đề OLAP:**
  ```sql
  GROUP BY
      ROLLUP (year, quarter, month),
      ROLLUP (pickup_borough, (pickup_location_id, pickup_zone)),
      CUBE (vendor_abbr, payment_type_name)
  ```
  *(Dùng cặp `(pickup_location_id, pickup_zone)` để không gộp nhầm các vùng trùng tên `Corona` [56, 57] và `Governor's Island...` [103, 104, 105]).*
- **Gắn nhãn mức tổng hợp (`GROUPING()`):**
  - `date_level`: `'Month' / 'Quarter' / 'Year' / 'All'`
  - `location_level`: `'Zone' / 'Borough' / 'All'`
  - `vendor_abbr`, `payment_type_name`: `'ALL'` khi `GROUPING(...) = 1`
  - `grouping_id`: `GROUPING_ID(year, quarter, month, pickup_borough, pickup_location_id, vendor_abbr, payment_type_name)`
- **Độ đo & Mẫu số chuẩn (tránh lệch AVG khi có NULL & ngoại lệ GPS):** Lưu đầy đủ cả tổng (`*_sum`) lẫn số dòng hợp lệ (`passenger_valid_trips`, `total_amount_nonnull_trips`, `fare_amount_nonnull_trips`, `congestion_nonnull_trips`, `airport_fee_nonnull_trips`, `cbd_nonnull_trips`, `distance_valid_trips`, `duration_valid_trips`, `clean_distance_trips`, `clean_distance_sum`, `clean_duration_minutes_sum` theo `is_speed_eligible`) để phép chia trung bình luôn đúng mẫu số và miễn nhiễm ngoại lệ GPS.

### 4.2. `olap.cube_pickup_dropoff_time` (Phục vụ BR-01, BR-04, AR-05a, AR-05b)
- **Mệnh đề OLAP:** Thực hiện tổng hợp song song cho cả vai trò **Pickup** (`event_role = 'Pickup'`) và **Dropoff** (`event_role = 'Dropoff'`), bổ sung đầy đủ **`day_of_week_iso` / `day_name`** cho BR-04 & Heatmap Thứ × Khung giờ:
  ```sql
  GROUP BY
      event_role,
      ROLLUP (year, quarter, month, full_date),
      GROUPING SETS (
          (time_of_day, hour, is_weekend),
          (time_of_day, day_of_week_iso, day_name),
          (time_of_day, is_weekend),
          (hour, is_weekend),
          (day_of_week_iso, day_name),
          ()
      )
  ```
- **Công dụng:** Cho phép **ROLL-UP / DRILL-DOWN** mượt giữa `Year ↔ Quarter ↔ Month ↔ Day`, phân tích theo 7 thứ trong tuần và 24 giờ (`Weekday / Weekend`). *(Với vai trò `Dropoff`, lọc `year IN (2024, 2025)` khi trình bày báo cáo 2 năm để tách riêng 774 lượt trả đầu 01/2026).*

### 4.3. `olap.cube_passenger_rate` (Phục vụ BR-05 & AR-01)
- **Mệnh đề OLAP:**
  ```sql
  GROUP BY
      ROLLUP (year, month),
      ROLLUP (pickup_borough),
      CUBE (passenger_group_name, rate_code_name, trip_distance_bucket)
  ```
- **Độ đo Gia quyền chuẩn & Mẫu số (chống bùng nổ outlier `fare=$0.01`):** `trip_count`, `tip_eligible_trips`, **`tip_eligible_tip_sum`**, **`tip_eligible_fare_sum`** (tính **Tip % gia quyền = `SUM(tip) / SUM(fare)`** chính xác ở mọi cấp lát cắt, giữ kèm `tip_pct_sum` tham chiếu trung bình không trọng số), `speed_eligible_trips`, **`speed_eligible_distance_sum`**, **`speed_eligible_duration_sec_sum`** (tính **Tốc độ gia quyền = `SUM(dist) / (SUM(sec)/3600)`**), **`clean_distance_trips`**, **`clean_distance_sum`** (cự ly sạch `<= 80 mph`), `distance_valid_trips`, `trip_distance_sum`, `total_amount_nonnull_trips`, `total_amount_sum`.

### 4.4. 4 Bảng Tổng hợp Chuyên dụng cho Power BI (BR-01, BR-02, BR-06 & AR-05a)
- `olap.agg_revenue_location_vendor_hourly`: Gom theo `(year, month, pickup_borough, pickup_location_id, pickup_zone, vendor_abbr, time_of_day, hour)` — trả lời trực tiếp BR-02 *"doanh thu tại khu vực X của hãng Y lúc 8 giờ sáng"* mà không làm phình `cube_trip_revenue`.
- `olap.agg_revenue_daily_borough_vendor`: Gom theo `(year, month, full_date, pickup_borough, vendor_abbr)` kèm **`passenger_valid_trips`, `recorded_passengers`, `missing_passenger_trips`** — phục vụ đồng thời BR-01 (số chuyến & hành khách theo ngày) và BR-02 (doanh thu theo ngày × quận × hãng xe), nối trực tiếp vào `dim_date` (**Mark as Date Table**).
- `olap.agg_routes_monthly`: Gom theo `(year, month, pickup_location_id, dropoff_location_id, ...)` phân biệt rõ vùng trùng tên qua `#LocationID` để xếp hạng **Top 15 tuyến động** bằng `DENSE_RANK()`.
- `olap.agg_zone_spatial`: Gom lượt đón (`pickup_count`), lượt trả (`dropoff_count`) và doanh thu theo `(year, month, location_id, borough, zone, has_polygon_geometry)` kèm tâm hình học **Shapely** WGS84 cho bản đồ GIS 263 khu vực và thẻ KPI mã 264/265 tự chuyển Đón/Trả.

---

## 5. Chiến lược Tối ưu Lưu trữ & Truy vấn trên DuckDB

Khác với SQL Server Rowstore cần nhiều Nonclustered B-Tree Index (gây tốn hàng chục GB ổ cứng và chậm nạp khi có 90 triệu dòng), **DuckDB là CSDL phân tích dạng cột (Columnar OLAP)** hỗ trợ tính toán vector hóa (SIMD):
1. **Min-Max Zone Maps tự động:** Khi nạp `dds.Fact_Taxi_Trip` có sắp xếp theo `(PickupDateKey, PickupLocationKey)`, DuckDB tự tạo Min-Max metadata cho từng Row Group (122.880 dòng), giúp bỏ qua (prune) hàng chục triệu dòng khi lọc theo năm/tháng/ngày.
2. **Nén cột & Vectorized Execution:** Tự động nén Dictionary/RLE/Bitpacking cho 10 cột khóa ngoại và cột cờ `BOOLEAN`.
3. **ART Indexes có chọn lọc:** Chỉ tạo `PRIMARY KEY` / `UNIQUE` trên các bảng Dimension nhỏ (5 đến 1.441 dòng) để tối ưu bước lookup và kiểm tra ràng buộc.
4. **Cấu hình chống tràn RAM (Seminar Topic 1):** Luôn cấu hình `SET memory_limit = '4GB';` và `SET temp_directory = './tmp/duckdb_spill';` khi chạy các truy vấn `GROUP BY CUBE/ROLLUP` hoặc loại trùng toàn tập trên 89,89 triệu dòng.
