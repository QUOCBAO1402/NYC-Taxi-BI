# Thiết kế Giao diện Dashboard Power BI (Dashboard UI Wireframe & Spec)

Tài liệu này đáp ứng yêu cầu *"Design dashboard user interfaces"* (trang 2 đề bài **CSC12107**), mô tả chi tiết cấu trúc kết nối nguồn dữ liệu `.parquet` từ tầng `dds` / `olap` / `etl` và bố cục **6 trang báo cáo tương tác** (5 trang nghiệp vụ + 1 trang Giám sát ETL & Audit DQ cô lập) trên Power BI Desktop (định dạng chuẩn **v4.2 TMDL + v4.0 PBIR**).

---

## 1. Kiến trúc Kết nối & Mô hình Ngữ nghĩa (Power BI Semantic Model)

- **Nguồn dữ liệu:** Kết nối trực tiếp vào thư mục `data/exports/parquet/` (tham số `ExportFolderPath`) gồm **22 tệp xuất** (20 Parquet ZSTD + `taxi_zones_wgs84.geojson` + `taxi_zones_wgs84.topojson`):
  - **Conformed Dimensions (6 bảng trong Semantic Model):** `dim_year_month` (24 tháng 2024–2025), `dim_date` (lọc `DateKey 20240101..20251231`, loại sentinel `1900-01-01`, bật **Mark as Date Table**, tắt Auto Date/Time → `0` bảng `LocalDateTable_*`), `dim_borough`, `dim_vendor`, `dim_location` (tâm hình học Shapely WGS84), `dim_role` (`Đón khách / Trả khách`).
  - **Các bảng tổng hợp & OLAP Cube (7 bảng):** `cube_trip_revenue`, `cube_pickup_dropoff_time`, `cube_passenger_rate`, `agg_revenue_location_vendor_hourly`, `agg_revenue_daily_borough_vendor`, `agg_routes_monthly` (phân biệt `#LocationID`), `agg_zone_spatial`.
  - **Nhánh Kiểm toán ETL cô lập (3 bảng cho Trang 6, `0` quan hệ sang Star Schema nghiệp vụ):** `etl_batch_run`, `etl_dq_rules` (10 quy tắc động nhóm R/A/F), `etl_dq_audit_log` (Reject Sev 4–5 & Suspect Sev 1–3).
  - **Tệp bản đồ hình học:** `taxi_zones_wgs84.geojson` và `taxi_zones_wgs84.topojson` (263 đa giác chuẩn `EPSG:4326`) sẵn sàng cho Bubble Map tâm Shapely hoặc Shape Map Choropleth.
- **Bộ lọc đồng bộ & Drill-through:** Toàn bộ Slicer dùng Conformed Dimensions (`dim_year_month`, `dim_borough`, `dim_vendor`, `dim_role`) nên lọc chéo 100% biểu đồ trên trang; hỗ trợ **Drill-through** trực tiếp từ Trang 1 sang **Trang 4** (`Quận`, `Tháng–Năm`) và **Trang 5** (`Quận`, `Nhà cung cấp`, `Tháng–Năm`).

---

## 2. Bố cục Wireframe 6 Trang Dashboard

### Trang 1: Tổng quan Điều hành & Hiệu suất Vận chuyển (Executive Overview)
*Phục vụ: **BR-01, BR-02, BR-06 (Basic 1, 2, 6, 8)** & **AR-04 (Advanced 4 – MoM/YoY)***

```text
+---------------------------------------------------------------------------------------------------+
| [NYC YELLOW TAXI BI 2024-2025]   Slicers: [Year v] [Month v] [Borough v] [Vendor v] [Payment v]   |
+---------------------+---------------------+---------------------+---------------------+-----------+
| KPI CARD 1          | KPI CARD 2          | KPI CARD 3          | KPI CARD 4          | KPI CARD5 |
| Tổng Số Chuyến      | Tổng Doanh Thu ($)  | Hành Khách Ghi Nhận | Doanh Thu TB/Chuyến | % Thiếu   |
| + MoM% / YoY%       | + MoM% / YoY%       | (Không gồm NULL)    | (USD / trip)        | Khách     |
+---------------------+---------------------+---------------------+---------------------+-----------+
| BIỂU ĐỒ KẾT HỢP (Combo Line & Column Chart)                     | BIỂU ĐỒ CỘT NGANG / DONUT      |
| Xu hướng Số chuyến & Tổng doanh thu theo Ngày -> Tháng -> Năm   | Thị phần Doanh thu & Số chuyến |
| (Hỗ trợ Drill-down trực tiếp Năm > Quý > Tháng > Ngày)          | theo 4 Vendor (CMT, Curb/VTS,  |
|                                                                 | Myle, Helix)                   |
+-----------------------------------------------------------------+---------------------------------+
| BẢNG XẾP HẠNG: TOP N TUYẾN ĐƯỜNG PHỔ BIẾN NHẤT (Basic 7)        | BIỂU ĐỒ CỘT XẾP CHỒNG          |
| Tham số N (5/10/20) | Pickup Zone -> Dropoff Zone | Chuyến | $  | Cơ cấu Doanh thu theo Borough  |
| Xếp hạng DENSE_RANK(), có thanh data bar so sánh khối lượng     | (Manhattan, Queens, Brooklyn...)|
+-----------------------------------------------------------------+---------------------------------+
```

### Trang 2: Bản đồ Không gian GIS & Hiệu suất theo Thời gian (Spatial & Temporal Performance)
*Phục vụ: **BR-04 (Basic 4)** & **AR-05a, AR-05b (Advanced 5a, 5b)***

```text
+---------------------------------------------------------------------------------------------------+
| Slicers: [Year v] [Month v] [Vai trò: (o) Pickup  ( ) Dropoff] [Borough v]   [Card: Zone 264/265] |
+---------------------------------------------+-----------------------------------------------------+
| BẢN ĐỒ KHÔNG GIAN GIS (Advanced 5a)         | MA TRẬN DOANH THU: BOROUGH x THÁNG (Advanced 5b)    |
| 263 Polygon NYC Taxi Zones (EPSG:4326)      | Hàng: Manhattan, Queens, Brooklyn, Bronx,           |
| Màu sắc đậm/nhạt theo mật độ Pickup/Dropoff |       Staten Island, EWR, Unknown/N/A               |
| Tooltip: Zone, Borough, Chuyến, Doanh thu   | Cột: Tháng 1 -> Tháng 12 + Tổng (Conditional Color) |
+---------------------------------------------+-----------------------------------------------------+
| BIỂU ĐỒ ĐƯỜNG XU HƯỚNG 24 GIỜ (Advanced 5b & Basic 4)           | BIỂU ĐỒ NHIỆT (Heatmap Matrix) |
| Trục X: Giờ 00 -> 23 | 2 đường: Ngày thường vs Cuối tuần        | Lượt đón & trả theo            |
| Chỉ tiêu chuyển đổi: Lượt đón, Lượt trả, Doanh thu TB/chuyến    | Thứ trong tuần x Khung giờ     |
+-----------------------------------------------------------------+---------------------------------+
```

### Trang 3: Phân tích Hành vi Thanh toán, Nhóm Hành khách & Chất lượng Dịch vụ
*Phục vụ: **BR-03, BR-05 (Basic 3, 5)** & **AR-01 (Advanced 1 – % Tip & Tốc độ theo RateCode)***

```text
+---------------------------------------------------------------------------------------------------+
| Slicers: [Year v] [Month v] [Borough v] [RateCode v]                                              |
+---------------------------------------------+-----------------------------------------------------+
| BIỂU ĐỒ CỘT 100% XẾP CHỒNG (Basic 3)        | MA TRẬN NHÓM KHÁCH x LOẠI CƯỚC x CỰ LY (Basic 5)    |
| Cơ cấu Hình thức Thanh toán qua 24 tháng    | Solo / 2-4 / 5+ / Zero / Missing                    |
| (Credit card, Cash, Flex Fare=0, Dispute..) | Phân rã theo Standard, JFK, Newark & 6 mức dặm      |
+---------------------------------------------+-----------------------------------------------------+
| BIỂU ĐỒ CỘT ĐÔI / SCATTER (Advanced 1)                                                            |
| So sánh Tỷ lệ Tip trung bình (% - chỉ tính thẻ) và Tốc độ trung bình (mph - <=80 mph)             |
| theo từng RateCode (Standard, JFK, Newark, Nassau, Negotiated, Group ride)                        |
| Kèm bảng nhỏ ghi rõ mẫu số (Số chuyến đủ điều kiện tính Tip / Tốc độ)                             |
+---------------------------------------------------------------------------------------------------+
```

### Trang 4: Phân tích Chuyên sâu Nguyên nhân Biến động (Root-Cause & Decomposition)
*Phục vụ: **AR-02 (Tháng 5 vs Tháng 6)**, **AR-03 (Động lực tăng Doanh thu/Chuyến)** & **AR-04 (MoM/YoY)***

```text
+---------------------------------------------------------------------------------------------------+
| Slicers: [Năm so sánh: 2024 / 2025] [So sánh kỳ: Tháng 5 vs Tháng 6] [Borough v]                  |
+---------------------------------------------+-----------------------------------------------------+
| BIỂU ĐỒ THÁC NƯỚC (Waterfall Chart - AR-02) | BIỂU ĐỒ CỘT CHỒNG THÀNH PHẦN TIỀN/CHUYẾN (AR-03)    |
| Phân rã chênh lệch Doanh thu Tháng 5 -> 6:  | So sánh cấu phần USD/chuyến giữa 2024 vs 2025:      |
| T5 -> [Hiệu ứng Số chuyến] -> [Hiệu ứng     | Fare + Tip + Tolls + Congestion + Airport +         |
| Giá/chuyến] -> [Tương tác] -> T6            | CBD Congestion Fee (mới 2025) + Extra/MTA           |
+---------------------------------------------+-----------------------------------------------------+
| BẢNG ĐỐI CHIẾU TĂNG TRƯỞNG MoM & YoY (AR-04)                    | THẺ DIỄN GIẢI TỰ ĐỘNG (Narrative)|
| Tháng | Chuyến | MoM% | YoY% | Doanh thu | MoM% | YoY% | RPT    | Tóm tắt bằng chứng định lượng    |
| (Tô màu xanh/đỏ theo ngưỡng tăng/giảm)                          | giải thích câu hỏi AR-02 & AR-03 |
+-----------------------------------------------------------------+---------------------------------+
```

### Trang 5: Doanh thu & Hành khách theo Ngày, 24 Giờ và Nhà cung cấp (Drill-through Target)
*Phục vụ: **BR-01 (Ngày → Tháng → Quý → Năm)**, **BR-02**, **BR-07** & **Drill-through (`Quận`, `Nhà cung cấp`, `Tháng–Năm`)***

```text
+---------------------------------------------------------------------------------------------------+
| Slicers: [Năm v] [Tháng v] [Quận đón v] [Nhà cung cấp v] [Giờ 0–23h v]   (Drill-through Target)   |
+---------------------------------------------+-----------------------------------------------------+
| COMBO CHART THEO NGÀY (dim_date Date Table) | BIỂU ĐỒ CỘT CHỒNG 24 GIỜ THEO 4 HÃNG (BR-02)        |
| Số chuyến + Hành khách + Doanh thu từng ngày| Trục X: Giờ 00 -> 23 | Chuỗi: CMT, VTS/Curb,        |
| Hỗ trợ Drill-up: Ngày > Tháng > Quý > Năm   | Myle, Helix (đồng bộ qua dim_vendor)                |
+---------------------------------------------+-----------------------------------------------------+
| BẢNG TRA CỨU CHI TIẾT: QUẬN x KHU VỰC ĐÓN x NHÀ CUNG CẤP x GIỜ (0–23h)                            |
| Quận | Khu vực đón | Nhà cung cấp | Giờ | Số chuyến theo giờ | Doanh thu theo giờ | DT BQ/chuyến |
+---------------------------------------------------------------------------------------------------+
```

### Trang 6: Giám sát Vận hành ETL & Kiểm toán Chất lượng Dữ liệu (Severity 1–5 · Cô lập)
*Phục vụ: **Quản trị Chất lượng Dữ liệu (Bonus Audit Tuần 9–10)** — tách biệt hoàn toàn khỏi Star Schema nghiệp vụ*

```text
+---------------------------------------------------------------------------------------------------+
| [GIÁM SÁT ETL & AUDIT DQ (SEVERITY 1-5)]  Slicers: [Năm nguồn v] [Nhánh Reject/Suspect v] [R/A/F] |
+---------------------+---------------------+---------------------+---------------------+-----------+
| Mẻ nạp thành công   | Tổng dòng đọc thô   | Tỷ lệ sạch vào DDS  | Cách ly (Reject 4-5)| Suspect   |
| (24 tệp stage_trips)| (89,892,322)        | (99.9957%)          | (3,874 dòng)        | (Sev 1-3) |
+---------------------+---------------------+---------------------+---------------------+-----------+
| BIỂU ĐỒ CỘT NGANG: PHÁT HIỆN THEO QUY TẮC   | BIỂU ĐỒ CỘT: XU HƯỚNG CẢNH BÁO THEO 24 TỆP THÁNG    |
| Phân bố lượt phát hiện theo Mã quy tắc      | So sánh xu hướng Reject vs Suspect theo từng kỳ     |
| × Mức độ nghiêm trọng (Severity 1–5)        | tệp tháng (2024-01 → 2025-12)                       |
+---------------------------------------------+-----------------------------------------------------+
| DANH MỤC 9 QUY TẮC DQ ĐỘNG (etl.dq_rules)   | NHẬT KÝ MẺ NẠP TỆP NGUỒN (etl.batch_run)            |
| Mã | Severity | Hành động | Bật | Lượt | Mô | Kỳ tệp | Bước nạp | Trạng thái | Đọc | Sạch | Cách  |
+---------------------------------------------+-----------------------------------------------------+
```

---

## 3. Nguyên tắc Thiết kế UX & Nhất quán Dữ liệu
- **Công thức gia quyền chuẩn & minh bạch mẫu số:** AR-01 dùng **Tip gia quyền = `SUM(tip)/SUM(fare)`** và **Tốc độ gia quyền = `SUM(dist)/SUM(hours)`** kèm Cự ly sạch (`is_speed_eligible`), loại bỏ hoàn toàn sai lệch outlier `>100%`; mọi biểu đồ hành khách hiển thị song song `% Khuyết hành khách`.
- **Nhận định động theo ngữ cảnh:** Trang 1 và Trang 4 sử dụng thẻ `multiRowCard` với DAX động tự cập nhật theo Slicer / Drill-through, không chèn số liệu tĩnh dễ lệch khi lọc.
- **Bảo toàn đối soát 100%:** Các mã `264 (Unknown)` và `265 (Outside NYC)` hiển thị bằng thẻ Card tự chuyển Đón/Trả cạnh bản đồ GIS để tổng khối lượng luôn khớp 100% với tổng thành phố.
- **Tối ưu hiệu năng:** Toàn bộ 6 trang đọc từ các bảng `olap.cube_*`, `olap.agg_*` và `etl_*` nén Parquet ZSTD (chỉ vài MB), bảo đảm phản hồi lọc/drill-down `< 1 giây`.
