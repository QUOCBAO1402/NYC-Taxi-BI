# Phân tích Yêu cầu Nghiệp vụ Kho Dữ liệu NYC Yellow Taxi (Phase 2)

Tài liệu này đặc tả chi tiết 11 yêu cầu phân tích kinh doanh (6 yêu cầu cơ bản và 5 yêu cầu nâng cao) từ đề cương đồ án môn học **CSC12107 – Hệ thống thông tin phục vụ trí tuệ kinh doanh (HCMUS)**, xác định mức độ hạt (Grain), các độ đo (Measures), chiều phân tích (Dimensions), phân cấp (Hierarchies) và điều kiện lọc chất lượng dữ liệu để làm căn cứ thiết kế mô hình DDS (Dimensional Data Store).

---

## 1. Mức độ hạt của kho dữ liệu (Granularity / Grain)

* **Định nghĩa Grain:** Mỗi dòng trong bảng Fact trung tâm (`Fact_Taxi_Trip`) đại diện cho **một cuốc xe taxi đã hoàn tất** được ghi nhận qua đồng hồ tính cước TPEP tại New York City trong giai đoạn 2024–2025.
* **Loại Fact Table:** Transactional Fact Table (bảng sự kiện giao dịch từng lần).
* **Mức độ chi tiết:**
  - Thời gian: Chi tiết đến từng giây theo thời điểm đón (`tpep_pickup_datetime`) và trả khách (`tpep_dropoff_datetime`), liên kết với chiều Ngày (`Dim_Date`) và chiều Thời gian (`Dim_Time`).
  - Không gian: Chi tiết đến cấp Vùng đón (`PULocationID`) và Vùng trả (`DOLocationID`), liên kết với chiều Địa lý (`Dim_Location`).
  - Phân loại: Nhà cung cấp (`VendorID`), Phương thức thanh toán (`payment_type`), Biểu giá cước (`RatecodeID`), Nhóm hành khách (`passenger_count_group`).

---

## 2. Phân tích Chi tiết 6 Yêu cầu Nghiệp vụ Cơ bản (Basic Requirements – 80%)

### Yêu cầu 1: Thống kê số chuyến xe và số hành khách theo Ngày ➔ Tháng ➔ Năm
* **Mục tiêu:** Theo dõi xu hướng lưu lượng di chuyển và tổng lượng khách theo chuỗi thời gian, hỗ trợ phát hiện tính mùa vụ và ngày cao điểm.
* **Độ đo (Measures):**
  - Số lượng chuyến xe: `Trip_Count = COUNT(TripKey)`
  - Tổng số hành khách: `Total_Passengers = SUM(passenger_count)`
  - Số hành khách trung bình mỗi chuyến: `Avg_Passengers_Per_Trip = AVERAGE(passenger_count)`
* **Chiều phân tích:** `Dim_Date` (theo phân cấp `Year ➔ Quarter ➔ Month ➔ Date ➔ DayOfWeek`).
* **Lưu ý chất lượng:**
  - Có 15.703.126 bản ghi (khoảng 17,5%) bị thiếu `passenger_count` (giá trị NULL, tập trung ở nhóm thanh toán Flex Fare).
  - Khi tính `Total_Passengers`, chỉ tổng hợp trên các cuốc có `passenger_count IS NOT NULL` và ghi chú rõ tỷ lệ thiếu để không ngộ nhận lượng khách bị suy giảm.

---

### Yêu cầu 2: Phân tích doanh thu theo Borough/Zone và Vendor theo mốc thời gian
* **Mục tiêu:** Đo lường thị phần và doanh thu của từng nhà cung cấp thiết bị TPEP (`Vendor`) tại từng khu vực hành chính (`Borough`) và vùng chi tiết (`Zone`) theo từng mốc thời gian (giờ trong ngày, ngày, tháng, năm).
* **Độ đo (Measures):**
  - Doanh thu cước thuần: `Base_Fare_Revenue = SUM(fare_amount_usd)`
  - Tổng doanh thu thu hộ và dịch vụ: `Total_Gross_Revenue = SUM(total_amount_usd)`
  - Doanh thu trung bình mỗi chuyến: `Avg_Revenue_Per_Trip = AVERAGE(fare_amount_usd)`
* **Chiều phân tích:**
  - Không gian: `Dim_Location` theo phân cấp `Borough ➔ Zone` (theo cả vùng đón `Pickup` và vùng trả `Dropoff`).
  - Nhà cung cấp: `Dim_Vendor` (VendorID 1: Creative Mobile Technologies - CMT; VendorID 2: Curb Mobility - trước đây là VTS; VendorID 6: Myle; VendorID 7: Helix).
  - Thời gian: `Dim_Date` và `Dim_Time` (Hour, TimeOfDay: Sáng, Trưa, Chiều, Tối, Đêm).
* **Lưu ý chất lượng:**
  - Xử lý các dòng doanh thu âm (`negative_fare_amount` chiếm khoảng 4% số dòng): Phân định rõ Doanh thu gộp (chỉ tính cuốc dương) và Doanh thu ròng (Net Revenue = Doanh thu dương + Doanh thu âm do hoàn tiền/tranh chấp).

---

### Yêu cầu 3: Thống kê số chuyến theo Hình thức thanh toán tại từng Borough/Zone theo tháng
* **Mục tiêu:** Nắm bắt thói quen thanh toán (Thẻ tín dụng, Tiền mặt, Không tính phí, Tranh chấp cước, Flex Fare) của hành khách tại từng khu vực qua các tháng.
* **Độ đo (Measures):**
  - Số chuyến theo hình thức thanh toán: `Trip_Count_By_Payment = COUNT(TripKey)`
  - Tỷ trọng hình thức thanh toán: `Payment_Share = DIVIDE(Trip_Count_By_Payment, Total_Trips, 0)`
* **Chiều phân tích:**
  - `Dim_PaymentType` (Mã 0: Flex Fare, 1: Credit Card, 2: Cash, 3: No Charge, 4: Dispute, 5: Unknown).
  - `Dim_Location` (Borough, Zone).
  - `Dim_Date` (Year, Month).

---

### Yêu cầu 4: Thống kê lượt đón (Pickup) và lượt trả (Dropoff) theo khung giờ
* **Mục tiêu:** Xác định chu kỳ cao điểm và thấp điểm trong ngày, các ngày trong tuần và các tháng trong năm để phục vụ điều phối phương tiện.
* **Độ đo (Measures):**
  - Lượt đón: `Pickup_Count = COUNT(TripKey)` (nhóm theo `Pickup_DateKey`, `Pickup_TimeKey`)
  - Lượt trả: `Dropoff_Count = COUNT(TripKey)` (nhóm theo `Dropoff_DateKey`, `Dropoff_TimeKey`)
* **Chiều phân tích:**
  - `Dim_Time` (`Hour 0–23`, `Time_Of_Day`: Early Morning [00:00-05:59], Morning Rush [06:00-09:59], Midday [10:00-15:59], Evening Rush [16:00-19:59], Night [20:00-23:59]).
  - `Dim_Date` (`Day_Of_Week`: Thứ Hai ➔ Chủ Nhật, `Is_Weekend`: True/False, `Month`: 1 ➔ 12).

---

### Yêu cầu 5: Thống kê số chuyến theo Nhóm hành khách trên từng Loại cước và Khoảng cách
* **Mục tiêu:** Phân tích quy mô nhóm khách đi kèm theo từng loại cước quy định (Standard, JFK, Newark,...) và cự ly di chuyển.
* **Độ đo (Measures):**
  - Số chuyến xe: `Trip_Count = COUNT(TripKey)`
  - Khoảng cách bình quân: `Avg_Distance = AVERAGE(trip_distance_miles)`
* **Chiều phân tích & Nhóm chỉ số:**
  - `Dim_PassengerGroup`: `solo` (1 khách), `group_2_4` (2–4 khách), `group_5_plus` (từ 5 khách trở lên), `zero_or_unspecified` (0 khách), `missing` (NULL).
  - `Dim_RateCode`: `1: Standard rate`, `2: JFK`, `3: Newark`, `4: Nassau/Westchester`, `5: Negotiated fare`, `6: Group ride`, `99: Special/Unknown`.
  - Phân nhóm khoảng cách (Trip Distance Buckets):
    + Siêu ngắn: `< 1 mile`
    + Ngắn: `1 – 3 miles`
    + Trung bình: `3 – 5 miles`
    + Dài: `5 – 10 miles`
    + Rất dài: `> 10 miles`

---

### Yêu cầu 6: Bố cục Dashboard hiệu suất cho từng Borough/Zone (Top N tuyến và Doanh thu)
* **Mục tiêu:** Xây dựng giao diện báo cáo điều hành trực quan cho phép nhà quản lý chọn nhanh một Borough/Zone để xem:
  - Top $N$ tuyến đường phổ biến nhất (cặp `PULocationID ➔ DOLocationID`).
  - Tổng doanh thu thu được từ các tuyến này.
  - Tổng số cuốc xe phục vụ.
* **Độ đo (Measures):**
  - Xếp hạng tuyến: `Route_Rank = RANKX(ALL(Routes), Trip_Count)`
  - Doanh thu theo tuyến: `Route_Revenue = SUM(total_amount_usd)`

---

## 3. Phân tích Chi tiết 5 Yêu cầu Nâng cao (Advanced Requirements – 15%)

### Yêu cầu nâng cao 1: So sánh Tỷ lệ Tip trung bình và Tốc độ trung bình theo Loại cước
* **Mục tiêu:** Đánh giá mức độ hài lòng (thông qua tiền tip) và hiệu quả di chuyển (tốc độ) của các loại dịch vụ taxi.
* **Công thức độ đo (Measures Formulation):**
  - **Tỷ lệ Tip trung bình (% Tip):**
    $$\text{Tip\_Percentage} = \frac{\text{tip\_amount\_usd}}{\text{fare\_amount\_usd}} \times 100\%$$
    *(Lưu ý bắt buộc: Chỉ tính trên các cuốc thanh toán bằng Thẻ tín dụng `payment_type = 1`, vì cuốc tiền mặt tiền tip không được ghi nhận trên đồng hồ tính cước; mẫu số `fare_amount_usd > 0`).*
  - **Tốc độ trung bình (mph):**
    $$\text{Trip\_Duration\_Hours} = \frac{\text{DATEDIFF(second, pickup\_datetime, dropoff\_datetime)}}{3600.0}$$
    $$\text{Speed\_MPH} = \frac{\text{trip\_distance\_miles}}{\text{Trip\_Duration\_Hours}}$$
    *(Lưu ý bắt buộc: Loại bỏ các cuốc có `duration <= 0` hoặc `trip_distance_miles <= 0`, giới hạn trần tốc độ hợp lý $\le 80\text{ mph}$ để loại bỏ nhiễu GPS).*
* **Chiều phân tích:** `Dim_RateCode`.

---

### Yêu cầu nâng cao 2: Phân tích Doanh thu Tháng 5 so với Tháng 6 (Root-Cause Analysis)
* **Mục tiêu:** Trả lời câu hỏi: *Doanh thu Tháng 5 tăng hay giảm so với Tháng 6? Đâu là nguyên nhân cơ bản thúc đẩy sự thay đổi này?*
* **Phương pháp phân rã chỉ số (Metric Decomposition):**
  $$\text{Doanh thu} = \text{Số lượng chuyến} \times \text{Doanh thu trung bình mỗi chuyến}$$
  $$\text{Doanh thu trung bình/chuyến} = f(\text{Quãng đường bình quân}, \text{Thời gian kẹt xe}, \text{Cơ cấu phụ phí Surcharge}, \text{Tỷ lệ cuốc sân bay JFK})$$
* **Kế hoạch truy vấn đối soát:**
  1. So sánh tổng doanh thu tháng 5 vs tháng 6 ở cả 2 năm (2024 và 2025).
  2. Phân tích biến động số cuốc (`Trip Count Delta`).
  3. Phân tích cơ cấu ngày trong tuần (Số lượng ngày cuối tuần trong tháng 5 vs tháng 6).
  4. Phân tích biến động cước trung bình theo dặm (`Fare per mile`).

---

### Yêu cầu nâng cao 3: Phân tích yếu tố thúc đẩy Doanh thu/Chuyến khi lượng chuyến không đổi
* **Mục tiêu:** Trả lời câu hỏi: *Khi số cuốc xe đi ngang hoặc thay đổi không đáng kể, những yếu tố nào tác động trực tiếp đến sự gia tăng doanh thu trên mỗi chuyến?*
* **Các yếu tố cấu thành doanh thu trên một chuyến Yellow Taxi:**
  1. **Khoảng cách di chuyển dài hơn:** Tăng tiền cước theo đồng hồ (`fare_amount`).
  2. **Thời gian di chuyển và dừng chờ lâu hơn:** Cước chờ khi ùn tắc đô thị ($0.70/phút).
  3. **Biến động các khoản phụ phí hành chính (Surcharges):**
     - Phụ phí ùn tắc bang NY (`congestion_surcharge` $2.50).
     - Phụ phí giờ cao điểm (`extra` $1.00 - $2.50).
     - Phí sân bay (`Airport_fee` $1.75).
     - **Đặc biệt:** Sự xuất hiện của phí khu vực trung tâm Manhattan (`cbd_congestion_fee` áp dụng trong năm 2025).
  4. **Cơ cấu loại cước dịch vụ:** Tỷ trọng các cuốc cước cố định giá cao (JFK Flat Rate: $70.00).

---

### Yêu cầu nâng cao 4: So sánh Doanh thu và Số chuyến cùng kỳ (MoM & YoY Analysis)
* **Mục tiêu:** Đánh giá tăng trưởng kinh doanh liên tục theo chu kỳ tháng liền trước (Month-over-Month) và cùng kỳ năm trước (Year-over-Year).
* **Công thức DAX / SQL:**
  - $\text{MoM Growth (Trips)} = \frac{\text{Trips}_{\text{Current Month}} - \text{Trips}_{\text{Previous Month}}}{\text{Trips}_{\text{Previous Month}}}$
  - $\text{YoY Growth (Revenue)} = \frac{\text{Revenue}_{\text{Current Year, Month}} - \text{Revenue}_{\text{Previous Year, Month}}}{\text{Revenue}_{\text{Previous Year, Month}}}$
* **Chiều phân tích:** `Dim_Date` (hỗ trợ Time Intelligence trong Power BI).

---

### Yêu cầu nâng cao 5: Thiết kế Trực quan hóa Không gian và Đa chiều (Visual Layout)
* **Mục tiêu:** Xây dựng 3 visual phân tích chuyên sâu:
  1. **Bản đồ không gian (GIS Spatial Map):** Hiển thị mật độ đón và trả khách theo 263 polygon vùng Taxi của New York City.
  2. **Bảng ma trận Doanh thu (Matrix Table):** Dòng là 5 Quận (`Manhattan, Brooklyn, Queens, Bronx, Staten Island` + `EWR/Unknown`), Cột là 12 Tháng trong năm, Giá trị là Tổng Doanh thu.
  3. **Biểu đồ xu hướng theo giờ (Hourly Trend Chart):** Đồ thị đường thể hiện biến động số cuốc và doanh thu trung bình qua 24 giờ trong ngày, phân tách giữa Ngày trong tuần (`Weekday`) và Ngày cuối tuần (`Weekend`).

---

## 4. Bảng tổng hợp Ma trận Phân tích Nghiệp vụ ➔ Chiều và Độ đo

| Mã yêu cầu | Tên yêu cầu nghiệp vụ | Fact Table | Dimensions chính liên quan | Measures cốt lõi |
| :--- | :--- | :--- | :--- | :--- |
| **BR-01** | Chuyến & Khách theo Ngày-Tháng-Năm | `Fact_Taxi_Trip` | `Dim_Date` | `Trip_Count`, `Total_Passengers` |
| **BR-02** | Doanh thu theo Vùng, Vendor & Thời gian | `Fact_Taxi_Trip` | `Dim_Location`, `Dim_Vendor`, `Dim_Date`, `Dim_Time` | `Base_Fare`, `Total_Revenue`, `Net_Revenue` |
| **BR-03** | Chuyến theo Hình thức thanh toán & Vùng | `Fact_Taxi_Trip` | `Dim_PaymentType`, `Dim_Location`, `Dim_Date` | `Trip_Count`, `Payment_Percentage` |
| **BR-04** | Lượt Đón & Trả theo Khung giờ | `Fact_Taxi_Trip` | `Dim_Time`, `Dim_Date`, `Dim_Location` | `Pickup_Count`, `Dropoff_Count` |
| **BR-05** | Nhóm khách theo Loại cước & Cự ly | `Fact_Taxi_Trip` | `Dim_PassengerGroup`, `Dim_RateCode`, `Dim_DistanceBucket` | `Trip_Count`, `Avg_Trip_Distance` |
| **BR-06** | Top N tuyến đường phổ biến & Doanh thu | `Fact_Taxi_Trip` | `Dim_Location` (Pickup & Dropoff) | `Trip_Count`, `Route_Revenue`, `Route_Rank` |
| **AR-01** | So sánh % Tip & Tốc độ theo Loại cước | `Fact_Taxi_Trip` | `Dim_RateCode`, `Dim_PaymentType` | `Avg_Tip_Percentage`, `Avg_Speed_MPH` |
| **AR-02** | Nguyên nhân biến động Doanh thu T5 vs T6 | `Fact_Taxi_Trip` | `Dim_Date`, `Dim_Location`, `Dim_Vendor` | `MoM_Revenue_Delta`, `Fare_Per_Mile` |
| **AR-03** | Yếu tố thúc đẩy Doanh thu/Chuyến | `Fact_Taxi_Trip` | `Dim_Date`, `Dim_RateCode`, Phụ phí | `Avg_Fare_Per_Trip`, `CBD_Fee_Impact` |
| **AR-04** | Tăng trưởng cùng kỳ MoM & YoY | `Fact_Taxi_Trip` | `Dim_Date` (Time Intelligence) | `MoM_Trip_Growth%`, `YoY_Revenue_Growth%` |
| **AR-05** | GIS Map, Ma trận Quận-Tháng, Xu hướng Giờ | `Fact_Taxi_Trip` | `Dim_Location`, `Dim_Date`, `Dim_Time` | `Pickup_Density`, `Monthly_Borough_Revenue` |

---

*Tài liệu này là căn cứ chính thức để thiết kế lược đồ hình sao Star Schema và đặc tả quy tắc chuyển đổi Source-to-Target Mapping trong Phase 2.*
