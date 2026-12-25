# Thiết kế Luồng Tự động hóa ETL Pipeline (Mage.ai + dbt + DuckDB)

Tài liệu này đáp ứng yêu cầu *"Design an automated ETL workflow pipeline"* trong đề cương môn học **CSC12107**, được thiết kế bám sát mô hình kiến trúc của **Seminar Topic 1, 2 và 3 (DuckDB)** và tối ưu đặc thù cho quy mô **89.892.322 bản ghi** của NYC Yellow Taxi 2024–2025.

---

## 1. Sơ đồ Luồng Thực thi (Mage.ai Pipeline DAG)

```text
[1. CUSTOM: init_duckdb]
  • Khởi tạo data/duckdb/warehouse.duckdb (duckdb==2.0.1)
  • Tạo 4 schema: etl, stage, dds, olap
  • Tạo & seed etl.metadata(source_name, lset, cet), etl.batch_run (+stage_name, lset, cet),
    etl.dq_rules (10 quy tắc động R/A/F, Severity 1–5) & etl.dq_audit_log
            │
            ▼
[2. DATA LOADER: get_lset_cet]
  • Đọc danh sách nguồn & watermark (lset, cet) từ etl.metadata (tự thêm nguồn cho năm mới)
  • Dừng ngay nếu có tệp tháng ngoài [SCOPE_START_DATE, SCOPE_END_DATE)
  • Quét manifest 24 file Parquet trong data/Yellow Taxi Trip Record Data/ + tính SHA-256
            │
            ▼  (Tuần tự tuyệt đối với concurrency_config.block_run_limit = 1 — tránh Single-Writer Lock!)
[3a. LOADER: load_stage_trips]
  • DuckDB SQL trực tiếp read_parquet(..., file_row_number=true) trong giao dịch BEGIN/COMMIT/ROLLBACK
  • Đọc động 10 quy tắc từ etl.dq_rules (is_enabled=TRUE)
  • Cách ly 3 quy tắc cứng (Reject Sev 4–5) sang stage.quarantine_tripdata; gắn quality_flags (Suspect Sev 1–3)
  • Nạp 89.888.448 dòng vào stage.yellow_tripdata; ghi etl.batch_run & etl.dq_audit_log
  • Chỉ cập nhật etl.metadata (lset, cet) cho các nguồn thực sự có tệp nạp mới (files_processed > 0)
            │
            ▼
[3b. LOADER: load_stage_zones_and_boundary]
  • DuckDB read_csv_auto() nạp 265 dòng vào stage.taxi_zone_lookup
  • Python GIS (pyshp + pyproj + shapely) đọc Shapefile 263 vùng, chuyển EPSG:2263 → EPSG:4326 GeoJSON
  • Nạp vào stage.taxi_zone_boundary trong giao dịch nguyên tử; cập nhật etl.batch_run & etl.metadata
            │
            ▼
[4. TRANSFORMER: run_dbt_dds_dims]  (Chạy 7 Dimension models + dbt snapshot SCD Type 2)
  • dim_date (763) • dim_time (1.441) • dim_location (266, LocationKey=LocationID)
  • dim_vendor (5) • dim_payment_type (8) • dim_rate_code (8) • dim_passenger_group (7)
  • dds.snap_dim_location (SCD Type 2 strategy='check' với dbt_valid_from / dbt_valid_to)
            │
            ▼
[5. TRANSFORMER: run_dbt_dds_fact]
  • Join stage.yellow_tripdata với 7 Dimensions (COALESCE khóa ngoại về -1)
  • Sinh TripKey = sha256(source_file || '/' || source_row_number) xác định bit-for-bit
  • Tính duration_seconds, duration_minutes, speed_mph, trip_distance_bucket, các cờ KPI
  • Dựng theo thứ tự tệp tháng & bảo toàn động fact_rows == stage_valid_rows
            │
            ▼
[6. TRANSFORMER: run_quality_reconcile_gate]
  • Chạy tự động dbt test (unique, not_null, accepted_values, relationships trên 10 FK)
  • Chạy 26 kiểm tra toàn vẹn DDS (verify_dds_integrity) + đối soát (Fail-fast nếu có vi phạm)
            │
            ▼
[7. TRANSFORMER: run_dbt_olap_cubes]  (7 bảng OLAP + dbt test OLAP + 16 luật đối soát R01–R16)
  • olap.cube_trip_revenue (kèm clean_distance_sum) • olap.cube_pickup_dropoff_time
  • olap.cube_passenger_rate (Weighted Tip/Speed + pickup_borough) • 4 bảng olap.agg_*
  • Kiểm định 98 dbt data tests & 16/16 luật đối soát Stage ↔ DDS ↔ OLAP (sai số <= 0,01 USD)
            │
            ▼
[8. DATA EXPORTER: export_parquet_for_powerbi]
  • Xuất 22 tệp vào data/exports/parquet/ (ZSTD Parquet + Shapely centroids):
    7 Dim + dim_year_month + 3 Cube + 4 Agg + 3 Audit (etl_batch_run, etl_dq_audit_log, etl_dq_rules)
    + 2 AI (ai_executive_summary, ai_daily_forecast_anomaly)
    + taxi_zones_wgs84.geojson + taxi_zones_wgs84.topojson (263 đa giác WGS84)
  • Đóng kết nối con.close() sạch sẽ (tránh lỗi Single-Writer Lock)
```

---

## 2. Cơ chế Xử lý Kỹ thuật Trọng yếu (Chống tràn RAM & Đảm bảo Idempotency)

| Thách thức thực tế | Giải pháp thiết kế trong Pipeline |
| :--- | :--- |
| **89,89 triệu dòng dễ gây OOM nếu dùng Pandas** | Toàn bộ khối `load_stage_trips` không gọi `pd.read_parquet()` hay `.fetchdf()`. Thay vào đó, Python block chỉ mở kết nối DuckDB, cấu hình `SET memory_limit = '4GB'; SET temp_directory = './tmp/duckdb_spill';` rồi để engine C++ vectorized của DuckDB đọc, chuẩn hóa và ghi trực tiếp vào bảng `stage.*`. |
| **Lệch schema 2024 (19 cột) vs 2025 (20 cột)** | Sử dụng `read_parquet(file_path, union_by_name=true, filename=true)` hoặc kiểm tra metadata schema từng file để gán `cbd_congestion_fee_usd = NULL` kèm `source_has_cbd_congestion_fee_column = FALSE` cho năm 2024. |
| **Khóa `TripKey` xác định dù tắt `preserve_insertion_order`** | Sử dụng `read_parquet(file_path, file_row_number=true)` để gán `source_row_number = file_row_number + 1` (vị trí dòng vật lý trong tệp Parquet) thay vì `row_number() OVER ()`, đảm bảo `TripKey` SHA-256 trùng khớp 100% bit-for-bit qua mọi lần nạp lại. |
| **Chạy lại pipeline nhiều lần không trùng dữ liệu** | Bảng `etl.batch_run` kiểm tra cặp `(source_file, source_file_sha256, status='SUCCESS')` trong giao dịch nguyên tử (`BEGIN/COMMIT/ROLLBACK`). Nếu tệp không đổi thì bỏ qua (incremental 0,02s) và không tăng sai watermark `etl.metadata`. |
| **Xung đột khóa tệp DuckDB (Single-Writer Lock)** | Thiết lập tuần tự `load_stage_trips → load_stage_zones_and_boundary` kèm `concurrency_config.block_run_limit = 1`, `run_pipeline_in_one_process: true` và `try ... finally: con.close()`; Power BI đọc 22 tệp xuất tách rời thay vì khóa `.duckdb`. |
| **Đồng bộ môi trường giữa Windows, Mac & Docker** | Ghim cứng phiên bản trong `requirements.txt` (`duckdb==2.0.1`, `dbt-core==1.10.3`, `dbt-duckdb==1.11.1`, `mage-ai==0.9.79`, `pandas==2.3.3`, `shapely==2.2.0`) và tham số hóa `DUCKDB_DATABASE_PATH`, `SCOPE_START_DATE`, `SCOPE_END_DATE` qua `.env` / `docker-compose.yml`. |

---

## 3. Lập lịch & Kích hoạt Tự động (Triggers)

- **Manual / Ad-hoc Trigger (`Run@once`):** Dùng cho giai đoạn phát triển, kiểm thử toàn bộ 24 tháng 2024–2025 và tái lập khi có dữ liệu mới.
- **Schedule Trigger (CRON):** Thiết kế sẵn lịch chạy định kỳ hàng tháng `0 2 5 * *` (02:00 sáng ngày mùng 5 hàng tháng — thời điểm NYC TLC thường công bố tệp tháng mới) để nạp tăng trưởng dựa trên `etl.metadata (lset, cet)`.
- **Cơ chế cảnh báo & khôi phục:** Mọi block đều có hàm `@test` kiểm tra đầu ra (`assert output is not None`) và ghi log thất bại kèm `error_message` vào `etl.batch_run`.
