# Thiết kế Luồng Tự động hóa ETL Pipeline (Mage.ai + dbt + DuckDB)

Tài liệu này đáp ứng yêu cầu *"Design an automated ETL workflow pipeline"* trong đề cương môn học **CSC12107**, được thiết kế bám sát mô hình kiến trúc của **Seminar Topic 1, 2 và 3 (DuckDB)** và tối ưu đặc thù cho quy mô **89.892.322 bản ghi** của NYC Yellow Taxi 2024–2025.

---

## 1. Sơ đồ Luồng Thực thi (Mage.ai Pipeline DAG)

```text
[1. CUSTOM: init_duckdb]
  • Khởi tạo data/duckdb/warehouse.duckdb
  • Tạo 4 schema: etl, stage, dds, olap
  • Tạo & seed bảng etl.metadata(source_name, lset, cet) và etl.batch_run
            │
            ▼
[2. DATA LOADER: get_lset_cet]
  • Đọc danh sách nguồn & watermark (lset, cet) từ etl.metadata
  • Quét manifest 24 file Parquet trong data/Yellow Taxi Trip Record Data/ + kiểm tra SHA-256
            │
            ├───────────────────────────────┬───────────────────────────────┐
            ▼                               ▼                               ▼
[3a. LOADER: load_stage_trips]  [3b. LOADER: load_stage_zones]  [3c. LOADER: load_stage_boundary]
  • Dùng DuckDB SQL trực tiếp      • DuckDB read_csv_auto()        • DuckDB spatial ST_Read()
    read_parquet(union_by_name)    • Nạp 265 dòng vào              • Chuyển EPSG:2263 → 4326
  • Tách 3 quy tắc cứng sang         stage.taxi_zone_lookup        • Xuất GeoJSON vào
    stage.quarantine_tripdata                                        stage.taxi_zone_boundary
  • Nạp 89.888.448 dòng vào
    stage.yellow_tripdata
  • Cập nhật etl.batch_run &
    etl.metadata (lset, cet)
            │                               │                               │
            └───────────────────────────────┴───────────────────────────────┘
                                            │
                                            ▼
[4. DBT MODELS: dds_dimensions]  (Chạy song song 7 Dimension models qua dbt-duckdb)
  • dim_date (763 dòng) • dim_time (1.441 dòng) • dim_location (266 dòng)
  • dim_vendor (5)      • dim_payment_type (8)  • dim_rate_code (8)   • dim_passenger_group (7)
                                            │
                                            ▼
[5. DBT MODEL: fact_taxi_trip]
  • Join stage.yellow_tripdata với 7 Dimensions (COALESCE khóa ngoại về -1)
  • Sinh TripKey = sha256(source_file || '/' || source_row_number)
  • Tính duration_seconds, duration_minutes, speed_mph, trip_distance_bucket, các cờ KPI
  • Sắp xếp vật lý theo (PickupDateKey, PickupLocationKey)
                                            │
                                            ▼
[6. DBT TEST: test_dds_quality]
  • Chạy tự động dbt test (unique, not_null, accepted_values, relationships trên 10 FK)
  • Chạy singular tests: verify_dds_integrity & reconcile_staging_to_dds (sai số <= 0.01 USD)
  • Dừng pipeline ngay lập tức (Fail-fast) nếu bất kỳ bài kiểm thử nào thất bại
                                            │
                                            ▼
[7. DBT MODELS: olap_cubes]  (Chạy song song các bảng tầng schema olap)
  • olap.cube_trip_revenue        • olap.cube_pickup_dropoff_time
  • olap.cube_passenger_rate      • olap.agg_routes_monthly & olap.agg_zone_spatial
                                            │
                                            ▼
[8. DATA EXPORTER: export_parquet_for_powerbi]
  • DuckDB COPY (SELECT * FROM ...) TO 'data/exports/parquet/<name>.parquet' (FORMAT PARQUET, ZSTD)
  • Xuất kèm file data/exports/parquet/taxi_zones_wgs84.geojson cho bản đồ GIS Power BI
  • Đóng kết nối con.close() sạch sẽ (tránh lỗi Single-Writer Lock)
```

---

## 2. Cơ chế Xử lý Kỹ thuật Trọng yếu (Chống tràn RAM & Đảm bảo Idempotency)

| Thách thức thực tế | Giải pháp thiết kế trong Pipeline |
| :--- | :--- |
| **89,89 triệu dòng dễ gây OOM nếu dùng Pandas** | Toàn bộ khối `load_stage_trips` không gọi `pd.read_parquet()` hay `.fetchdf()`. Thay vào đó, Python block chỉ mở kết nối DuckDB, cấu hình `SET memory_limit = '4GB'; SET temp_directory = './tmp/duckdb_spill';` rồi để engine C++ vectorized của DuckDB đọc, chuẩn hóa và ghi trực tiếp vào bảng `stage.*`. |
| **Lệch schema 2024 (19 cột) vs 2025 (20 cột)** | Sử dụng `read_parquet(file_path, union_by_name=true, filename=true)` hoặc kiểm tra metadata schema từng file để gán `cbd_congestion_fee_usd = NULL` kèm `source_has_cbd_congestion_fee_column = FALSE` cho năm 2024. |
| **Chạy lại pipeline nhiều lần không trùng dữ liệu** | Bảng `etl.batch_run` kiểm tra cặp `(source_file, source_file_sha256, status='SUCCESS')`. Nếu tệp đã nạp thành công và mã băm không đổi thì bỏ qua (incremental); nếu nạp lại toàn bộ sẽ xóa theo `source_file` trước khi nạp và dùng khóa xác định `TripKey` ở Fact. |
| **Xung đột khóa tệp DuckDB (Single-Writer Lock)** | Mỗi block Mage.ai dùng khối `try ... finally: con.close()` để giải phóng lock ngay khi kết thúc; các khối ghi chạy tuần tự trong DAG; Power BI đọc tệp `.parquet` đã xuất thay vì giữ kết nối trực tiếp vào `warehouse.duckdb`. |
| **Đồng bộ môi trường giữa Windows & Docker** | Trong `profiles.yml` của dbt dùng biến môi trường Jinja: `path: "{{ env_var('DUCKDB_DATABASE_PATH', '../data/duckdb/warehouse.duckdb') }}"` (theo Seminar Topic 1, lỗi #8). Ghim `pandas>=2.1.0,<3.0.0` và đúng version DuckDB trong `docker-compose.yml`. |

---

## 3. Lập lịch & Kích hoạt Tự động (Triggers)

- **Manual / Ad-hoc Trigger (`Run@once`):** Dùng cho giai đoạn phát triển, kiểm thử toàn bộ 24 tháng 2024–2025 và tái lập khi có dữ liệu mới.
- **Schedule Trigger (CRON):** Thiết kế sẵn lịch chạy định kỳ hàng tháng `0 2 5 * *` (02:00 sáng ngày mùng 5 hàng tháng — thời điểm NYC TLC thường công bố tệp tháng mới) để nạp tăng trưởng dựa trên `etl.metadata (lset, cet)`.
- **Cơ chế cảnh báo & khôi phục:** Mọi block đều có hàm `@test` kiểm tra đầu ra (`assert output is not None`) và ghi log thất bại kèm `error_message` vào `etl.batch_run`.
