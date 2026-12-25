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
                    │ DuckDB native read_parquet(..., file_row_number=true)
                    │ + read_csv_auto() + Python GIS (pyshp + pyproj + shapely) — Mage.ai Data Loader
                    ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────┐
│                         DUCKDB WAREHOUSE (data/duckdb/warehouse.duckdb)                       │
│                                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────────────────────────┐  │
│  │ CONTROL, METADATA & AUDIT DQ LAYER (Schema: etl)                                        │  │
│  │  • etl.metadata     (source_name, lset, cet) — Watermark nạp incremental theo Seminar 2 │  │
│  │  • etl.batch_run    (batch_id, stage_name, lset, cet, sha256, status, rows_read/loaded) │  │
│  │  • etl.dq_rules     (10 quy tắc DQ động nhóm R/A/F, Severity 1–5, is_enabled)           │  │
│  │  • etl.dq_audit_log (Nhật ký tổng hợp 2 nhánh Reject Sev 4–5 & Suspect Sev 1–3)         │  │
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

### 2.2. Control, Metadata & Audit DQ Layer (Schema `etl` trong DuckDB)
Áp dụng trực tiếp mẫu **Seminar Topic 2** kết hợp khung Kiểm toán DQ đa mức (`Severity 1–5`):
- **`etl.metadata(source_name VARCHAR PRIMARY KEY, lset TIMESTAMP, cet TIMESTAMP)`:** Lưu mốc thời gian chiết xuất thành công gần nhất (`lset`) và hiện tại (`cet`), tự động cấp phát cho năm mới (`2026+`) và chỉ tiến watermark khi thực sự có tệp được nạp (`files_processed > 0`).
- **`etl.batch_run`:** Ghi nhật ký chi tiết theo từng tệp nguồn kèm `stage_name`, `lset`, `cet`, mã băm `SHA-256`, số dòng đọc/nạp/cách ly, tổng `total_amount`, trạng thái `RUNNING / SUCCESS / FAILED` và thông báo lỗi.
- **`etl.dq_rules`:** Bảng tham số 10 quy tắc DQ động (nhóm `R` Cách ly cứng, `A` Ngoại lệ vận hành, `F` Tài chính & Trường thiếu; mức độ `Severity 1–5`, cờ `is_enabled`) do khối `load_stage_trips.py` đọc trực tiếp từ DuckDB mỗi lần chạy.
- **`etl.dq_audit_log`:** Tổng hợp kết quả kiểm toán theo từng mẻ nạp cho cả 2 nhánh **Reject (`Severity 4–5`)** và **Suspect (`Severity 1–3`)**, xuất Parquet phục vụ Trang 6 Power BI.

### 2.3. Tier 2: Tầng Trung gian Staging (Schema `stage` trong DuckDB)
Vì tập dữ liệu có gần 90 triệu dòng, **tuyệt đối không đọc qua Pandas `DataFrame` trong bộ nhớ** (sẽ gây tràn RAM như cảnh báo mục 14 của Seminar Topic 1). Thay vào đó, khối `Data Loader` của **Mage.ai** gọi trực tiếp **DuckDB SQL** (`read_parquet(..., file_row_number=true)`) trong giao dịch nguyên tử (`BEGIN / COMMIT / ROLLBACK`) với cấu hình tràn đĩa an toàn (`SET memory_limit = '4GB'; SET temp_directory = './tmp/duckdb_spill';`):
1. **`stage.yellow_tripdata`:** Chứa **89.888.448 dòng** sau khi chuẩn hóa schema 2024/2025 (`source_has_cbd_column`), gắn `source_row_number = file_row_number + 1` (xác định tuyệt đối ngay cả khi `preserve_insertion_order=false`), gắn chuỗi `quality_flags` cho 6 cờ nghi ngờ (`Severity 1–3`) và tách riêng 3 quy tắc cách ly cứng.
2. **`stage.quarantine_tripdata`:** Cách ly **3.874 dòng** vi phạm 3 quy tắc cứng (`R01_OUTSIDE_SCOPE`: 59 dòng; `R02_DROPOFF_BEFORE_PICKUP`: 3.810 dòng; `R03_EXACT_DUPLICATE`: 5 dòng dư trùng 100%) kèm `quarantine_reason`.
3. **`stage.taxi_zone_lookup`:** Nạp nguyên bản 265 vùng từ `taxi+_zone_lookup.csv` qua `read_csv_auto()`.
4. **`stage.taxi_zone_boundary`:** Đọc trực tiếp Shapefile bằng bộ thư viện Python chuẩn **`pyshp (shapefile) + pyproj + shapely`** (ổn định offline hoàn toàn, không phụ thuộc tải extension mạng của DuckDB `spatial`), chuyển đổi hệ tọa độ `EPSG:2263 → EPSG:4326`, tính tâm hình học chính xác bằng `shapely` và lưu chuỗi `GeoJSON` theo `LocationID`.

### 2.4. Tier 3: Kho Dữ liệu Đa chiều DDS (Schema `dds` — dbt + DuckDB)
Được xây dựng và quản trị bằng **dbt (`dbt-core 1.10.3` + `dbt-duckdb 1.11.1`)** theo mô hình hình sao **Star Schema (Kimball)**:
- **Cấu hình schema sạch:** Dùng macro `generate_schema_name` trong dbt để tạo đúng tên schema `stage`, `dds`, `olap` (tránh tiền tố ghép `main_dds`, `main_olap` mặc định).
- **7 Conformed Dimensions** (`Dim_Date`, `Dim_Time`, `Dim_Location`, `Dim_Vendor`, `Dim_PaymentType`, `Dim_RateCode`, `Dim_PassengerGroup`) — mọi bảng đều có dòng mặc định `Key = -1` (`Unknown / Missing`) để đảm bảo 10 khóa ngoại ở Fact là `NOT NULL` và phép `JOIN` không bao giờ rớt dòng.
- **Chiến lược cập nhật Dimension & SCD Type 2 (theo Seminar Topic 2):**
  - `Dim_Date`, `Dim_Time`, `Dim_PassengerGroup`: Dimension sinh cố định (`materialized='table'`).
  - `Dim_Location` (giữ khóa ổn định `LocationKey = LocationID`), `Dim_Vendor`, `Dim_PaymentType`, `Dim_RateCode`: Mặc định **SCD Type 1** (`materialized='table'`), kết hợp **`dbt snapshot` SCD Type 2** thực thi tự động (`snapshots/snap_dim_location.sql`, `strategy='check'`, theo dõi lịch sử `borough`, `zone`, `service_zone` kèm `dbt_valid_from / dbt_valid_to`) và kịch bản kiểm chứng micro-batch `scripts/demo_scd2_snapshot.py`.
- **1 Transactional Fact (`dds.Fact_Taxi_Trip`):** Grain = 1 chuyến xe hoàn tất sau cách ly & loại trùng hoàn toàn. Khóa chính `TripKey = sha256(source_file || '/' || source_row_number)` dựa trên `file_row_number` vật lý bảo đảm **xác định 100% (bit-for-bit deterministic)** và idempotent khi chạy lại.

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
- Xuất **22 tệp** vào `data/exports/parquet/`: 7 bảng `dds.Dim_*`, `dim_year_month`, 3 bảng `olap.cube_*`, 4 bảng tổng hợp (`agg_revenue_location_vendor_hourly`, `agg_revenue_daily_borough_vendor`, `agg_routes_monthly`, `agg_zone_spatial`), 3 bảng kiểm toán cô lập (`etl_batch_run`, `etl_dq_audit_log`, `etl_dq_rules`), 2 bảng AI (`ai_executive_summary`, `ai_daily_forecast_anomaly`) và 2 tệp GIS (`taxi_zones_wgs84.geojson` + `taxi_zones_wgs84.topojson`).
- **Power BI Desktop** kết nối trực tiếp qua **Get Data → File → Parquet** (chế độ Import siêu nhẹ, nén cột sẵn, không bao giờ xung đột khóa file `.duckdb` khi ETL đang chạy).

---

## 3. Bảng Tổng hợp Công nghệ & Phiên bản Ghim cứng (Khớp `requirements.txt` & Docker)

| Thành phần | Công nghệ / Phiên bản ghim cứng | Vai trò trong NYC-Taxi-BI |
| :--- | :--- | :--- |
| **Runtime** | Python `3.11.x` | Môi trường thực thi `.venv` & Docker Container |
| **Kho dữ liệu (OLAP Engine)** | **`duckdb==2.0.1`** | Lưu trữ `warehouse.duckdb` (`etl`, `stage`, `dds`, `olap`), đọc thẳng Parquet ZSTD |
| **Biến đổi & Kiểm thử (Transform)** | **`dbt-core==1.10.3`** + **`dbt-duckdb==1.11.1`** | Mô hình hóa `stage → dds → olap`, `dbt snapshot` SCD2, `98` data tests & `dbt docs` |
| **Điều phối Pipeline (Orchestrator)** | **`mage-ai==0.9.79`** (kèm `pandas==2.3.3`, `pyarrow==19.0.1`) | DAG 9 bước tuần tự (`nyc_taxi_dw_pipeline`), Trigger `Run@once` & CRON `0 2 5 * *` |
| **Xử lý Không gian GIS** | **`pyshp==3.1.13`** + **`pyproj==3.7.2`** + **`shapely==2.2.0`** | Đọc Shapefile offline, chuyển `EPSG:2263 → 4326`, tính tâm hình học & sinh GeoJSON/TopoJSON |
| **Trực quan hóa (BI)** | **Power BI Desktop** (PBIP v4.2 TMDL + v4.0 PBIR) | 6 trang Dashboard (64 biểu đồ, 80 DAX, `dim_date` Mark as Date Table + Time Intelligence, Drill-through, Audit DQ) |
| **Đóng gói môi trường** | **Docker Desktop + WSL2 (`docker-compose.yml`)** | Đảm bảo cả 4 thành viên chạy đồng nhất 100% phiên bản `duckdb==2.0.1` |

---

*Tài liệu này là căn cứ kiến trúc chính thức cho toàn bộ đặc tả DDS, OLAP Cube, STTM, kịch bản DuckDB SQL, kiểm thử và báo cáo Giai đoạn 2.*
