# Hướng dẫn Mở, Làm mới, Kiểm chứng & Bàn giao Power BI Dashboard (Nhóm 08)

Tài liệu này hướng dẫn sử dụng, làm mới dữ liệu và vận hành trọn gói bộ Dashboard **7 trang / 81 biểu đồ / 96 chỉ số DAX tiếng Việt** (định dạng chuẩn **v4.2 TMDL + v4.0 PBIR**), đáp ứng trọn vẹn **13/13 yêu cầu** (`BR-01..BR-08` + `AR-01..AR-05`) cùng các hạng mục mở rộng Tuần 9–10 (**Mark as Date Table** + Time Intelligence `TOTALYTD`/`SAMEPERIODLASTYEAR`, **Drill-through**, **Trang 6 Giám sát ETL & Audit DQ Severity 1–5**, **Trang 7 Dự báo AI 30 ngày 2026 & Bất thường + Tóm tắt Gemini `LOOKUPVALUE`**).

---

## 1. Kiến trúc Semantic Model (20 bảng · 21 quan hệ · 0 bảng Date rác)

- **Tắt Auto Date/Time (`__PBI_TimeIntelligenceEnabled = 0`):** Loại bỏ hoàn toàn các bảng rác `LocalDateTable_*` và `DateTableTemplate_*`.
- **Bảng lịch chuẩn `dim_date` (`Mark as Date Table`):** Lọc `DateKey >= 20240101 and DateKey <= 20251231` (731 ngày liên tục 2024–2025, loại bỏ sentinel `1900-01-01`), gắn `dataCategory: Time` và khóa `Ngày` (`isKey`), nối `1 -> *` vào `agg_revenue_daily_borough_vendor[Ngày]` với phân cấp 4 tầng `Năm → Quý → Tháng → Ngày`.
- **Conformed Dimensions dùng chung trên 5 trang nghiệp vụ:** `dim_year_month`, `dim_date`, `dim_borough`, `dim_vendor`, `dim_location`, `dim_role` (các biểu đồ tổng hợp cấp rộng hơn như Top 15 tuyến, 24h Toàn NYC, Tỷ trọng thanh toán và Doanh thu ngày ghi rõ phạm vi lọc ngay trên tiêu đề phụ).
- **Nhánh kiểm toán ETL cô lập (`Trang 6`):** 3 bảng `etl_batch_run`, `etl_dq_rules` và `etl_dq_audit_log` nối nội bộ qua 2 quan hệ `1 -> *` và tách biệt hoàn toàn (`0` quan hệ sang Star Schema nghiệp vụ).
- **Nhánh Grounded AI & Dự báo ML cô lập (`Trang 1 & Trang 7`):** 2 bảng `ai_executive_summary` (18 lát cắt Năm × Quận, đọc bằng DAX `LOOKUPVALUE` tránh Many-to-Many) và `ai_daily_forecast_anomaly` (731 ngày lịch sử + 30 ngày dự báo 01/2026 + cờ bất thường) có `0` quan hệ sang Star Schema nghiệp vụ.

---

## 2. Cấu trúc 7 trang Dashboard & Tính năng Tương tác

| Trang | Tên hiển thị trong Power BI | Trực quan & Tính năng chính | Yêu cầu đáp ứng |
|---|---|---|---|
| **Trang 1** | `1. Tổng quan vận hành` | 5 Slicer chuẩn hóa; 5 KPI Card; **Thẻ Nhận định DAX động** (`multiRowCard`); Combo 24 tháng Drill-down `Năm → Quý–Năm → Tháng–Năm`; Donut 4 nhà cung cấp; **Bảng Top 15 tuyến động** (phân biệt `#LocationID` + `DENSE_RANK`); Thanh ngang doanh thu theo quận | `BR-01`, `BR-02`, `BR-06`, `BR-08` |
| **Trang 2** | `2. Bản đồ GIS & Thời gian` | Slicer Năm, Tháng, Quận, **Vai trò (`Đón khách / Trả khách`)**; Thẻ KPI vùng ngoài bản đồ (Mã 264 & 265 tự chuyển Đón/Trả); Bản đồ mật độ 263 khu vực (tâm hình học **Shapely** WGS84); Ma trận `Quận × 12 tháng`; Đường 24 giờ `Ngày thường vs Cuối tuần`; Heatmap `Thứ × 5 khung giờ` | `BR-04`, `BR-08`, `AR-05` |
| **Trang 3** | `3. Thanh toán & Dịch vụ` | 4 Slicer (Năm, Tháng, Quận đón, Biểu giá cước — đồng bộ cả 4 biểu đồ); Cột chồng 100% cơ cấu thanh toán 24 tháng; Ma trận `Nhóm hành khách × 6 mức cự ly`; Combo **Tip gia quyền (Thẻ) & Tốc độ gia quyền (mph)** trên đầy đủ biểu giá; Bảng minh bạch quy mô mẫu + **Cự ly TB sạch (dặm)** | `BR-03`, `BR-05`, `BR-08`, `AR-01` |
| **Trang 4** | `4. Phân tích chuyên sâu` | **Đích Drill-through (`Quận`, `Tháng–Năm`)**; Slicer Năm (`2024/2025`) & Quận đón; Waterfall phân rã `T5 → T6` (mặc định năm đang chọn/mới nhất, không cộng gộp 2 năm); Cột chồng cấu phần USD/chuyến `2024 vs 2025` (`Phí CBD mới`); Bảng 7 cột `MoM & YoY`; **Thẻ Diễn giải định lượng DAX động** | `AR-02`, `AR-03`, `AR-04`, Drill-through |
| **Trang 5** | `5. Doanh thu Ngày & Giờ` | **Đích Drill-through (`Quận`, `Nhà cung cấp`, `Tháng–Năm`)**; 5 Slicer; Combo `dim_date` hiển thị **Số chuyến, Hành khách & Doanh thu theo từng Ngày** (Drill-up `Ngày → Tháng → Quý → Năm`, Tooltip tích hợp Time Intelligence `TOTALYTD`, `SAMEPERIODLASTYEAR` & `YoY % theo ngày`); Cột chồng 24 giờ theo 4 hãng; Bảng tra cứu chi tiết `Quận × Khu vực × Hãng × Giờ` | `BR-01`, `BR-02`, `BR-07`, Drill-through |
| **Trang 6** | `6. Giám sát ETL & Audit DQ` | 3 Slicer (`Năm nguồn`, `Nhánh Reject/Suspect`, `Nhóm R/A/F`); 5 KPI mẻ nạp, tổng dòng đọc thô, tỷ lệ sạch vào DDS, Reject Sev 4–5, Suspect Sev 1–3; Biểu đồ cột ngang theo `Mã quy tắc × Severity 1–5`; Xu hướng cảnh báo theo 24 tệp tháng; Danh mục 10 quy tắc `etl.dq_rules` & Nhật ký `etl.batch_run` | Bonus Audit DQ (Tuần 9–10) |
| **Trang 7** | `7. Dự báo AI & Bất thường` | 2 Slicer (`Phạm vi địa lý` mặc định Toàn NYC, `Giai đoạn Thực tế / Dự báo 2026`); 4 KPI Dự báo Doanh thu & Chuyến 30 ngày 01/2026, Holdout Q4 wMAPE (`6,68%`), Số ngày bất thường (`22`); Đường so sánh Thực tế vs Dự báo ML kèm dải sai số xấp xỉ 90% trong Tooltip; Bảng Ngày bất thường (`IsolationForest` + Z-score) & Kho 18 Tóm tắt AI Gemini | Predictive & GenAI BI |

### Cách trình diễn Drill-through khi bảo vệ
1. Từ **Trang 1** (biểu đồ cột ngang `Doanh thu theo quận`, Donut `Nhà cung cấp`, hoặc biểu đồ `Tháng–Năm`), **nhấn chuột phải** vào một Quận (ví dụ `Manhattan` hoặc `Queens`) hoặc một Nhà cung cấp (`VTS / Curb`) → chọn **Drill through** → **4. Phân tích chuyên sâu** hoặc **5. Doanh thu Ngày & Giờ**.
2. Trang đích tự lọc theo đúng ngữ cảnh vừa chọn (kèm thẻ Diễn giải DAX động tự tính lại trên Trang 4); nhấn nút **Back** (`Ctrl + Click`) để quay lại.

### Tùy chọn nâng cấp Bản đồ Trang 2 sang Shape Map (Polygon 263 vùng)
Pipeline đã xuất sẵn tệp `taxi_zones_wgs84.topojson` (263 đa giác WGS84, ~219 KB) tại cả `data/exports/parquet/taxi_zones_wgs84.topojson` và [../design/taxi_zones_wgs84.topojson](../design/taxi_zones_wgs84.topojson). Nếu muốn trình diễn bản đồ tô màu đa giác (Choropleth) thay vì Bubble Map:
1. Bật `File → Options and settings → Options → Preview features → Shape map visual` → khởi động lại Power BI Desktop.
2. Chọn biểu đồ bản đồ Trang 2 → đổi loại sang **Shape map** → trường **Location** gắn `agg_zone_spatial[Mã khu vực]`, **Color saturation** gắn `[Lượt khu vực (Đón/Trả)]`.
3. Vào **Format visual → Map settings → Map type → Custom map → Add a map type** → chọn tệp `taxi_zones_wgs84.topojson`.

---

## 3. Quy trình Bàn giao & Chạy lại Trọn gói trên Máy Windows / Power BI (Chốt trước 14/12)

Thực hiện đúng theo 5 bước sau trên máy Windows có dữ liệu 24 tệp Parquet gốc (yêu cầu còn trống ít nhất `25 GB` đĩa cho `warehouse.duckdb` + `tmp/duckdb_spill`):

### Bước 1 — Đồng bộ mã nguồn & ghim đúng phiên bản Python/DuckDB (`2.0.1`)
```powershell
git pull origin main
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Xác nhận đúng phiên bản đã ghim:
python -c "import duckdb, dbt.version, shapely; print('duckdb:', duckdb.__version__, 'dbt:', dbt.version.__version__, 'shapely:', shapely.__version__)"
# Kỳ vọng: duckdb: 2.0.1 | dbt: 1.10.3 | shapely: 2.2.0
```
*(Nếu dùng Docker Desktop thay cho `.venv`, chạy `docker compose build --no-cache` để tạo lại image với `duckdb==2.0.1`.)*

### Bước 2 — Chạy Mage.ai UI 2 lần (chứng minh Full Load + Idempotency) & Tạo Schedule CRON
```powershell
# (Tùy chọn nếu muốn tạo mới sạch từ đầu warehouse.duckdb để ghi nhận trọn vẹn 24 tệp + Audit log mới)
Remove-Item -ErrorAction SilentlyContinue data\duckdb\warehouse.duckdb, data\duckdb\warehouse.duckdb.wal
.\scripts\start_mage_local.ps1
```
1. Mở trình duyệt tới `http://localhost:6789` → **Pipelines** → **`nyc_taxi_dw_pipeline`**.
2. Kiểm tra sơ đồ **Tree / DAG 9 bước tuần tự** (`init_duckdb → get_lset_cet → load_stage_trips → load_stage_zones_and_boundary → run_dbt_dds_dims → run_dbt_dds_fact → run_quality_reconcile_gate → run_dbt_olap_cubes → export_parquet_for_powerbi`) → **chụp ảnh #1 (DAG)**.
3. Vào tab **Triggers → + New trigger → Once (`Run@once`)** → bấm **Run@once** lần 1 (nạp toàn bộ 89,89 triệu dòng, tạo 98 `dbt test`, 16 luật đối soát, `snap_dim_location`, `etl.dq_audit_log`, xuất 22 tệp vào `data/exports/parquet/`) → chờ 9/9 block xanh → **chụp ảnh #2 (Run 1 xanh + thời gian chạy)**.
4. Bấm **Run@once** lần 2 ngay sau đó → xác nhận `load_stage_trips` bỏ qua `24/24` tệp nhờ SHA-256 (`files_processed = 0`, `files_skipped_incremental = 24`) → **chụp ảnh #3 (Run 2 Idempotency)**.
5. Tạo thêm 1 Trigger dạng **Schedule** với biểu thức CRON `0 2 5 * *` (02:00 sáng ngày mùng 5 hàng tháng), đặt trạng thái **Active** → **chụp ảnh #4 (Schedule Trigger CRON)**.

### Bước 3 — Cập nhật Bằng chứng Full 89,89M, SCD2 Demo & `dbt docs`
*(Đóng/dừng Mage.ai trước khi chạy CLI nếu đang giữ kết nối DuckDB.)*
```powershell
# 3a. Cập nhật phase3_milestone1_summary.json trên DB mới (nếu vừa chạy qua Mage UI)
.\.venv\Scripts\python.exe etl\python\run_phase3_etl.py

# 3b. Chạy lại OLAP Analytics (cập nhật Weighted Tip %, Median Tip %, Weighted Speed, AR-03 Residual, DQ Audit Summary)
.\.venv\Scripts\python.exe etl\python\run_phase3_olap_analytics.py

# 3c. Chạy kiểm chứng Demo SCD Type 2 (10 dòng micro-batch) — chụp ảnh terminal #5
.\.venv\Scripts\python.exe scripts\demo_scd2_snapshot.py

# 3d. Sinh và mở Data Catalog & Lineage DAG của dbt — chụp ảnh trình duyệt #6
.\.venv\Scripts\python.exe -m dbt.cli.main docs generate --project-dir etl\dbt_taxi --profiles-dir etl\dbt_taxi
.\.venv\Scripts\python.exe -m dbt.cli.main docs serve --project-dir etl\dbt_taxi --profiles-dir etl\dbt_taxi --port 8085
```

### Bước 4 — Làm mới Power BI `.pbip` & Đóng gói lại `.pbix`
1. Mở [NYC_Taxi_BI_Nhom08.pbip](NYC_Taxi_BI_Nhom08.pbip) bằng **Power BI Desktop**.
2. Kiểm tra đường dẫn nguồn: **Home → Transform data → Edit parameters** → chỉnh `ExportFolderPath` trỏ tới đúng đường dẫn `...\NYC-Taxi-BI\data\exports\parquet` trên máy → bấm **OK → Close & Apply**.
3. Bấm **Home → Refresh** (nạp đủ 20 bảng từ 22 tệp Parquet mới xuất).
4. Kiểm tra nhanh 4 chốt kỹ thuật trên Power BI Desktop:
   - **Model view:** Xác nhận 20 bảng, 20 quan hệ, **không có bảng `LocalDateTable_*`**, bảng `dim_date` có biểu tượng lịch (**Mark as Date Table**), 3 bảng `etl_*` và 2 bảng `ai_*` tách cô lập khỏi Star Schema → **chụp ảnh #7 (Model view)**.
   - **Trang 3 (AR-01):** Xác nhận **Tip TB (Thẻ)** gia quyền nằm trong vùng hợp lý (`~15–24%`, không còn outlier `136%`).
   - **Trang 4 & 5 (Drill-through):** Chuột phải vào `Manhattan` trên Trang 1 → **Drill through → 4. Phân tích chuyên sâu** và **5. Doanh thu Ngày & Giờ** → **chụp ảnh #8 (Menu Drill-through)**.
   - **Chụp ảnh đủ 7 trang Dashboard (#9–#15)** (Trang 1 có Tóm tắt AI Gemini `LOOKUPVALUE`, Trang 2 GIS, Trang 3 AR-01 mới, Trang 4 Waterfall + Diễn giải động, Trang 5 Ngày & Giờ + Time Intelligence, Trang 6 Audit DQ Severity 1–5, Trang 7 Dự báo 30 ngày 2026 & Bất thường).
5. Bấm **File → Save** (lưu `.pbip`), sau đó **File → Save As** → chọn định dạng **`.pbix`** lưu đè lên [NYC_Taxi_BI_Nhom08.pbix](NYC_Taxi_BI_Nhom08.pbix).

### Bước 5 — Commit & Push cập nhật để nhóm ghép Báo cáo Phase 3
```powershell
git add dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix docs/reports/phase-03-final/evidence/
git commit -m "chore(phase3): refresh full 89.89M evidence, Mage UI run & 6-page PBIX"
git push origin main
```

---

## 4. Số liệu Đối soát Chuẩn (Không lọc · 24 tháng 2024–2025)

| Chỉ tiêu | Giá trị đối soát (DuckDB = Power BI) |
|---|---|
| Tổng dòng đọc thô (`24` tệp Parquet) | `89,892,322` |
| Dòng cách ly cứng (`Reject Sev 4–5` → `stage.quarantine_tripdata`) | `3,874` (`0.0043%`) |
| Tổng số chuyến hợp lệ (`dds.Fact_Taxi_Trip`) | `89,888,448` (`89.89M`) |
| Tổng doanh thu thực (Net `total_amount_usd`) | `$2,456,825,580.10` (`$2.46bn`, sai số đối soát `<= $0.01`, thực đo `$0.0040`) |
| Tổng phí vùng CBD 2025 (`cbd_congestion_fee_usd`) | `$25,795,767.25` |
| Tổng hành khách ghi nhận | `97,533,859` (`97.53M`) |
| Doanh thu bình quân mỗi chuyến (RPT) | `$27.33` |
| Tỷ lệ khuyết hành khách | `17.47%` |
| Lượt đón ngoài bản đồ (Mã 264 & 265) | `249,001` (`249K`) |

Danh mục 96 công thức DAX đồng bộ nằm tại [../dax/nyc_taxi_measures.dax](../dax/nyc_taxi_measures.dax), hướng dẫn chạy 3 gói AI tại [../../ai/README.md](../../ai/README.md), theme chuẩn hóa tại [NYC_Taxi_Executive_Theme.json](NYC_Taxi_BI_Nhom08.Report/StaticResources/RegisteredResources/NYC_Taxi_Executive_Theme.json).
