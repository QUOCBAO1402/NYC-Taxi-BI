# Thiết kế Giao diện Dashboard Power BI (Dashboard UI Wireframe & Spec)

Tài liệu này đáp ứng yêu cầu *"Design dashboard user interfaces"* (trang 2 đề bài **CSC12107**), mô tả chi tiết cấu trúc kết nối nguồn dữ liệu `.parquet` từ tầng `dds` / `olap` và bố cục wireframe **4 trang báo cáo tương tác** trên Power BI Desktop.

---

## 1. Kiến trúc Kết nối & Mô hình Ngữ nghĩa (Power BI Semantic Model)

- **Nguồn dữ liệu:** Kết nối trực tiếp vào thư mục `data/exports/parquet/` bằng **Get Data → File → Parquet** (theo Seminar Topic 3 bản DuckDB):
  - 7 bảng Dimension: `dim_date.parquet`, `dim_time.parquet`, `dim_location.parquet`, `dim_vendor.parquet`, `dim_payment_type.parquet`, `dim_rate_code.parquet`, `dim_passenger_group.parquet`.
  - Các bảng tổng hợp & OLAP Cube: `cube_trip_revenue.parquet`, `cube_pickup_dropoff_time.parquet`, `cube_passenger_rate.parquet`, `agg_revenue_location_vendor_hourly.parquet`, `agg_revenue_daily_borough_vendor.parquet`, `agg_routes_monthly.parquet`, `agg_zone_spatial.parquet`.
  - Tệp bản đồ hình học: `taxi_zones_wgs84.geojson` (263 polygon chuẩn `EPSG:4326`) dùng cho Shape Map / Azure Map / Icon Map nối qua `LocationID`.
- **Bộ lọc toàn cục (Global Slicers đồng bộ trên đầu mọi trang):** `Năm (2024 / 2025)`, `Tháng (1–12)`, `Borough`, `Vendor (CMT / Curb-VTS / Myle / Helix)`, `Payment Type`.

---

## 2. Bố cục Wireframe 4 Trang Dashboard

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

---

## 3. Nguyên tắc Thiết kế UX & Nhất quán Dữ liệu
- **Minh bạch mẫu số & dữ liệu thiếu:** Mọi biểu đồ hành khách kèm chỉ số `% Missing`; mọi biểu đồ Tip/Tốc độ ghi chú rõ phạm vi lọc (`Credit Card`, `<= 80 mph`) và hiển thị số chuyến đủ điều kiện.
- **Bảo toàn đối soát 100%:** Các mã `264 (Unknown)` và `265 (Outside NYC)` được hiển thị rõ bằng thẻ Card cạnh bản đồ GIS để tổng khối lượng trên trang luôn khớp 100% với tổng thành phố.
- **Tối ưu hiệu năng:** Mọi biểu đồ tổng hợp đọc trực tiếp từ các bảng `olap.cube_*` và `olap.agg_*` (kích thước chỉ vài MB) nên thao tác lọc/drill-down trên Power BI phản hồi tức thì `< 1 giây`.
