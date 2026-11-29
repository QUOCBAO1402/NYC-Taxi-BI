# Đặc tả Kiến trúc Kho Dữ liệu 3 Tầng Mở rộng OLAP (DuckDB + dbt + Mage.ai)

Tài liệu này đặc tả kiến trúc tổng thể cho hệ thống Kho dữ liệu và Trí tuệ kinh doanh **NYC Yellow Taxi 2024–2025**, tuân thủ đề cương đồ án môn học **CSC12107 (HCMUS)** và bộ công nghệ chuẩn của 3 buổi Seminar thực hành: **DuckDB + dbt (`dbt-duckdb`) + Mage.ai + OLAP Cube + Export Parquet → Power BI**.

---

## 1. Sơ đồ Kiến trúc Tổng thể (Overall Architecture)

```text
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                                  TIER 1: DATA SOURCES (data/)                                 │
│  ┌──────────────────────────────────┐  ┌──────────────────────────┐  ┌──────────────────────┐ │
│  │ 24 Files Parquet Yellow Taxi     │  │ Taxi Zones Lookup (CSV)  │  │ Taxi Zones Boundary  │ │
│  │ 2024 (19 cols) & 2025 (20 cols)  │  │ taxi+_zone_lookup.csv    │  │ taxi_zones.shp/.dbf/ │ │
│  │ 89.892.322 bản ghi (~1,52 GB)    │  │ 265 LocationID           │  │ .prj (263 polygons)  │ │
│  └────────────────┬─────────────────┘  └────────────┬─────────────┘  └──────────┬───────────┘ │
└───────────────────┼─────────────────────────────────┼───────────────────────────┼─────────────┘
                    │ DuckDB native read_parquet(..., union_by_name=true, filename=true)
                    │ + read_csv_auto() + spatial ST_Read() — điều phối bởi Mage.ai Data Loader
                    ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                         DUCKDB WAREHOUSE (data/duckdb/warehouse.duckdb)                       │
│                                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────────────────────────┐  │
│  │ CONTROL & METADATA LAYER (Schema: etl)                                                  │  │
│  │  • etl.metadata  (source_name, lset, cet) — Watermark nạp incremental theo Seminar 2    │  │
│  │  • etl.batch_run (batch_id, source_file, sha256, status, rows_read/loaded/quarantined)  │  │
│  └─────────────────────────────────────────────────────────────────────────────────────────┘  │
│                                              │                                                │
│  ┌─────────────────────────────────────────────────────────────────────────────────────────┐  │
│  │ TIER 2: STAGING LAYER (Schema: stage)                                                   │  │
│  │  • stage.yellow_tripdata      (89.888.448 dòng hợp lệ chuẩn hóa schema 2024/2025)       │  │
│  │  • stage.quarantine_tripdata  (3.874 dòng cách ly vi phạm 3 quy tắc cứng)               │  │
│  │  • stage.taxi_zone_lookup     (265 dòng từ CSV gốc)                                     │  │
│  │  • stage.taxi_zone_boundary   (263 polygon chuyển hệ tọa độ EPSG:2263 → EPSG:4326)      │  │
│  └───────────────────────────────────────────┬─────────────────────────────────────────────┘  │
│                                              │ dbt-duckdb (SQL + Jinja, DAG, Automated Tests) │
│                                              ▼                                                │
│  ┌─────────────────────────────────────────────────────────────────────────────────────────┐  │
│  │ TIER 3: DIMENSIONAL DATA STORE — DDS (Schema: dds, Star Schema)                         │  │
│  │  7 Conformed Dimensions (đều có dòng sentinel Unknown = -1):                            │  │
│  │    • dds.Dim_Date (763 dòng: 2024-01-01 → 2026-01-31)   • dds.Dim_Vendor (5 dòng)       │  │
│  │    • dds.Dim_Time (1.441 dòng: 00:00 → 23:59)           • dds.Dim_PaymentType (8 dòng)  │  │
│  │    • dds.Dim_Location (266 dòng + GeoJSON)              • dds.Dim_RateCode (8 dòng)     │  │
│  │    • dds.Dim_PassengerGroup (7 dòng)                                                    │  │
│  │  1 Transactional Fact Table:                                                            │  │
│  │    • dds.Fact_Taxi_Trip (TripKey SHA-256, 10 FKs NOT NULL, Measures, Flags, Lineage)    │  │
│  └───────────────────────────────────────────┬─────────────────────────────────────────────┘  │
│                                              │ dbt OLAP Models (ROLLUP / CUBE / GROUPING SETS)│
│                                              ▼                                                │
│  ┌─────────────────────────────────────────────────────────────────────────────────────────┐  │
│  │ TIER 4: OLAP CUBE LAYER (Schema: olap)                                                  │  │
│  │  • olap.cube_trip_revenue        (ROLLUP Thời gian × ROLLUP Vùng × CUBE Vendor/Payment) │  │
│  │  • olap.cube_pickup_dropoff_time (ROLLUP Ngày × Khung giờ/Giờ/Cuối tuần cho Đón & Trả)  │  │
│  │  • olap.cube_passenger_rate      (ROLLUP Năm-Tháng × CUBE Nhóm khách/RateCode/Cự ly)    │  │
│  └───────────────────────────────────────────┬─────────────────────────────────────────────┘  │
└──────────────────────────────────────────────┼────────────────────────────────────────────────┘
                                               │ Mage.ai Data Exporter:
                                               │ COPY (SELECT * FROM ...) TO '.../*.parquet'
                                               ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                         BI CONSUMPTION LAYER (data/exports/parquet/)                          │
│  • Xuất file Parquet nén ZSTD cho các bảng dds.Dim_*, olap.cube_* và bảng tuyến/tóm tắt      │
│  • Power BI Desktop kết nối trực tiếp (Get Data → File → Parquet) + bản đồ GeoJSON 263 vùng  │
│  • Truy vấn trực tiếp 5 phép toán OLAP (Roll-up, Drill-down, Slice, Dice, Pivot) trên DuckDB │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Chi tiết Từng Tầng Kiến trúc

### 2.1. Tier 1: Nguồn Dữ liệu Gốc (`data/`)
Hệ thống đọc **trực tiếp** từ 30 tệp nguồn gốc đã kiểm chứng toàn vẹn SHA-256 ở Giai đoạn 1 (không yêu cầu bước tiền xử lý ngoài luồng hay thư mục trung gian bên ngoài):
1. **Yellow Taxi Trip Records (`data/Yellow Taxi Trip Record Data/{2024,2025}/*.parquet`):**
   - 24 tệp Parquet (tháng `01/2024` đến `12/2025`), tổng **89.892.322 bản ghi** (~1,52 GB).
   - Lệch cấu trúc đã được xác minh: 12 tệp năm 2024 có 19 cột; 12 tệp năm 2025 có 20 cột (bổ sung `cbd_congestion_fee`).
2. **Taxi Zones Lookup (`data/Taxi Zones Lookup/taxi+_zone_lookup.csv`):**
   - 265 mã vùng (`LocationID` 1–265), gồm 5 quận NYC, `EWR`, `264 = Unknown`, `265 = Outside of NYC`.
3. **Taxi Zones Boundary (`data/Taxi Zones Boundary/taxi_zones/taxi_zones.shp` cùng `.shx/.dbf/.prj/.cpg`):**
   - 263 đa giác không gian (`POLYGON`), hệ tọa độ gốc `NAD83 / New York Long Island (EPSG:2263)`. Hai mã `264` và `265` không có hình học.

### 2.2. Control & Metadata Layer (Schema `etl` trong DuckDB)
Áp dụng trực tiếp mẫu **Seminar Topic 2** kết hợp quản trị mẻ nạp cho tập file Parquet lớn:
- **`etl.metadata(source_name VARCHAR PRIMARY KEY, lset TIMESTAMP, cet TIMESTAMP)`:** Lưu mốc thời gian chiết xuất thành công gần nhất (`lset` – Last Successful Extraction Time) và thời điểm chiết xuất hiện tại (`cet` – Current Extraction Time) cho từng nhóm nguồn (`yellow_tripdata_2024`, `yellow_tripdata_2025`, `taxi_zone_lookup`, `taxi_zone_boundary`).
- **`etl.batch_run`:** Ghi nhật ký chi tiết theo từng file Parquet (đường dẫn tương đối, mã băm `SHA-256`, số dòng đọc, số dòng vào `stage.yellow_tripdata`, số dòng vào `stage.quarantine_tripdata`, tổng `total_amount`, trạng thái `RUNNING / SUCCESS / FAILED`, thời lượng thực thi và thông báo lỗi nếu có). Cơ chế này giúp tái nạp idempotent theo từng tệp mà không nhân bản dữ liệu.

### 2.3. Tier 2: Tầng Trung gian Staging (Schema `stage` trong DuckDB)
Vì tập dữ liệu có gần 90 triệu dòng, **tuyệt đối không đọc qua Pandas `DataFrame` trong bộ nhớ** (sẽ gây tràn RAM như cảnh báo mục 14 của Seminar Topic 1). Thay vào đó, khối `Data Loader` của **Mage.ai** gọi trực tiếp **DuckDB SQL** (`read_parquet(..., union_by_name=true, filename=true)`) với cấu hình tràn đĩa an toàn (`SET memory_limit = '4GB'; SET temp_directory = './tmp/duckdb_spill';`):
1. **`stage.yellow_tripdata`:** Chứa **89.888.448 dòng** sau khi chuẩn hóa tên cột (hợp nhất lệch schema 2024/2025 bằng `union_by_name=true`, gắn `source_has_cbd_congestion_fee_column`), bổ sung lineage (`source_file`, `source_file_sha256`, `source_row_number`, `source_file_year`, `source_file_month`, `stg_loaded_at`) và tách riêng 3 quy tắc cách ly cứng.
2. **`stage.quarantine_tripdata`:** Cách ly **3.874 dòng** vi phạm 3 quy tắc bất khả kháng (`pickup_outside_2024_2025_scope`: 59 dòng; `dropoff_before_pickup`: 3.810 dòng; `exact_duplicate_surplus`: 5 dòng dư trùng 100%) kèm cột `quarantine_reason` phục vụ đối soát và kiểm toán.
3. **`stage.taxi_zone_lookup`:** Nạp nguyên bản 265 vùng từ `taxi+_zone_lookup.csv` qua `read_csv_auto()`.
4. **`stage.taxi_zone_boundary`:** Đọc trực tiếp Shapefile bằng DuckDB extension `spatial` (`ST_Read`), chuyển đổi hệ tọa độ `EPSG:2263 → EPSG:4326` (`ST_Transform`) và xuất chuỗi `GeoJSON` theo `LocationID`.

### 2.4. Tier 3: Kho Dữ liệu Đa chiều DDS (Schema `dds` — dbt + DuckDB)
Được xây dựng và quản trị bằng **dbt (`dbt-core` + `dbt-duckdb`)** theo mô hình hình sao **Star Schema (Kimball)**:
- **Cấu hình schema sạch:** Dùng macro `generate_schema_name` trong dbt để tạo đúng tên schema `stage`, `dds`, `olap` (tránh tiền tố ghép `main_dds`, `main_olap` mặc định).
- **7 Conformed Dimensions** (`Dim_Date`, `Dim_Time`, `Dim_Location`, `Dim_Vendor`, `Dim_PaymentType`, `Dim_RateCode`, `Dim_PassengerGroup`) — mọi bảng đều có dòng mặc định `Key = -1` (`Unknown / Missing`) để đảm bảo 10 khóa ngoại ở Fact là `NOT NULL` và phép `JOIN` không bao giờ rớt dòng.
- **Chiến lược cập nhật Dimension (theo Seminar Topic 2):**
  - `Dim_Date`, `Dim_Time`, `Dim_PassengerGroup`: Dimension sinh cố định (`materialized='table'`).
  - `Dim_Location`, `Dim_Vendor`, `Dim_PaymentType`, `Dim_RateCode`: Mặc định **SCD Type 1** (`materialized='incremental'`, `unique_key`), đồng thời thiết kế sẵn cấu hình `dbt snapshot` (`strategy='check'`) cho **SCD Type 2** phòng trường hợp danh mục vùng hoặc tên nhà cung cấp thay đổi trong tương lai.
- **1 Transactional Fact (`dds.Fact_Taxi_Trip`):** Grain = 1 chuyến xe hoàn tất sau cách ly & loại trùng hoàn toàn. Dùng khóa chính xác định `TripKey = sha256(source_file || '/' || source_row_number)` giúp nạp lại an toàn (idempotent), giữ kiểu số thực `DOUBLE` và nguyên `BIGINT` của DuckDB để không bao giờ tràn số khi có ngoại lệ GPS/tiền tệ.

### 2.5. Tier 4: Tầng OLAP Cube (Schema `olap` — Seminar Topic 3)
Triển khai ngay trong dự án **dbt** (`models/olap/*.sql`, `materialized='table'`, `schema='olap'`) sử dụng cú pháp SQL OLAP gốc của DuckDB (`ROLLUP`, `CUBE`, `GROUPING SETS`, `GROUPING()` / `GROUPING_ID()`):
- Không `CUBE()` đồng thời các chiều cardinality lớn (như 762 ngày × 1.440 phút × 265 vùng) để tránh bùng nổ tổ hợp. Thay vào đó, tách thành **3 Cube chuyên đề**:
  1. `olap.cube_trip_revenue` — Tổng hợp doanh thu, số chuyến, hành khách theo phân cấp Thời gian (`Year → Quarter → Month`), phân cấp Vùng (`Borough → Zone`), kết hợp `CUBE(Vendor, PaymentType)`.
  2. `olap.cube_pickup_dropoff_time` — Tổng hợp lượt đón (Pickup) và lượt trả (Dropoff) theo phân cấp Ngày (`Year → Quarter → Month → Day`) và Khung giờ/Giờ/Cuối tuần.
  3. `olap.cube_passenger_rate` — Tổng hợp số chuyến, tỷ lệ tip thẻ và tốc độ hợp lệ theo `ROLLUP(Year, Month)` × `CUBE(PassengerGroup, RateCode, TripDistanceBucket)`.
- Hỗ trợ chạy trực tiếp đủ **5 phép toán OLAP**: **ROLL-UP**, **DRILL-DOWN**, **SLICE**, **DICE**, và **PIVOT** (dùng cả `PIVOT ... ON ... USING` gốc của DuckDB lẫn `CASE WHEN` chuẩn SQL).

### 2.6. Tầng Khai thác BI & Cầu nối Parquet → Power BI (Seminar Topic 3 Bước 4)
Do DuckDB sử dụng cơ chế **Single-Writer Lock** (cảnh báo mục 5, Seminar Topic 1) và Power BI Desktop hỗ trợ đọc tệp Parquet cực nhanh mà không cần cài thêm ODBC driver:
- Khối cuối cùng trong pipeline **Mage.ai** là **Data Exporter (Python)** chạy lệnh DuckDB:
  `COPY (SELECT * FROM <schema.table>) TO 'data/exports/parquet/<name>.parquet' (FORMAT PARQUET, COMPRESSION ZSTD);`
- Xuất toàn bộ 7 bảng `dds.Dim_*`, 3 bảng `olap.cube_*`, 4 bảng tổng hợp chuyên dụng (`olap.agg_revenue_location_vendor_hourly`, `olap.agg_revenue_daily_borough_vendor`, `olap.agg_routes_monthly`, `olap.agg_zone_spatial`) và tệp `taxi_zones_wgs84.geojson`.
- **Power BI Desktop** kết nối trực tiếp qua **Get Data → File → Parquet** (chế độ Import siêu nhẹ, nén cột sẵn, không bao giờ xung đột khóa file `.duckdb` khi ETL đang chạy).

---

## 3. Bảng Tổng hợp Công nghệ & Phiên bản (Khớp Seminar Topic 1–3)

| Thành phần | Công nghệ / Phiên bản khuyến nghị | Vai trò trong NYC-Taxi-BI |
| :--- | :--- | :--- |
| **Runtime** | Python `3.11.x` (hỗ trợ `3.10–3.12`) | Chạy môi trường `.venv` hoặc Docker Container |
| **Kho dữ liệu (OLAP Engine)** | **DuckDB** (`>=1.1.0`, khuyến nghị đồng bộ version giữa host & container) | Lưu trữ `warehouse.duckdb` (`etl`, `stage`, `dds`, `olap`), đọc thẳng Parquet & GIS `spatial` |
| **Biến đổi & Kiểm thử (Transform)** | **dbt-core** (`>=1.8.0`) + **dbt-duckdb** (`>=1.8.0`) | Mô hình hóa `stage → dds → olap`, quản lý DAG, Data Catalog & schema tests tự động |
| **Điều phối Pipeline (Orchestrator)** | **Mage.ai** (`>=0.9.73`, kèm `pandas>=2.1.0,<3.0.0`) | Quản lý luồng khối (`init_duckdb`, `Data Loader`, `dbt blocks`, `Data Exporter`), lịch chạy CRON/Trigger |
| **Trực quan hóa (BI)** | **Power BI Desktop** | Nạp trực tiếp `.parquet` & GeoJSON, xây dựng DAX Measures và 4 trang Dashboard tương tác |
| **Đóng gói môi trường (Tùy chọn)** | **Docker Desktop + WSL2 (`docker-compose.yml`)** | Đảm bảo cả 4 thành viên chạy đồng nhất 100%, tránh lỗi biên dịch C++/Pillow trên Windows |

---

*Tài liệu này là căn cứ kiến trúc chính thức cho toàn bộ đặc tả DDS, OLAP Cube, STTM, kịch bản DuckDB SQL, kiểm thử và báo cáo Giai đoạn 2.*
