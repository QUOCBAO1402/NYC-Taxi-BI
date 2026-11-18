# Đặc tả Ánh xạ Nguồn sang Tầng Staging (STTM: Parquet ➔ Staging)

Tài liệu này quy định chi tiết quy tắc ánh xạ (Source-to-Target Mapping) từ các tệp Parquet và CSV nguồn sang các bảng thuộc tầng Staging (`stg` schema trong Microsoft SQL Server).

---

## 1. Ánh xạ Tệp Chuyến xe Prepared sang `stg.yellow_tripdata`

* **Nguồn dữ liệu:** 24 tệp `yellow_taxi_trip_YYYY-MM_prepared.parquet` trong thư mục `dataset-clean/nyc_yellow_taxi_prepared_2024_2025/` (89.888.448 dòng).
* **Bảng đích:** `stg.yellow_tripdata`
* **Cơ chế nạp:** Bulk Insert / Parquet Stream (nạp theo từng tháng).

| STT | Cột trong tệp Parquet | Kiểu Parquet | Cột đích trong SQL Server | Kiểu dữ liệu SQL Server | Quy tắc nạp & Xử lý NULL |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `source_file` | `VARCHAR` | `source_file` | `VARCHAR(100)` | NOT NULL, giữ nguyên tên tệp gốc |
| 2 | `source_row_number` | `INT64` | `source_row_number` | `BIGINT` | NOT NULL, số thứ tự dòng 0-based |
| 3 | `source_file_year` | `INT32` | `source_file_year` | `SMALLINT` | NOT NULL, năm tệp nguồn (2024/2025) |
| 4 | `source_file_month` | `INT32` | `source_file_month` | `TINYINT` | NOT NULL, tháng tệp nguồn (1–12) |
| 5 | `vendor_id` | `INT32` | `vendor_id` | `INT` | Giữ nguyên, cho phép NULL |
| 6 | `pickup_datetime` | `TIMESTAMP_NTZ` | `pickup_datetime` | `DATETIME2(6)` | Giữ nguyên timestamp đồng hồ TPEP |
| 7 | `dropoff_datetime` | `TIMESTAMP_NTZ` | `dropoff_datetime` | `DATETIME2(6)` | Giữ nguyên timestamp đồng hồ TPEP |
| 8 | `passenger_count` | `INT64` | `passenger_count` | `BIGINT` | Giữ nguyên NULL; không tự điền |
| 9 | `trip_distance_miles` | `DOUBLE` | `trip_distance_miles` | `FLOAT` | Giữ nguyên giá trị dặm (kể cả 0) |
| 10 | `rate_code_id` | `INT64` | `rate_code_id` | `BIGINT` | Giữ nguyên NULL và mã 99 |
| 11 | `store_and_forward_flag`| `VARCHAR` | `store_and_forward_flag` | `VARCHAR(10)` | Giữ nguyên 'Y', 'N', NULL |
| 12 | `pickup_location_id` | `INT32` | `pickup_location_id` | `INT` | Giữ nguyên LocationID đón (1–265) |
| 13 | `dropoff_location_id` | `INT32` | `dropoff_location_id` | `INT` | Giữ nguyên LocationID trả (1–265) |
| 14 | `payment_type` | `INT64` | `payment_type` | `BIGINT` | Giữ nguyên mã TLC (0–6) |
| 15 | `fare_amount_usd` | `DOUBLE` | `fare_amount_usd` | `FLOAT` | Giữ nguyên giá trị USD (kể cả số âm) |
| 16 | `extra_usd` | `DOUBLE` | `extra_usd` | `FLOAT` | Giữ nguyên giá trị USD |
| 17 | `mta_tax_usd` | `DOUBLE` | `mta_tax_usd` | `FLOAT` | Giữ nguyên giá trị USD |
| 18 | `tip_amount_usd` | `DOUBLE` | `tip_amount_usd` | `FLOAT` | Giữ nguyên giá trị USD |
| 19 | `tolls_amount_usd` | `DOUBLE` | `tolls_amount_usd` | `FLOAT` | Giữ nguyên giá trị USD |
| 20 | `improvement_surcharge_usd`| `DOUBLE` | `improvement_surcharge_usd`| `FLOAT` | Giữ nguyên giá trị USD |
| 21 | `total_amount_usd` | `DOUBLE` | `total_amount_usd` | `FLOAT` | Giữ nguyên giá trị USD (kể cả số âm) |
| 22 | `congestion_surcharge_usd` | `DOUBLE` | `congestion_surcharge_usd` | `FLOAT` | Giữ nguyên giá trị USD (có NULL) |
| 23 | `airport_fee_usd` | `DOUBLE` | `airport_fee_usd` | `FLOAT` | Giữ nguyên giá trị USD (có NULL) |
| 24 | `cbd_congestion_fee_usd` | `DOUBLE` | `cbd_congestion_fee_usd` | `FLOAT` | 2024: NULL; 2025: có giá trị USD |
| 25 | `source_has_cbd_congestion_fee_column` | `BOOLEAN` | `source_has_cbd_congestion_fee_column` | `BIT` | 0 cho 2024; 1 cho 2025 |
| 26 | `passenger_count_group` | `VARCHAR` | `passenger_count_group` | `VARCHAR(50)` | Phân nhóm: solo, group_2_4,... |
| 27 | `quality_flags` | `VARCHAR` | `quality_flags` | `VARCHAR(500)` | Danh sách cờ chất lượng |
| 28 | *(Tự động sinh)* | - | `stg_loaded_at` | `DATETIME2(0)` | `DEFAULT SYSDATETIME()` |

---

## 2. Ánh xạ Tệp Cách ly sang `stg.quarantine_tripdata`

* **Nguồn dữ liệu:** 24 tệp `yellow_taxi_trip_YYYY-MM_quarantine.parquet` (3.874 dòng).
* **Bảng đích:** `stg.quarantine_tripdata`
* **Ánh xạ:** Toàn bộ 27 cột như bảng `stg.yellow_tripdata`, bổ sung thêm:
  - `quarantine_reason VARCHAR(255)`: Lý do cách ly (`pickup_outside_2024_2025_scope`, `dropoff_before_pickup`, `exact_duplicate_surplus`).

---

## 3. Ánh xạ Tệp Tra cứu Vùng Taxi sang `stg.taxi_zone_lookup`

* **Nguồn dữ liệu:** `taxi_zone_lookup_clean.csv` (265 dòng).
* **Bảng đích:** `stg.taxi_zone_lookup`

| Cột trong CSV nguồn | Kiểu CSV | Cột đích trong Staging | Kiểu dữ liệu SQL Server | Quy tắc nạp |
| :--- | :--- | :--- | :--- | :--- |
| `LocationID` | `INT` | `LocationID` | `INT` | Khóa vùng tự nhiên (1–265) |
| `Borough` | `STRING` | `Borough` | `VARCHAR(50)` | Đã trim khoảng trắng thừa |
| `Zone` | `STRING` | `Zone` | `VARCHAR(100)` | Đã trim khoảng trắng thừa |
| `service_zone` | `STRING` | `service_zone` | `VARCHAR(50)` | Đã trim khoảng trắng thừa |
| *(Tự động sinh)* | - | `stg_loaded_at` | `DATETIME2(0)` | `DEFAULT SYSDATETIME()` |
