# Hướng dẫn Dựng 4 Trang Dashboard trên Power BI Desktop (Mốc 3)

Tài liệu này hướng dẫn từng bước kết nối bộ **15 tệp Parquet + GeoJSON (`29,44 MB`)** đã xuất ở `data/exports/parquet/` vào **Power BI Desktop** và dựng trọn vẹn 4 trang báo cáo đáp ứng đủ **8 Yêu cầu Cơ bản (35%)** + **5 Yêu cầu Nâng cao (15%)**.

---

## Bước 1: Kết nối nguồn dữ liệu Parquet (Get Data → Parquet)

1. Mở **Power BI Desktop** → **Get Data** → **More...** → tìm **`Parquet`** → **Connect**.
2. Nạp lần lượt các tệp trong thư mục `c:\Users\ADMIN\Desktop\NYC-Taxi-BI\data\exports\parquet\`:
   - `cube_trip_revenue.parquet` *(dùng cho Trang 1, 2, 3, 4 — doanh thu, chuyến, thanh toán, MoM/YoY, AR-02, AR-03)*
   - `cube_pickup_dropoff_time.parquet` *(dùng cho Trang 2 — 24 giờ Weekday vs Weekend & Heatmap Thứ × Khung giờ)*
   - `cube_passenger_rate.parquet` *(dùng cho Trang 3 — Nhóm khách × RateCode × Cự ly, % Tip & Tốc độ TB)*
   - `agg_revenue_daily_borough_vendor.parquet` *(dùng cho Trang 1 — Drill-down Ngày × Quận × Vendor)*
   - `agg_revenue_location_vendor_hourly.parquet` *(dùng cho Trang 1/2 — BR-02 chi tiết theo Giờ)*
   - `agg_routes_monthly.parquet` *(dùng cho Trang 1 — Bảng Top N tuyến đường)*
   - `agg_zone_spatial.parquet` *(dùng cho Trang 2 — Bản đồ không gian GIS 263 polygon + thẻ 264/265)*
   - `dim_date.parquet`, `dim_location.parquet` *(hỗ trợ sắp xếp Thứ/Tháng và tra cứu vùng)*

> **Mẹo cực nhanh trong Power Query (Transform Data):**
> Tạo sẵn 1 cột `YearMonth = Text.From([year]) & "-" & Text.PadStart(Text.From([month]), 2, "0")` trên `cube_trip_revenue` để kéo trực tiếp lên trục X 24 tháng (`2024-01` → `2025-12`).

---

## Bước 2: Tạo bảng chứa công thức DAX (`_Measures`)

1. Trên thanh công cụ Power BI chọn **Home → Enter Data** → đặt tên bảng là `_Measures` → bấm **Load**.
2. Mở file [nyc_taxi_measures.dax](file:///c:/Users/ADMIN/Desktop/NYC-Taxi-BI/dashboards/dax/nyc_taxi_measures.dax) và tạo các Measure bằng **New Measure** (copy-paste từng công thức).
3. Kiểm tra đối soát ngay bằng 2 thẻ Card nhanh:
   - `[Total Trips]` (không lọc) phải đúng bằng **`89,888,448`**
   - `[Net Revenue ($)]` (không lọc) phải đúng bằng **`$2,456,825,580.10`**
   *(Khớp chính xác tới hàng xu với DuckDB là bạn đã cài chuẩn 100%, không bị cộng trùng Cube!)*

---

## Bước 3: Dựng 4 Trang Dashboard theo đúng Wireframe

### Trang 1: Tổng quan Điều hành & Hiệu suất (BR-01, BR-02, BR-06, AR-04)
- **Thanh Slicer trên cùng:** `year`, `month`, `pickup_borough`, `vendor_abbr`, `payment_type_name` (đồng bộ sang các trang khác qua **View → Sync Slicers**).
- **5 thẻ KPI Card:** `[Total Trips]`, `[Net Revenue ($)]`, `[Recorded Passengers]`, `[Avg Revenue per Trip ($)]`, `[Missing Passenger %]`.
- **Biểu đồ kết hợp (Line & Clustered Column):** Trục X = `YearMonth` (hoặc `agg_revenue_daily_borough_vendor[full_date]` cho drill-down Năm → Quý → Tháng → Ngày); Cột = `[Total Trips]`; Đường = `[Net Revenue ($)]`.
- **Biểu đồ Donut / Bar ngang:** Thị phần doanh thu theo `vendor_abbr` (`VTS / Curb`, `CMT`, `Myle`, `Helix`).
- **Bảng Top N Tuyến đường phổ biến (Basic 7):** Bảng từ `agg_routes_monthly` gồm `[Route Rank (DENSE)]`, `pickup_zone`, `dropoff_zone`, `[Route Trips]`, `[Route Revenue ($)]` → đặt **Visual Filter: Top N = 10 theo `[Route Trips]`**.
- **Biểu đồ cột xếp chồng:** Doanh thu theo `pickup_borough`.

### Trang 2: Bản đồ Không gian GIS & Hiệu suất Thời gian (BR-04, AR-05a, AR-05b)
- **Bản đồ GIS 263 Polygon (AR-05a):**
  1. Chọn visual **Azure Map** (hoặc **Shape Map** nếu bật Preview features) từ nguồn `agg_zone_spatial`.
  2. Vào **Format Visual → Reference Layer → Add local file** → nạp tệp **`data/exports/parquet/taxi_zones_wgs84.geojson`**.
  3. Ghép trường `LocationID` với `[Spatial Pickups]` / `[Spatial Dropoffs]` (màu đậm/nhạt theo mật độ) và đặt thêm 1 **Card riêng** hiển thị `[Missing Polygon Pickups (Zone 264/265)]` ngay góc trên bản đồ.
- **Ma trận Doanh thu `Borough × 12 Tháng` (AR-05b):** Visual **Matrix** từ `cube_trip_revenue`: Rows = `pickup_borough`, Columns = `month` (1..12), Values = `[Net Revenue ($)]` → bật **Conditional Formatting → Background Color** (thang màu xanh/trắng).
- **Biểu đồ đường Xu hướng 24 Giờ (Weekday vs Weekend):** Visual **Line Chart** từ `cube_pickup_dropoff_time`: X = `hour` (0..23), Legend = `day_type` (`Weekday`, `Weekend`), Values = `[Pickup Events (24h/DayType)]`.
- **Heatmap `Thứ trong tuần × Khung giờ`:** Visual **Matrix**: Rows = `day_name` (sắp theo `day_of_week_iso`), Columns = `time_of_day`, Values = `[Heatmap Events (DayOfWeek x TimeOfDay)]` + tô màu nhiệt.

### Trang 3: Thanh toán, Nhóm Hành khách & Chất lượng Dịch vụ (BR-03, BR-05, AR-01)
- **Cột 100% xếp chồng (BR-03):** Trục X = `YearMonth`, Legend = `payment_type_name`, Values = `[Total Trips]` (thấy rõ tỷ trọng `Credit card`, `Cash` và sự tăng mạnh của `Flex Fare trip` mã 0 trong năm 2025).
- **Ma trận / Cột nhóm (BR-05):** Từ `cube_passenger_rate`: `passenger_group_name` × `trip_distance_bucket` × `rate_code_name`, Values = `[Rate Trips]`.
- **Biểu đồ kết hợp (AR-01 — % Tip & Tốc độ TB theo RateCode):** Trục X = `rate_code_name`, Cột = `[Avg Tip % (Credit Card)]`, Đường = `[Avg Speed (MPH)]`; đặt thêm bảng nhỏ ngay bên dưới hiển thị `[Tip Eligible Trips (Credit Card)]` và `[Speed Eligible Trips (<=80 mph)]` để minh bạch mẫu số.

### Trang 4: Phân tích Chuyên sâu Nguyên nhân Biến động (AR-02, AR-03, AR-04)
- **Slicer chọn Năm:** `2024` / `2025`.
- **Khối phân rã Doanh thu Tháng 5 vs Tháng 6 (AR-02):** Hiển thị 5 thẻ/cột so sánh `[May Revenue ($)]`, `[AR02 Volume Effect ($)]`, `[AR02 Price Effect ($)]`, `[AR02 Interaction Effect ($)]`, `[June Revenue ($)]` (đối chiếu khớp 100% với bảng trong `PHASE3_ANALYTICS_INSIGHTS.md`).
- **Biểu đồ cột xếp chồng Thành phần Tiền/Chuyến (AR-03):** Trục X = `year` (hoặc `YearMonth`), Values = `[RPT Fare ($)]`, `[RPT Tip ($)]`, `[RPT CBD Congestion Fee ($)]`, `[RPT Congestion Surcharge ($)]`, `[RPT Tolls ($)]`, `[RPT Extra & Others ($)]` → làm nổi bật khoản phí mới **`cbd_congestion_fee`** xuất hiện từ năm 2025.
- **Bảng đối chiếu MoM & YoY 24 tháng (AR-04):** Bảng gồm `year`, `month`, `[Total Trips]`, `[Net Revenue ($)]`, `[Revenue MoM % Label]`, `[Revenue YoY % Label]`, `[Avg Revenue per Trip ($)]` (tháng `01/2024` và cả năm `2024` hiển thị rõ `"Chưa có dữ liệu"`).

---

## Bước 4: Lưu & Chụp ảnh Báo cáo

Lưu file Power BI hoàn chỉnh vào:
`dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix`

Sau đó chụp lại ảnh từng trang (`Trang 1`–`Trang 4`) rõ nét để đưa vào **Báo cáo Giai đoạn 3** ở Mốc 4.
