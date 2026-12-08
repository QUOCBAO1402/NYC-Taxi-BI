# NYC-Taxi-BI

Đồ án môn **CSC12107 – Information Systems for Business Intelligence**, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM (**Nhóm 08**). Hệ thống Business Intelligence hoàn chỉnh phân tích dữ liệu **NYC Yellow Taxi giai đoạn 2024–2025** (**89.892.322 bản ghi**, 24 tệp tháng Parquet, 265 vùng tra cứu và 263 vùng đa giác GIS) theo kiến trúc **DuckDB + dbt + Mage.ai + OLAP Cube + Power BI Desktop**.

## Thành viên Nhóm 08

| STT | MSSV | Họ và tên |
|---|---|---|
| 1 | 22127107 | Nguyễn Thế Hiển |
| 2 | 23127182 | Nguyễn Trường Duy |
| 3 | 23127192 | Nguyễn Văn Hộp |
| 4 | 22127328 | Nguyễn Quốc Bảo |

---

## Tổng quan kết quả 3 giai đoạn

### Giai đoạn 1 — Khảo sát & Đánh giá chất lượng dữ liệu nguồn
- [Báo cáo Word giai đoạn 1](docs/reports/phase-01-profiling/BaoCao_GiaiDoan1_Nhom08.docx)
- [Bằng chứng thống kê & kiểm tra](docs/reports/phase-01-profiling/evidence/) | [Hướng dẫn chạy lại khảo sát](docs/reports/phase-01-profiling/REPRODUCING.md)
- [Từ điển dữ liệu](metadata/data-dictionary/) | [Quy tắc đánh giá chất lượng](metadata/data-quality/PHASE1_RULES.md)

Khảo sát toàn bộ **89.892.322 bản ghi** trên 30 tệp nguồn gốc (`44/44` kiểm tra đối soát PASS, giữ nguyên SHA-256). Các phát hiện trọng tâm: 2025 bổ sung cột `cbd_congestion_fee`; tỷ lệ thiếu số hành khách tăng từ `9,94%` lên `23,83%` gắn với `payment_type = 0` (`Flex Fare`); phát hiện `3.874` bản ghi lỗi thời gian/phạm vi/trùng lặp để cách ly ở ETL; mã vùng `264–265` không có hình học đa giác.

### Giai đoạn 2 — Phân tích yêu cầu & Thiết kế DDS + OLAP
- [Báo cáo Word giai đoạn 2](docs/reports/phase-02-dds-design/Nhom08_22127107_23127182_23127192_22127328.docx)
- [Kiến trúc 3 tầng DuckDB + dbt + Mage.ai + OLAP](docs/architecture/THREE_TIER_ARCHITECTURE.md)
- [Phân tích 13 yêu cầu nghiệp vụ](docs/design/BUSINESS_REQUIREMENTS.md) | [Đặc tả DDS Star Schema & OLAP Cube](docs/design/DDS_STAR_SCHEMA_DESIGN.md)
- [Thiết kế luồng ETL](docs/design/ETL_WORKFLOW_DESIGN.md) | [Thiết kế giao diện Dashboard](dashboards/design/DASHBOARD_UI_DESIGN.md)
- [DDL DuckDB](sql/) | [Truy vấn 5 phép toán OLAP](olap/) | [Kịch bản kiểm chứng Giai đoạn 2](tests/data-quality/verify_phase2_duckdb.py)

### Giai đoạn 3 — Triển khai ETL, Kho dữ liệu, OLAP & Power BI Dashboard
- **ETL & Data Warehouse (DuckDB + dbt-duckdb + Mage.ai):**
  - Dự án dbt ([etl/dbt_taxi/](etl/dbt_taxi/)): `7` bảng Dimension (`Dim_Date`, `Dim_Time`, `Dim_Location`, `Dim_Vendor`, `Dim_PaymentType`, `Dim_RateCode`, `Dim_PassengerGroup`), `1` bảng Fact (`Fact_Taxi_Trip` — **89.888.448 dòng hợp lệ**, cách ly **3.874 dòng lỗi** vào `stage.quarantine_tripdata`) và `7` mô hình OLAP Cube / Aggregate (`olap.*`).
  - Pipeline Mage.ai 9 bước ([etl/mage_taxi/](etl/mage_taxi/)): điều phối nạp tăng dần theo Metadata `LSET/CET` & SHA-256, chạy dbt DDS/OLAP, cổng kiểm định chất lượng và xuất `16` tệp Parquet ZSTD + GeoJSON WGS84 cho Power BI.
  - Kiểm định toàn phần: **`71/71` `dbt test` PASS**, **`16/16` kiểm tra toàn vẹn DDS (`0` vi phạm)**, **`8/8` đối soát doanh thu Stage ↔ DDS ↔ OLAP khớp tuyệt đối** trên tổng **`$2.456.825.580,10`** (trong đó `cbd_congestion_fee = $25.795.767,25`, sai số `0,00 USD`).
- **OLAP & Phân tích định lượng 13 yêu cầu (8 Cơ bản + 5 Nâng cao):**
  - Kịch bản thực thi 9 truy vấn OLAP (`Roll-up`, `Drill-down`, `Slice`, `Dice`, `Pivot`) và phân tích định lượng: [etl/python/run_phase3_olap_analytics.py](etl/python/run_phase3_olap_analytics.py).
  - Kết quả & tổng hợp phát hiện: [PHASE3_ANALYTICS_INSIGHTS.md](docs/reports/phase-03-final/evidence/PHASE3_ANALYTICS_INSIGHTS.md), [phase3_milestone1_summary.json](docs/reports/phase-03-final/evidence/phase3_milestone1_summary.json), [olap_operations_results.json](docs/reports/phase-03-final/evidence/olap_operations_results.json) và [olap_csv/](docs/reports/phase-03-final/evidence/olap_csv/).
- **Power BI Executive Dashboard (5 trang, 49 biểu đồ, 51 chỉ số DAX tiếng Việt):**
  - Tệp mở trực tiếp (có sẵn dữ liệu): [NYC_Taxi_BI_Nhom08.pbix](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix)
  - Dự án mã nguồn Power BI (PBIP / PBIR / TMDL): [NYC_Taxi_BI_Nhom08.pbip](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip)
  - Bộ công thức DAX tham chiếu: [nyc_taxi_measures.dax](dashboards/dax/nyc_taxi_measures.dax) | Hướng dẫn mở & làm mới: [POWERBI_BUILD_GUIDE.md](dashboards/powerbi/POWERBI_BUILD_GUIDE.md)
  - Bao phủ trọn vẹn **13/13 yêu cầu** qua 5 trang:
    1. **Tổng quan vận hành** (`BR-01`, `BR-02`, `BR-06`, `BR-08`)
    2. **Bản đồ GIS & Thời gian** (`BR-04`, `BR-08`, `AR-05`)
    3. **Thanh toán & Dịch vụ** (`BR-03`, `BR-05`, `BR-08`, `AR-01`)
    4. **Phân tích chuyên sâu** — Waterfall `T5→T6`, Cấu phần RPT & Phí CBD 2025, Bảng 7 cột `MoM & YoY` (`AR-02`, `AR-03`, `AR-04`)
    5. **Doanh thu Ngày & Giờ** — Tra cứu chi tiết theo Ngày, 24 Giờ, Khu vực & Nhà cung cấp (`BR-02`, `BR-07`)

---

## Dữ liệu nguồn

| Nguồn | Vị trí cục bộ (không đẩy lên Git) | Phạm vi |
|---|---|---|
| Yellow Taxi Trip Records | `data/Yellow Taxi Trip Record Data/` | 12 tháng năm 2024 và 12 tháng năm 2025 |
| Taxi Zones Lookup | `data/Taxi Zones Lookup/taxi+_zone_lookup.csv` | 265 mã vùng |
| Taxi Zones Boundary | `data/Taxi Zones Boundary/taxi_zones/` | 263 vùng đa giác (SHP/SHX/DBF/PRJ/CPG) |

Dữ liệu công bố bởi [NYC Taxi and Limousine Commission (TLC)](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). Danh mục tệp và mã kiểm tra SHA-256 lưu tại [source_manifest.csv](metadata/data-dictionary/source_manifest.csv).

---

## Tổ chức dự án

| Thư mục / Tệp | Nội dung |
|---|---|
| `etl/dbt_taxi/` | Dự án dbt-duckdb (7 Dimension, 1 Fact, 7 OLAP Cube/Aggregate, 71 kiểm thử) |
| `etl/mage_taxi/` | Dự án Mage.ai với DAG 9 bước (`nyc_taxi_dw_pipeline`) và cấu hình Metadata |
| `etl/python/` | Script chạy trọn gói ETL (`run_phase3_etl.py`), OLAP (`run_phase3_olap_analytics.py`) và profiling GĐ 1 |
| `dashboards/powerbi/` | Dashboard hoàn chỉnh (`NYC_Taxi_BI_Nhom08.pbix` & `.pbip`), theme `NYC_Taxi_Executive_Theme.json` |
| `dashboards/dax/` | Danh mục công thức DAX chuẩn hóa |
| `dashboards/design/` | Đặc tả thiết kế giao diện Dashboard (Wireframe) |
| `sql/`, `olap/` | DDL kho dữ liệu DuckDB và kịch bản 5 phép toán OLAP |
| `docs/` | Đề cương, tài liệu seminar, kiến trúc, thiết kế, báo cáo & bằng chứng kiểm chứng |
| `metadata/` | Từ điển dữ liệu, bảng đối chiếu schema và quy tắc chất lượng |
| `tests/` | Kiểm thử chất lượng và đối soát dữ liệu |
| `scripts/` | Tiện ích khởi chạy Mage.ai (`start_mage_local.ps1`), sinh dự án `.pbip` (`build_powerbi_project.py`) |
| `docker/`, `docker-compose.yml` | Cấu hình đóng gói môi trường Python 3.11 + DuckDB + dbt + Mage.ai |

---

## Hướng dẫn cài đặt và chạy lại

### 1. Chuẩn bị môi trường (Python 3.11)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item config\.env.example .env
```
*(Hoặc khởi chạy qua Docker bằng `docker compose up --build`.)*

### 2. Chạy toàn bộ pipeline ETL (89,89 triệu dòng → DuckDB → 71 dbt tests → Export Parquet)
```powershell
.\.venv\Scripts\python.exe etl\python\run_phase3_etl.py
```

### 3. Mở giao diện điều phối Mage.ai (tùy chọn)
```powershell
.\scripts\start_mage_local.ps1
# Truy cập http://localhost:6789 → Pipelines → nyc_taxi_dw_pipeline
```

### 4. Chạy 9 truy vấn OLAP & phân tích 13 yêu cầu
```powershell
.\.venv\Scripts\python.exe etl\python\run_phase3_olap_analytics.py
```

### 5. Mở Dashboard trên Power BI Desktop
- **Xem ngay (không cần chạy lại ETL):** Mở trực tiếp [dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix) bằng Power BI Desktop.
- **Chỉnh sửa hoặc làm mới từ Parquet cục bộ:** Mở [dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip) → bấm **Refresh**.
- *(Lưu ý cho Bản đồ Trang 2: bật `File → Options and settings → Options → Global → Security → Use Map and Filled Map visuals` nếu Power BI Desktop đang tắt tính năng bản đồ mặc định.)*

Dữ liệu nguồn dung lượng lớn, kho `warehouse.duckdb`, thư mục tạm `tmp/`, môi trường ảo `.venv/` và cấu hình cục bộ `.env` được loại trừ khỏi Git qua [.gitignore](.gitignore).
