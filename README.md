# NYC-Taxi-BI

Đồ án môn **CSC12107 – Information Systems for Business Intelligence**, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM (**Nhóm 08**). Hệ thống Business Intelligence hoàn chỉnh phân tích dữ liệu **NYC Yellow Taxi giai đoạn 2024–2025** (**89.892.322 bản ghi**, 24 tệp tháng Parquet, 265 vùng tra cứu và 263 vùng đa giác GIS) theo kiến trúc **DuckDB + dbt + Mage.ai + OLAP Cube + Power BI Desktop**.

## Thành viên Nhóm 08

| STT | MSSV | Họ và tên |
|---|---|---|
| 1 | 22127107 | Nguyễn Thế Hiển |
| 2 | 23127182 | Nguyễn Trường Duy |
| 3 | 23127192 | Nguyễn Văn Hộp |
| 4 | 23127328 | Nguyễn Quốc Bảo |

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
- **ETL & Data Warehouse (DuckDB `2.0.1` + `dbt-core 1.10.3` / `dbt-duckdb 1.11.1` + `Mage.ai 0.9.79`):**
  - Dự án dbt ([etl/dbt_taxi/](etl/dbt_taxi/)): `7` bảng Dimension (`Dim_Date`, `Dim_Time`, `Dim_Location`, `Dim_Vendor`, `Dim_PaymentType`, `Dim_RateCode`, `Dim_PassengerGroup`), `1` bảng Fact (`Fact_Taxi_Trip` — **89.888.448 dòng hợp lệ**, khóa `TripKey` xác định qua `file_row_number=true`, cách ly **3.874 dòng lỗi** vào `stage.quarantine_tripdata`), `1` snapshot SCD Type 2 (`dds.snap_dim_location`) và `7` mô hình OLAP Cube / Aggregate (`olap.*` với công thức **Weighted Tip %**, **Weighted Speed**, **Clean Distance** không nhiễu GPS).
  - Hệ thống kiểm toán DQ động & đa mức (`etl` schema): `etl.metadata` (`LSET/CET`), `etl.batch_run` (`stage_name`, `lset`, `cet`, `SHA-256`), `etl.dq_rules` (`10` quy tắc động nhóm `R/A/F`, mức độ `Severity 1–5`) và `etl.dq_audit_log` (tách 2 nhánh **Reject Sev 4–5** và **Suspect Sev 1–3**).
  - Pipeline Mage.ai 9 bước tuần tự ([etl/mage_taxi/](etl/mage_taxi/)): tránh xung đột Single-Writer Lock, nạp tăng dần idempotent theo SHA-256 & `LSET/CET`, xử lý hình học GIS bằng `pyshp + pyproj + shapely` (tâm hình học chính xác + xuất cả `GeoJSON` & `TopoJSON`), cổng kiểm định chất lượng và xuất `22` tệp cho Power BI (gồm 2 tệp AI cô lập).
  - **Báo cáo Tổng kết Đồ án (Word chính thức):** [Nhom08_22127107_23127182_23127192_23127328.docx](docs/reports/phase-03-final/Nhom08_22127107_23127182_23127192_23127328.docx)
  - Kiểm định toàn phần: **`98` `dbt test` PASS** (bao phủ cả 7 bảng OLAP), **`26/26` kiểm tra toàn vẹn DDS (`0` vi phạm)**, **`16/16` đối soát Stage ↔ DDS ↔ OLAP (`R01–R16`, gồm riêng `R15` Pickup và `R16` Dropoff lệch `0`) khớp trong ngưỡng `<= 0,01 USD`** (lệch tiền tối đa `0,0040 USD` ở lần chạy gần nhất, thay đổi nhẹ theo thứ tự cộng số thực, trên tổng **`$2.456.825.580,10`**, trong đó `cbd_congestion_fee = $25.795.767,25`), **`9/9` kiểm thử hồi quy (`tests/phase3_regression.py`) PASS**, `dbt snapshot` SCD2 và `dbt docs generate` (Data Catalog + Lineage DAG).
- **Grounded Generative & Predictive AI Layer ([ai/](ai/) — 3 gói mở rộng):**
  - **Gói 1 — In-Dashboard AI Executive Summary ([generate_executive_summaries.py](ai/generate_executive_summaries.py)):** Sinh 18/18 bản tóm tắt tiếng Việt có grounding theo `Năm × Quận` bằng Gemini (`gemini-3.5-flash-lite` + chế độ `--offline`), xuất `ai_executive_summary.parquet` đọc qua DAX `LOOKUPVALUE` trên Trang 1 & Trang 7 Power BI.
  - **Gói 2 — Streamlit AI Copilot ([app.py](ai/app.py)):** Web app 4 tab (KPI Q&A chống ảo giác, Chẩn đoán AR-01/02/03, Trợ lý Kiểm toán Audit DQ `Severity 1–5`, Dự báo & Bất thường) chạy bằng DuckDB `:memory:` (0 khóa `warehouse.duckdb`), tích hợp phòng thủ Prompt Injection và JSON Audit Trail.
  - **Gói 3 — Predictive BI ([forecast_and_anomaly.py](ai/forecast_and_anomaly.py)):** Mô hình Ridge mùa vụ + lag AR & IsolationForest trên chuỗi 731 ngày (`holdout Q4/2025`: **Revenue wMAPE `6,68%`**, **Trips wMAPE `5,09%`**), dự báo 30 ngày đầu 2026 (`$97,00M` / `3,97M` chuyến) và phát hiện **22 ngày bất thường** (chỉ gắn nhãn ngày lễ/cuối năm khi trùng lịch; các ngày khác ghi chưa xác định nguyên nhân).
- **OLAP & Phân tích định lượng 13 yêu cầu (8 Cơ bản + 5 Nâng cao):**
  - Kịch bản thực thi 9 truy vấn OLAP (`Roll-up`, `Drill-down`, `Slice`, `Dice`, `Pivot`) và phân tích định lượng (gồm **Weighted Tip %**, **Median Tip %**, **Weighted Speed**, **AR-03 Residual** & **DQ Audit Summary**): [etl/python/run_phase3_olap_analytics.py](etl/python/run_phase3_olap_analytics.py).
  - Kết quả & tổng hợp phát hiện: [PHASE3_ANALYTICS_INSIGHTS.md](docs/reports/phase-03-final/evidence/PHASE3_ANALYTICS_INSIGHTS.md), [phase3_milestone1_summary.json](docs/reports/phase-03-final/evidence/phase3_milestone1_summary.json), [olap_operations_results.json](docs/reports/phase-03-final/evidence/olap_operations_results.json) và [olap_csv/](docs/reports/phase-03-final/evidence/olap_csv/).
- **Power BI Executive Dashboard (7 trang, 81 biểu đồ, 96 chỉ số DAX tiếng Việt · v4.2 TMDL + v4.0 PBIR):**
  - Tệp mở trực tiếp (bản đóng gói `.pbix` đã nhúng dữ liệu mới nhất): [NYC_Taxi_BI_Nhom08.pbix](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix)
  - Dự án mã nguồn Power BI (PBIP / PBIR / TMDL — 20 bảng, 21 quan hệ, `dim_date` bật **Mark as Date Table** + Time Intelligence `TOTALYTD` / `SAMEPERIODLASTYEAR`, tắt **Auto Date/Time** với `0` bảng `LocalDateTable_*`, có **Drill-through** Trang 4 & 5 và khung tóm tắt động đáy cả 7 trang): [NYC_Taxi_BI_Nhom08.pbip](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip)
  - Bộ công thức DAX tham chiếu (đồng bộ 100% 96/96 chỉ số với `_Measures.tmdl`): [nyc_taxi_measures.dax](dashboards/dax/nyc_taxi_measures.dax) | Hướng dẫn mở, làm mới & bàn giao Windows: [POWERBI_BUILD_GUIDE.md](dashboards/powerbi/POWERBI_BUILD_GUIDE.md)
  - Tệp ranh giới TopoJSON sẵn sàng cho Shape Map (263 đa giác WGS84, 219 KB): [taxi_zones_wgs84.topojson](dashboards/design/taxi_zones_wgs84.topojson)
  - Bao phủ trọn vẹn **13/13 yêu cầu + Audit DQ + Predictive/GenAI** qua 7 trang:
    1. **Tổng quan vận hành** — 5 Slicer chuẩn hóa, 5 KPI, **Tóm tắt AI Gemini (`LOOKUPVALUE` + DAX fallback)**, Drill-down 24 tháng, Donut 4 hãng, Top 15 tuyến đường (`#LocationID` + `DENSE_RANK`) (`BR-01`, `BR-02`, `BR-06`, `BR-08`)
    2. **Bản đồ GIS & Thời gian** — Bản đồ 263 khu vực (tâm Shapely, chuyển động Đón/Trả theo Slicer `Vai trò`), KPI 264/265, Ma trận `Quận × 12 tháng`, Đường 24h & Heatmap Thứ × Khung giờ (`BR-04`, `BR-08`, `AR-05`)
    3. **Thanh toán & Dịch vụ** — 100% Thanh toán 24 tháng, Ma trận Khách × Cự ly lọc đồng bộ theo Quận, Combo **Weighted Tip % & Weighted Speed** trên đủ biểu giá + Cự ly sạch (`BR-03`, `BR-05`, `BR-08`, `AR-01`)
    4. **Phân tích chuyên sâu (Drill-through)** — Waterfall `T5→T6`, Cấu phần RPT & Phí CBD 2025, Bảng 7 cột `MoM & YoY`, Khung Diễn giải DAX động (`AR-02`, `AR-03`, `AR-04`)
    5. **Doanh thu Ngày & Giờ (Drill-through)** — Combo `dim_date` Drill-up `Ngày → Tháng → Quý → Năm` (Số chuyến, Hành khách, Doanh thu + Tooltip `TOTALYTD`/`SAMEPERIODLASTYEAR`), 24 Giờ theo Hãng & Bảng tra cứu chi tiết (`BR-01`, `BR-02`, `BR-07`)
    6. **Giám sát ETL & Audit DQ (Cô lập)** — 5 KPI mẻ nạp & tỷ lệ sạch, Biểu đồ phát hiện theo `Severity 1–5` (Reject vs Suspect), Xu hướng cảnh báo theo tệp tháng, Danh mục 10 quy tắc `etl.dq_rules` & Nhật ký `etl.batch_run`
    7. **Dự báo AI & Bất thường (Cô lập)** — 4 KPI Dự báo 30 ngày đầu 2026 & Q4 MAPE, Biểu đồ Thực tế vs Dự báo ML (dải sai số xấp xỉ 90%), Bảng 22 Ngày Bất thường (`IsolationForest` + Z-score) & Kho 18 Tóm tắt AI Gemini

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
| `etl/dbt_taxi/` | Dự án dbt-duckdb (7 Dimension, 1 Fact, 1 SCD2 Snapshot, 7 OLAP Cube/Aggregate, 98 data tests) |
| `etl/mage_taxi/` | Dự án Mage.ai với DAG 9 bước tuần tự (`nyc_taxi_dw_pipeline`), `etl.dq_rules` & `etl.dq_audit_log` |
| `etl/python/` | Script chạy trọn gói ETL (`run_phase3_etl.py`), OLAP (`run_phase3_olap_analytics.py`) và profiling GĐ 1 |
| `ai/` | 3 gói AI có grounding (`data_bridge.py`, `generate_executive_summaries.py`, `forecast_and_anomaly.py`, Streamlit `app.py`) & `ai/artifacts/` |
| `dashboards/powerbi/` | Dashboard 7 trang hoàn chỉnh (`NYC_Taxi_BI_Nhom08.pbip` v4.2/v4.0 & `.pbix`), theme `NYC_Taxi_Executive_Theme.json` |
| `dashboards/dax/` | Danh mục 96 công thức DAX chuẩn hóa (đồng bộ 1-1 với `_Measures.tmdl`) |
| `dashboards/design/` | Đặc tả giao diện Dashboard và tệp ranh giới `taxi_zones_wgs84.topojson` (263 đa giác) |
| `sql/`, `olap/` | DDL kho dữ liệu DuckDB (gồm Audit DQ Severity 1–5) và kịch bản 5 phép toán OLAP |
| `docs/` | Đề cương, tài liệu seminar, kiến trúc, thiết kế, báo cáo & bằng chứng kiểm chứng |
| `metadata/` | Từ điển dữ liệu, bảng đối chiếu schema và quy tắc chất lượng |
| `tests/` | Kiểm thử chất lượng (26 toàn vẹn DDS + 16 đối soát Stage ↔ DDS ↔ OLAP + 9 kiểm thử hồi quy) |
| `scripts/` | Khởi chạy Mage.ai (`start_mage_local.ps1`), sinh `.pbip` (`build_powerbi_project.py`), demo SCD2 (`demo_scd2_snapshot.py`) |
| `docker/`, `docker-compose.yml` | Đóng gói đồng bộ Python 3.11 + `duckdb==2.0.1` + `dbt-core==1.10.3` + `mage-ai==0.9.79` |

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

### 2. Chạy toàn bộ pipeline ETL (89,89 triệu dòng → DuckDB 2.0.1 → 98 dbt tests → 22 tệp Export)
```powershell
.\.venv\Scripts\python.exe etl\python\run_phase3_etl.py
```

### 3. Mở giao diện điều phối Mage.ai (bắt buộc chạy 2 lần `Run@once` + lập lịch CRON `0 2 5 * *` để lấy minh chứng UI)
```powershell
.\scripts\start_mage_local.ps1
# Truy cập http://localhost:6789 → Pipelines → nyc_taxi_dw_pipeline
```

### 4. Chạy 9 truy vấn OLAP, sinh Data Catalog (`dbt docs`) & Demo SCD Type 2
```powershell
.\.venv\Scripts\python.exe etl\python\run_phase3_olap_analytics.py
.\.venv\Scripts\python.exe scripts\demo_scd2_snapshot.py
.\.venv\Scripts\python.exe -m dbt.cli.main docs generate --project-dir etl\dbt_taxi --profiles-dir etl\dbt_taxi
.\.venv\Scripts\python.exe -m dbt.cli.main docs serve --project-dir etl\dbt_taxi --profiles-dir etl\dbt_taxi --port 8085
```

### 5. Chạy 3 gói AI (Tóm tắt Gemini, Dự báo ML & Streamlit AI Copilot)
```powershell
.\.venv\Scripts\python.exe ai\generate_executive_summaries.py --offline   # bỏ --offline nếu đã đặt GEMINI_API_KEY trong .env
.\.venv\Scripts\python.exe ai\forecast_and_anomaly.py
.\.venv\Scripts\streamlit.exe run ai\app.py
```

### 6. Mở Dashboard 7 trang trên Power BI Desktop
- **Làm mới từ 22 tệp Parquet mới xuất & lưu lại `.pbix`:** Mở [dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip) → chỉnh tham số `ExportFolderPath` trỏ tới `data\exports\parquet` → bấm **Refresh** → **File → Save As** đè lên [dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix).
- **Xem nhanh bản đã nhúng dữ liệu:** Mở trực tiếp [dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix](dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix) bằng Power BI Desktop.
- *(Xem chi tiết quy trình bàn giao Windows & danh mục ảnh chụp cần thu thập tại [POWERBI_BUILD_GUIDE.md](dashboards/powerbi/POWERBI_BUILD_GUIDE.md).)*

Dữ liệu nguồn dung lượng lớn, kho `warehouse.duckdb`, thư mục tạm `tmp/`, môi trường ảo `.venv/` và cấu hình cục bộ `.env` được loại trừ khỏi Git qua [.gitignore](.gitignore).
