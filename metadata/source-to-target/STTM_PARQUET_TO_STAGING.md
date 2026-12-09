# Đặc tả Ánh xạ Nguồn sang Tầng Staging (STTM: Raw Sources ➔ DuckDB Staging)

Tài liệu này quy định ánh xạ trực tiếp từ **30 tệp nguồn gốc** trong thư mục `data/` sang các bảng thuộc schema `stage` trong **DuckDB (`data/duckdb/warehouse.duckdb`)**, được điều phối bởi các khối `Data Loader` của **Mage.ai**.

---

## 1. Ánh xạ 24 Tệp Parquet Gốc sang `stage.yellow_tripdata` và `stage.quarantine_tripdata`

- **Nguồn dữ liệu:** `data/Yellow Taxi Trip Record Data/{2024,2025}/yellow_tripdata_YYYY-MM.parquet` (24 tệp, 89.892.322 bản ghi).
- **Cơ chế đọc DuckDB:** `read_parquet(file_path, file_row_number=true)` theo từng tệp trong giao dịch nguyên tử (`BEGIN/COMMIT/ROLLBACK`), tự động xử lý lệch 19 cột năm 2024 vs 20 cột năm 2025 mà không dùng Pandas DataFrame và bảo đảm `source_row_number = file_row_number + 1` xác định tuyệt đối ngay cả khi tắt `preserve_insertion_order`.
- **Phân luồng DQ động (`etl.dq_rules`):** Dòng vi phạm 3 quy tắc cứng (`Reject Sev 4–5`: `pickup` ngoài `[SCOPE_START_DATE, SCOPE_END_DATE)`, `dropoff < pickup`, dòng dư trùng 100%) được định tuyến vào `stage.quarantine_tripdata` kèm `quarantine_reason`; **89.888.448 dòng** hợp lệ nạp vào `stage.yellow_tripdata` kèm `quality_flags` cho 6 quy tắc `Suspect Sev 1–3`, đồng thời tổng hợp vào `etl.dq_audit_log`.

| STT | Cột Parquet gốc (TLC) | Kiểu Parquet | Cột đích trong DuckDB `stage` | Kiểu DuckDB | Quy tắc nạp & Xử lý NULL / Schema |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `filename` (metadata DuckDB) | `VARCHAR` | `source_file` | `VARCHAR` | Đường dẫn tương đối từ `data/` (`NOT NULL`) |
| 2 | *(SHA-256 manifest)* | `VARCHAR` | `source_file_sha256` | `VARCHAR(64)` | Mã băm SHA-256 kiểm chứng toàn vẹn tệp nguồn |
| 3 | `file_row_number + 1` (DuckDB native) | `BIGINT` | `source_row_number` | `BIGINT` | Chỉ số dòng vật lý 1-based từ `read_parquet(..., file_row_number=true)`, bất biến khi chạy lại |
| 4 | *(Trích từ tên tệp)* | `SMALLINT` | `source_file_year` | `SMALLINT` | `2024` hoặc `2025` |
| 5 | *(Trích từ tên tệp)* | `TINYINT` | `source_file_month` | `TINYINT` | `1` đến `12` |
| 6 | `VendorID` | `INTEGER` | `vendor_id` | `INTEGER` | Giữ nguyên (`1, 2, 6, 7` hoặc `NULL`) |
| 7 | `tpep_pickup_datetime` | `TIMESTAMP` | `pickup_datetime` | `TIMESTAMP` | Giữ nguyên giờ địa phương TPEP |
| 8 | `tpep_dropoff_datetime` | `TIMESTAMP` | `dropoff_datetime` | `TIMESTAMP` | Giữ nguyên giờ địa phương TPEP |
| 9 | `passenger_count` | `BIGINT` | `passenger_count` | `BIGINT` | Giữ nguyên `NULL`, `0` và giá trị nguồn |
| 10 | `trip_distance` | `DOUBLE` | `trip_distance_miles` | `DOUBLE` | Giữ nguyên đơn vị dặm (mile); nếu non-finite đưa `NULL` |
| 11 | `RatecodeID` | `BIGINT` | `rate_code_id` | `BIGINT` | Giữ nguyên `1..6`, `99` và `NULL` |
| 12 | `store_and_fwd_flag` | `VARCHAR` | `store_and_forward_flag` | `VARCHAR` | Giữ nguyên `'Y'`, `'N'`, `NULL` |
| 13 | `PULocationID` | `INTEGER` | `pickup_location_id` | `INTEGER` | Mã vùng đón `1–265` |
| 14 | `DOLocationID` | `INTEGER` | `dropoff_location_id` | `INTEGER` | Mã vùng trả `1–265` |
| 15 | `payment_type` | `BIGINT` | `payment_type` | `BIGINT` | Giữ nguyên mã TLC `0–6` (không gộp mã `0` với `NULL`) |
| 16 | `fare_amount` | `DOUBLE` | `fare_amount_usd` | `DOUBLE` | Giữ nguyên USD (kể cả số âm) |
| 17 | `extra` | `DOUBLE` | `extra_usd` | `DOUBLE` | Giữ nguyên USD |
| 18 | `mta_tax` | `DOUBLE` | `mta_tax_usd` | `DOUBLE` | Giữ nguyên USD |
| 19 | `tip_amount` | `DOUBLE` | `tip_amount_usd` | `DOUBLE` | Giữ nguyên USD |
| 20 | `tolls_amount` | `DOUBLE` | `tolls_amount_usd` | `DOUBLE` | Giữ nguyên USD |
| 21 | `improvement_surcharge` | `DOUBLE` | `improvement_surcharge_usd` | `DOUBLE` | Giữ nguyên USD |
| 22 | `total_amount` | `DOUBLE` | `total_amount_usd` | `DOUBLE` | Giữ nguyên USD (không tính lại từ thành phần) |
| 23 | `congestion_surcharge` | `DOUBLE` | `congestion_surcharge_usd` | `DOUBLE` | Giữ nguyên USD (có `NULL` ở `payment_type = 0`) |
| 24 | `Airport_fee` | `DOUBLE` | `airport_fee_usd` | `DOUBLE` | Chuẩn hóa tên chữ thường từ cột vật lý `Airport_fee` |
| 25 | `cbd_congestion_fee` *(2025)* | `DOUBLE` | `cbd_congestion_fee_usd` | `DOUBLE` | Năm 2024 vắng cột → `NULL`; năm 2025 giữ nguyên USD |
| 26 | *(Metadata schema tệp)* | `BOOLEAN` | `source_has_cbd_column` | `BOOLEAN` | `FALSE` (2024) / `TRUE` (2025) |
| 27 | *(Phát sinh tại Stage)* | `VARCHAR` | `quality_flags` | `VARCHAR` | Gắn chuỗi cờ chất lượng ngăn cách bởi `\|` |
| 28 | *(Hệ thống sinh)* | `TIMESTAMP` | `stg_loaded_at` | `TIMESTAMP` | `CURRENT_TIMESTAMP` |

*(Bảng `stage.quarantine_tripdata` có toàn bộ 28 cột trên cộng thêm `quarantine_reason VARCHAR` ghi rõ 1 trong 3 lý do cách ly).*

---

## 2. Ánh xạ Tệp Tra cứu Vùng Taxi sang `stage.taxi_zone_lookup`

- **Nguồn dữ liệu:** `data/Taxi Zones Lookup/taxi+_zone_lookup.csv` (265 dòng).
- **Lệnh nạp DuckDB:** `read_csv_auto('data/Taxi Zones Lookup/taxi+_zone_lookup.csv', header=true)`

| Cột CSV gốc | Kiểu CSV | Cột đích `stage.taxi_zone_lookup` | Kiểu DuckDB | Quy tắc nạp |
| :--- | :--- | :--- | :--- | :--- |
| `LocationID` | `INTEGER` | `location_id` | `INTEGER` | Khóa vùng tự nhiên `1–265` |
| `Borough` | `VARCHAR` | `borough` | `VARCHAR` | `TRIM(Borough)` (giữ nguyên `EWR`, `Unknown`, `N/A`) |
| `Zone` | `VARCHAR` | `zone` | `VARCHAR` | `TRIM(Zone)` |
| `service_zone` | `VARCHAR` | `service_zone` | `VARCHAR` | `TRIM(service_zone)` (giữ chuỗi `'N/A'` khác `NULL`) |
| *(Hệ thống sinh)* | - | `stg_loaded_at` | `TIMESTAMP` | `CURRENT_TIMESTAMP` |

---

## 3. Ánh xạ Shapefile Ranh giới Vùng sang `stage.taxi_zone_boundary`

- **Nguồn dữ liệu:** `data/Taxi Zones Boundary/taxi_zones/taxi_zones.shp` (263 polygon, CRS gốc `EPSG:2263`).
- **Cơ chế đọc & chuyển đổi tọa độ (`pyshp + pyproj + shapely` trong `etl/mage_taxi/utils/etl_helpers.py`):**
  Đọc Shapefile trực tiếp offline bằng `shapefile.Reader`, chuyển đổi hệ tọa độ `pyproj.Transformer.from_crs("EPSG:2263", "EPSG:4326", always_xy=True)`, tính tâm hình học chính xác bằng `shapely` (dùng `representative_point()` nếu centroid rơi ngoài đa giác lõm) và xuất cả `GeoJSON` lẫn `TopoJSON` (263 vùng) phục vụ Power BI — khắc phục hoàn toàn rủi ro thiếu extension mạng của DuckDB `spatial`.

| Thuộc tính Shapefile | Cột đích `stage.taxi_zone_boundary` | Kiểu DuckDB | Quy tắc chuyển đổi |
| :--- | :--- | :--- | :--- |
| `LocationID` | `location_id` | `INTEGER` | Gộp hình học theo `LocationID` nếu có nhiều phần |
| `zone`, `borough` | `zone_name`, `borough` | `VARCHAR` | Đối chiếu khớp 100% với `stage.taxi_zone_lookup` |
| `Shape_Leng`, `Shape_Area` | `shape_leng`, `shape_area` | `DOUBLE` | Giữ nguyên thuộc tính tham chiếu |
| `geom` (Shapefile Polygon) | `geometry_geojson` | `VARCHAR` | Chuyển đổi sang WGS84 (`EPSG:4326`) dạng chuỗi GeoJSON cho Power BI |
| *(Hệ thống sinh)* | `stg_loaded_at` | `TIMESTAMP` | `CURRENT_TIMESTAMP` |
