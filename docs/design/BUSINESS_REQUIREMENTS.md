# Phân tích Yêu cầu Nghiệp vụ Kho Dữ liệu NYC Yellow Taxi (Giai đoạn 2)

Tài liệu này đặc tả đầy đủ các yêu cầu phân tích nghiệp vụ từ đề cương đồ án môn học **CSC12107 – Information Systems for Business Intelligence (HCMUS)** (trang 2), bao gồm **8 mục Yêu cầu Cơ bản (80%)** và **5 Yêu cầu Phân tích Nâng cao (15%)**, gắn kết trực tiếp với hệ thống chỉ tiêu (KPI), quy ước chất lượng dữ liệu Giai đoạn 1 và thiết kế kho dữ liệu **DuckDB + dbt + OLAP Cube**.

---

## 1. Mức độ hạt (Granularity / Grain) & Phạm vi Dữ liệu

- **Phạm vi dữ liệu:** Toàn bộ 24 tệp Parquet Yellow Taxi năm **2024–2025** (**89.892.322 bản ghi gốc**), 265 vùng trong `taxi+_zone_lookup.csv` và 263 polygon trong `taxi_zones.shp`.
- **Phân tách tại Staging:** Cách ly **3.874 dòng** vi phạm 3 quy tắc cứng (`pickup` ngoài 2024–2025: 59 dòng; `dropoff < pickup`: 3.810 dòng; dòng dư trùng lặp 100%: 5 dòng) sang `stage.quarantine_tripdata`. Nạp **89.888.448 dòng** hợp lệ sang `dds.Fact_Taxi_Trip`.
- **Định nghĩa Grain của `dds.Fact_Taxi_Trip`:** Mỗi dòng biểu diễn **một cuốc xe Yellow Taxi đơn lẻ đã hoàn tất** được ghi nhận qua hệ thống TPEP sau khi tách cách ly và loại trùng hoàn toàn (*Atomic Transactional Fact*).
- **Chiều phân tích chính (7 Conformed Dimensions):** `Dim_Date` (Pickup/Dropoff), `Dim_Time` (Pickup/Dropoff), `Dim_Location` (Pickup/Dropoff), `Dim_Vendor`, `Dim_PaymentType`, `Dim_RateCode`, `Dim_PassengerGroup`.

---

## 2. Phân tích Chi tiết Yêu cầu Cơ bản (Basic Requirements – 80%)

### BR-01 (Cơ bản 1): Thống kê số chuyến taxi và số hành khách theo Ngày → Tháng → Năm
- **Mục tiêu:** Theo dõi xu hướng lưu lượng chuyến và tổng lượng khách theo thời gian, phát hiện mùa vụ và ngày cao điểm.
- **Độ đo (KPI):**
  - `Trip_Count = COUNT(*)`
  - `Total_Passengers = SUM(passenger_count) FILTER (WHERE passenger_count >= 0)`
  - `Missing_Passenger_Rate = COUNT(*) FILTER (WHERE passenger_count IS NULL) / NULLIF(COUNT(*), 0)`
- **Chiều & Phân cấp:** `Dim_Date` (`Year → Quarter → Month → FullDate`) theo vai trò `PickupDateKey`.
- **Quy ước chất lượng:** Giữ nguyên `NULL` (15.703.126 dòng, tập trung ở `payment_type = 0` – Flex Fare), **không tự điền bằng 1**; luôn hiển thị tỷ lệ thiếu song song với tổng hành khách.

### BR-02 (Cơ bản 2): Phân tích doanh thu theo Borough/Zone và Vendor theo mốc thời gian
- **Mục tiêu:** Đánh giá doanh thu và thị phần của từng nhà cung cấp thiết bị TPEP theo khu vực hành chính/vùng và các mốc thời gian (giờ, ngày, tháng, năm).
- **Độ đo (KPI):**
  - `Total_Revenue (Tổng tiền ghi nhận) = SUM(total_amount_usd)` (Net, giữ cả giao dịch âm hoàn/hủy để đối soát)
  - `Gross_Revenue = SUM(total_amount_usd) FILTER (WHERE total_amount_usd > 0)`
  - `Base_Fare_Revenue = SUM(fare_amount_usd)`
  - `Avg_Revenue_Per_Trip = SUM(total_amount_usd) / NULLIF(COUNT(total_amount_usd), 0)`
- **Chiều & Phân cấp:** `Dim_Location` (`Borough → Zone`, vai trò `PickupLocationKey`), `Dim_Vendor` (4 mã thực tế: `1 = CMT`, `2 = Curb Mobility / VTS`, `6 = Myle`, `7 = Helix`), `Dim_Date`, `Dim_Time` (`TimeOfDay → Hour`).
- **Quy ước chất lượng:** Không đồng nhất mã vendor thực tế chỉ còn `CMT/VTS`; giữ đủ 4 mã và giữ đủ `EWR / Unknown / N/A` khi đối soát tổng thành phố.

### BR-03 (Cơ bản 3): Thống kê số chuyến theo Hình thức thanh toán tại từng Borough/Zone theo tháng
- **Mục tiêu:** Theo dõi cơ cấu phương thức thanh toán (Thẻ tín dụng, Tiền mặt, Flex Fare, Miễn phí, Tranh chấp, Hủy) theo từng vùng qua 24 tháng.
- **Độ đo (KPI):** `Trip_Count`, `Payment_Share = Trip_Count / Total_Trips_In_Scope`.
- **Chiều & Phân cấp:** `Dim_PaymentType` (`0..6`, giữ riêng mã `0 = Flex Fare trip`), `Dim_Location` (`Borough → Zone`), `Dim_Date` (`Year → Month`).

### BR-04 (Cơ bản 4): Thống kê lượt đón (Pickup) và lượt trả (Dropoff) theo khung thời gian
- **Mục tiêu:** Xác định khung giờ cao điểm/thấp điểm, ngày trong tuần và tháng trong năm cho cả chiều đón khách lẫn trả khách.
- **Độ đo (KPI):**
  - `Pickup_Count = COUNT(*)` lọc theo `PickupDateKey`, `PickupTimeKey`
  - `Dropoff_Count = COUNT(*)` lọc theo `DropoffDateKey`, `DropoffTimeKey` (774 chuyến đón cuối 2025 trả khách đầu tháng `01/2026` được bảo toàn nhờ `Dim_Date` kéo dài đến `2026-01-31`; khi trình bày báo cáo năm 2024–2025 lọc `Year IN (2024, 2025)`)
- **Chiều & Phân cấp:** `Dim_Time` (`TimeOfDay → Hour → Minute`), `Dim_Date` (`Year → Month`, `DayOfWeekISO`, `IsWeekend`).
- **Phân chia 5 khung giờ (`TimeOfDay`):** `Early Morning (00:00-05:59)`, `Morning Rush (06:00-09:59)`, `Midday (10:00-15:59)`, `Evening Rush (16:00-19:59)`, `Night (20:00-23:59)`.

### BR-05 (Cơ bản 5): Thống kê số chuyến theo Nhóm hành khách trên từng Loại cước và Khoảng cách
- **Mục tiêu:** Hiểu hành vi đi đơn lẻ hay theo nhóm gắn với biểu giá cước và phân khúc cự ly di chuyển.
- **Độ đo (KPI):** `Trip_Count`, `Avg_Trip_Distance = AVG(trip_distance_miles) FILTER (WHERE trip_distance_miles >= 0)`.
- **Chiều & Phân khúc:**
  - `Dim_PassengerGroup`: `solo` (1), `group_2_4` (2–4), `group_5_plus` (5–6), `out_of_range` (>6 hoặc <0 — gồm 430 chuyến `>6` khách tách riêng để phản ánh giới hạn chỗ ngồi taxi vàng NYC; có thể gộp cùng `group_5_plus` khi yêu cầu nhóm `>= 5` thuần), `zero_or_unspecified` (0), `missing` (NULL).
  - `Dim_RateCode`: `1 = Standard rate`, `2 = JFK (Flat Rate)`, `3 = Newark`, `4 = Nassau or Westchester`, `5 = Negotiated fare`, `6 = Group ride`, `99 = Null/Unknown`.
  - Thuộc tính phân nhóm cự ly chuẩn hóa thống nhất ngay trong Fact (`trip_distance_bucket`): `Invalid/Zero`, `< 1 mile`, `1-3 miles`, `3-5 miles`, `5-10 miles`, `> 10 miles`.

### BR-06 (Cơ bản 6, 7 & 8): Dashboard hiệu suất theo Borough/Zone, Top N tuyến phổ biến & Tổng doanh thu
- **Mục tiêu:** Cung cấp trang tổng quan điều hành cho từng Borough/Zone gồm tổng doanh thu, sản lượng chuyến, lượng khách và bảng xếp hạng **Top N tuyến có hướng** (`PickupZone → DropoffZone`).
- **Độ đo (KPI):**
  - `Route_Trip_Count = COUNT(*)` theo cặp `(PickupLocationKey, DropoffLocationKey)`
  - `Route_Rank = DENSE_RANK() OVER (ORDER BY Route_Trip_Count DESC)` (mặc định `N = 10`, tham số hóa linh hoạt trên Power BI)
  - `Route_Total_Revenue = SUM(total_amount_usd)`

---

## 3. Phân tích Chi tiết Yêu cầu Nâng cao (Advanced Analytical Requirements – 15%)

### AR-01 (Nâng cao 1): So sánh Tỷ lệ Tip trung bình và Tốc độ trung bình theo Loại cước
- **Mục tiêu:** Đánh giá hành vi tip và hiệu suất lưu thông trên từng `RateCode` (Standard, JFK, Newark, Negotiated...).
- **Công thức chuẩn (DuckDB / DAX):**
  - **Tỷ lệ Tip trung bình (%):**
    `Weighted_Tip_Pct = 100.0 * SUM(tip_amount_usd) / SUM(fare_amount_usd)` trên `is_tip_eligible` (gia quyền, tránh ngoại lệ `fare = $0.01`)
    với `is_tip_eligible = (PaymentTypeID = 1 AND fare_amount_usd > 0 AND tip_amount_usd >= 0)` (bắt buộc lọc thẻ tín dụng vì tiền mặt không ghi nhận tip trên đồng hồ TPEP).
  - **Tốc độ trung bình (mph):**
    `Weighted_Speed_MPH = SUM(trip_distance_miles) / (SUM(duration_seconds) / 3600.0)` trên `is_speed_eligible`
    với `speed_mph = trip_distance_miles / (duration_seconds / 3600.0)` và `is_speed_eligible = (trip_distance_miles > 0 AND duration_seconds > 0 AND không bị cờ A01)`, ngưỡng mặc định 80 mph trong `etl.dq_rules`.
  - Luôn hiển thị kèm mẫu số (`Tip_Eligible_Trips`, `Speed_Eligible_Trips`) cạnh hai giá trị trung bình để đảm bảo minh bạch thống kê.

### AR-02 (Nâng cao 2): So sánh Doanh thu Tháng 5 với Tháng 6 & Giải thích nguyên nhân gốc rễ
- **Mục tiêu:** Trả lời doanh thu Tháng 6 tăng hay giảm so với Tháng 5 (trong cùng năm 2024 và năm 2025) và định lượng nguyên nhân.
- **Mô hình phân rã (Metric Decomposition):**
  $$\text{Revenue} = \text{Trips} \times \text{Revenue Per Trip}$$
  $$\Delta R = (N_6 - N_5)\cdot \text{RPT}_5 + N_5 \cdot (\text{RPT}_6 - \text{RPT}_5) + (N_6 - N_5)(\text{RPT}_6 - \text{RPT}_5)$$
  Đồng thời đối chiếu số ngày lịch (31 ngày tháng 5 vs 30 ngày tháng 6), số ngày cuối tuần, biến động doanh thu/ngày, tỷ trọng cuốc sân bay (JFK/LGA) và cơ cấu thành phần tiền (`fare`, `tip`, `tolls`, `surcharges`, `cbd_congestion_fee`).

### AR-03 (Nâng cao 3): Yếu tố thúc đẩy Doanh thu/Chuyến khi số chuyến gần như không đổi
- **Mục tiêu:** Phân rã mức tăng `Revenue_Per_Trip` thành từng thành phần cấu thành để chỉ rõ động lực tăng:
  1. `fare_amount_usd` (quãng đường dài hơn hoặc thời gian dừng chờ/kẹt xe dài hơn → kiểm tra `avg_distance`, `avg_duration_minutes`, `fare_per_mile`).
  2. `cbd_congestion_fee_usd` (tác động chính sách mới xuất hiện từ năm 2025 tại trung tâm Manhattan).
  3. Các khoản phụ phí khác: `congestion_surcharge_usd`, `airport_fee_usd`, `extra_usd`, `tolls_amount_usd`, `tip_amount_usd`.
  4. Chuyển dịch cơ cấu phân khúc (`RateCode` JFK cố định, tỷ lệ thanh toán thẻ có ghi nhận tip, tỷ trọng chuyến sân bay/Manhattan).

### AR-04 (Nâng cao 4): So sánh Doanh thu và Số chuyến cùng kỳ (MoM & YoY)
- **Mục tiêu:** So sánh tăng trưởng theo tháng liền trước (**MoM**) và cùng kỳ năm trước (**YoY**).
- **Công thức:**
  - `MoM_Delta = Current_Month - Prev_Month`; `MoM_Growth_% = (Current - Prev) / NULLIF(Prev, 0)`
  - `YoY_Delta = Current_Year_Month - Prev_Year_Month`; `YoY_Growth_% = (Current - Prev_Year) / NULLIF(Prev_Year, 0)`
- **Quy ước:** Chỉ so sánh các tháng đủ dữ liệu; các kỳ không có kỳ trước trong nguồn (tháng 01/2024 cho MoM, cả năm 2024 cho YoY) trả về `NULL` (hiển thị *"Chưa có dữ liệu kỳ trước"*).

### AR-05 (Nâng cao 5a & 5b): Trực quan hóa Không gian (GIS Map), Ma trận Borough × Tháng & Xu hướng theo Giờ
- **5a – Bản đồ không gian (GIS Spatial Map):** Hiển thị khối lượng lượt đón (`Pickup_Count`) và lượt trả (`Dropoff_Count`) trên 263 polygon vùng taxi NYC (xuất từ `taxi_zones.shp` sang `EPSG:4326` GeoJSON, nối theo `LocationID`), kèm thẻ KPI riêng báo khối lượng mã `264/265` không có hình học để bảo toàn tổng 100%.
- **5b – Bảng ma trận & Biểu đồ xu hướng:**
  - Ma trận Doanh thu: Hàng = `Borough` (5 quận chính + `EWR`, `Unknown`, `N/A`), Cột = `Month` (Tháng 1–12), Giá trị = `Total_Revenue`.
  - Biểu đồ xu hướng hiệu suất theo 24 giờ (`Dim_Time.Hour`), tách đường `Weekday` vs `Weekend` cho cả sản lượng chuyến và doanh thu bình quân/chuyến.

---

## 4. Ma trận Ánh xạ Yêu cầu → Bảng DDS / OLAP Cube → Độ đo

| Mã YC | Đề bài | Bảng DDS & OLAP Cube phục vụ | Chiều phân tích chính | Độ đo cốt lõi |
| :--- | :--- | :--- | :--- | :--- |
| **BR-01** | Cơ bản 1 | `Fact_Taxi_Trip`, `olap.cube_pickup_dropoff_time` | `Dim_Date` | `Trip_Count`, `Total_Passengers`, `Missing_Passenger_Rate` |
| **BR-02** | Cơ bản 2 | `Fact_Taxi_Trip`, `olap.cube_trip_revenue`, `olap.agg_revenue_location_vendor_hourly`, `olap.agg_revenue_daily_borough_vendor` | `Dim_Location`, `Dim_Vendor`, `Dim_Date`, `Dim_Time` | `Total_Revenue`, `Gross_Revenue`, `Base_Fare_Revenue`, `Avg_Rev_Per_Trip` |
| **BR-03** | Cơ bản 3 | `Fact_Taxi_Trip`, `olap.cube_trip_revenue` | `Dim_PaymentType`, `Dim_Location`, `Dim_Date` | `Trip_Count`, `Payment_Share_%` |
| **BR-04** | Cơ bản 4 | `Fact_Taxi_Trip`, `olap.cube_pickup_dropoff_time` | `Dim_Time`, `Dim_Date`, `Dim_Location` (Pickup & Dropoff) | `Pickup_Count`, `Dropoff_Count` |
| **BR-05** | Cơ bản 5 | `Fact_Taxi_Trip`, `olap.cube_passenger_rate` | `Dim_PassengerGroup`, `Dim_RateCode`, `trip_distance_bucket` | `Trip_Count`, `Avg_Trip_Distance` |
| **BR-06** | Cơ bản 6, 7, 8 | `Fact_Taxi_Trip`, `olap.agg_routes_monthly` | `Dim_Location` (Pickup & Dropoff), `Dim_Date` | `Route_Trip_Count`, `Route_Rank`, `Total_Revenue` |
| **AR-01** | Nâng cao 1 | `Fact_Taxi_Trip`, `olap.cube_passenger_rate` | `Dim_RateCode`, `Dim_PaymentType` | `Avg_Tip_Pct`, `Avg_Speed_MPH`, `Tip/Speed_Eligible_Trips` |
| **AR-02** | Nâng cao 2 | `Fact_Taxi_Trip`, `olap.cube_trip_revenue` | `Dim_Date`, `Dim_Location`, `Dim_Vendor`, `Dim_RateCode` | `May_vs_Jun_Delta`, `Volume_Effect`, `Price_Effect` |
| **AR-03** | Nâng cao 3 | `Fact_Taxi_Trip`, `olap.cube_trip_revenue` | `Dim_Date`, `Dim_RateCode`, `Dim_PaymentType` | Thành phần tiền/chuyến (`fare`, `tip`, `cbd_fee`, `surcharges`, `tolls`) |
| **AR-04** | Nâng cao 4 | `Fact_Taxi_Trip`, `olap.cube_trip_revenue` | `Dim_Date` (`Year → Month`) | `MoM_Growth_%`, `YoY_Growth_%` (Revenue & Trips) |
| **AR-05** | Nâng cao 5a, 5b | `olap.cube_trip_revenue`, `olap.cube_pickup_dropoff_time`, `Dim_Location` | `Dim_Location` (GeoJSON), `Dim_Date`, `Dim_Time` | `Pickup/Dropoff_Volume`, `Borough_Month_Revenue`, `Hourly_Trend` |
