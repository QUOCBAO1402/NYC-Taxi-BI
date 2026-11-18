# Đặc tả Thiết kế Mô hình Đa chiều DDS (Star Schema Design)

Tài liệu này đặc tả chi tiết thiết kế mô hình đa chiều (**Dimensional Data Store - DDS**) theo lược đồ hình sao (**Star Schema**) cho dữ liệu NYC Yellow Taxi 2024–2025. Thiết kế này tuân thủ các nguyên lý thiết kế kho dữ liệu của Ralph Kimball, giải quyết triệt để 11 yêu cầu phân tích kinh doanh (Basic & Advanced) của đề tài môn học **CSC12107 (HCMUS)**.

---

## 1. Tổng quan Mô hình Hình sao (Star Schema Overview)

Mô hình bao gồm **1 bảng Fact trung tâm** và **7 bảng Dimension chuẩn hóa (Conformed Dimensions)**:

```
                          ┌───────────────────────────┐
                          │         dds.Dim_Date      │
                          │ (DateKey, Year, Month,...)│
                          └─────────────┬─────────────┘
                                        │ 1:N (PickupDateKey, DropoffDateKey)
   ┌──────────────────────────┐         │         ┌──────────────────────────┐
   │       dds.Dim_Time       │         │         │      dds.Dim_Location    │
   │ (TimeKey, Hour, RushHour)├─────────┼─────────┤(LocationKey, Borough,...)│
   └────────────┬─────────────┘         │         └─────────────┬────────────┘
                │ 1:N                   │                       │ 1:N (PickupLocationKey,
                │ (PickupTimeKey,       │                       │      DropoffLocationKey)
                │  DropoffTimeKey)      ▼                       │
                │        ┌──────────────────────────────┐       │
                └───────►│      dds.Fact_Taxi_Trip      │◄──────┘
                         │ (TripKey - Surrogate PK)     │
                         │ Measures: amounts, distance, │
                         │ duration, speed, count,...   │
                ┌───────►│                              │◄──────┐
                │        └──────────────┬───────────────┘       │
                │ 1:N                   │                       │ 1:N
   ┌────────────┴─────────────┐         │         ┌─────────────┴────────────┐
   │       dds.Dim_Vendor     │         │         │    dds.Dim_PaymentType   │
   │ (VendorKey, Name, Abbr)  │         │         │ (PaymentTypeKey, Name)   │
   └──────────────────────────┘         │         └──────────────────────────┘
                                        │ 1:N
                    ┌───────────────────┴───────────────────┐
                    │                                       │
     ┌──────────────▼───────────┐            ┌──────────────▼───────────┐
     │      dds.Dim_RateCode    │            │   dds.Dim_PassengerGroup │
     │  (RateCodeKey, RateName) │            │ (PassengerGroupKey, Name)│
     └──────────────────────────┘            └──────────────────────────┘
```

---

## 2. Chi tiết Thiết kế Bảng Fact: `dds.Fact_Taxi_Trip`

* **Grain (Mức độ hạt):** Mỗi dòng đại diện cho một cuốc xe taxi đã hoàn tất tại New York City.
* **Loại Fact:** Transactional Fact Table.
* **Quy mô dự kiến:** Khoảng 89,88 triệu dòng (toàn bộ dữ liệu prepared của 2024–2025).

### Danh sách các trường trong `dds.Fact_Taxi_Trip`:

| Tên trường | Kiểu dữ liệu | Vai trò | Mô tả / Quy tắc nghiệp vụ |
| :--- | :--- | :--- | :--- |
| **TripKey** | `BIGINT IDENTITY(1,1)` | **Primary Key** | Khóa thay thế (Surrogate Key) đơn nhất cho mỗi cuốc xe. |
| **PickupDateKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_Date` (định dạng `YYYYMMDD`). |
| **DropoffDateKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_Date` (định dạng `YYYYMMDD`). |
| **PickupTimeKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_Time` (định dạng `HHMM`, 0–2359). |
| **DropoffTimeKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_Time` (định dạng `HHMM`, 0–2359). |
| **PickupLocationKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_Location` (vùng đón khách). |
| **DropoffLocationKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_Location` (vùng trả khách). |
| **VendorKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_Vendor` (nhà cung cấp TPEP). |
| **PaymentTypeKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_PaymentType` (hình thức thanh toán). |
| **RateCodeKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_RateCode` (biểu giá cước). |
| **PassengerGroupKey** | `INT` | **Foreign Key** | Khóa ngoại trỏ đến `Dim_PassengerGroup` (phân nhóm khách). |
| **passenger_count** | `TINYINT` | Measure / Fact | Số lượng hành khách được ghi nhận (NULL giữ nguyên). |
| **trip_distance_miles** | `DECIMAL(10,2)` | Measure / Fact | Quãng đường chuyến xe tính bằng dặm (mile). |
| **fare_amount_usd** | `DECIMAL(10,2)` | Measure / Fact | Tiền cước theo đồng hồ (USD); giữ lại số âm để đối soát. |
| **extra_usd** | `DECIMAL(10,2)` | Measure / Fact | Phụ phí giờ cao điểm và qua đêm (USD). |
| **mta_tax_usd** | `DECIMAL(10,2)` | Measure / Fact | Thuế MTA giao thông công cộng (USD). |
| **tip_amount_usd** | `DECIMAL(10,2)` | Measure / Fact | Tiền tip ghi nhận trên đồng hồ (chủ yếu từ thẻ tín dụng). |
| **tolls_amount_usd** | `DECIMAL(10,2)` | Measure / Fact | Phí cầu đường (USD). |
| **improvement_surcharge_usd**| `DECIMAL(10,2)` | Measure / Fact | Phụ phí cải thiện phương tiện tiếp cận (USD). |
| **congestion_surcharge_usd** | `DECIMAL(10,2)` | Measure / Fact | Phụ phí ùn tắc bang New York (USD). |
| **airport_fee_usd** | `DECIMAL(10,2)` | Measure / Fact | Phụ phí đón khách tại sân bay LaGuardia/JFK (USD). |
| **cbd_congestion_fee_usd** | `DECIMAL(10,2)` | Measure / Fact | Phí khu vực trung tâm Manhattan (USD, chỉ có từ 2025). |
| **total_amount_usd** | `DECIMAL(10,2)` | Measure / Fact | Tổng số tiền thu của cuốc xe (USD). |
| **duration_seconds** | `INT` | Derived Measure | Thời lượng chuyến xe tính bằng giây (`DATEDIFF(second, pickup, dropoff)`). |
| **duration_minutes** | `DECIMAL(10,2)` | Derived Measure | Thời lượng chuyến xe tính bằng phút (`duration_seconds / 60.0`). |
| **speed_mph** | `DECIMAL(10,2)` | Derived Measure | Vận tốc trung bình của cuốc xe (mph, dặm/giờ). |
| **store_and_forward_flag** | `CHAR(1)` | Degenerate Dim | Cờ lưu trữ rồi truyền dữ liệu ('Y', 'N', NULL). |
| **source_file** | `VARCHAR(100)` | Lineage Field | Tên tệp Parquet nguồn (ví dụ: `yellow_tripdata_2024-01.parquet`). |
| **source_row_number** | `BIGINT` | Lineage Field | Số thứ tự dòng 0-based trong tệp Parquet nguồn. |
| **quality_flags** | `VARCHAR(500)` | Audit / Filter | Danh sách cờ chất lượng ngăn cách bởi dấu gạch đứng (`|`). |
| **is_valid_for_kpi** | `BIT` | Business Flag | 1 nếu cuốc xe hợp lệ cho tính KPI; 0 nếu là cuốc âm, 0 dặm/0 phút. |

---

## 3. Chi tiết Thiết kế 7 Bảng Dimension (Conformed Dimensions)

### 3.1. `dds.Dim_Date` (Chiều Ngày)
* **Khóa chính:** `DateKey INT` (Định dạng số nguyên `YYYYMMDD`, ví dụ: `20240101`). Khóa này giúp phân vùng (partition) bảng Fact và tăng tốc phép JOIN.
* **Phạm vi dữ liệu:** Sinh đầy đủ 731 ngày từ `2024-01-01` đến `2025-12-31` (cộng thêm dòng mặc định `-1`).

| Tên trường | Kiểu dữ liệu | Ý nghĩa & Ví dụ |
| :--- | :--- | :--- |
| **DateKey** | `INT` | Khóa ngày (`20240515`, `-1` cho ngày không hợp lệ). |
| **FullDate** | `DATE` | Ngày đầy đủ (`2024-05-15`). |
| **Year** | `SMALLINT` | Năm (`2024`, `2025`). |
| **Quarter** | `TINYINT` | Quý (`1`, `2`, `3`, `4`). |
| **QuarterName** | `VARCHAR(10)` | Tên quý (`Q1/2024`, `Q2/2024`). |
| **Month** | `TINYINT` | Tháng trong năm (`1` đến `12`). |
| **MonthName** | `VARCHAR(20)` | Tên tiếng Anh/Việt (`January`, `Tháng 1`). |
| **YearMonth** | `VARCHAR(7)` | Chuỗi năm-tháng (`2024-05`). |
| **Day** | `TINYINT` | Ngày trong tháng (`1` đến `31`). |
| **DayOfWeek** | `TINYINT` | Thứ trong tuần (`1`: Chủ Nhật, `2`: Thứ Hai,...). |
| **DayName** | `VARCHAR(20)` | Tên thứ (`Monday`, `Thứ Hai`). |
| **IsWeekend** | `BIT` | Cờ cuối tuần (`1`: Thứ Bảy/Chủ Nhật, `0`: Ngày thường). |
| **IsHoliday** | `BIT` | Cờ ngày lễ chính thức của Hoa Kỳ (New Year, Memorial Day,...). |

---

### 3.2. `dds.Dim_Time` (Chiều Thời gian)
* **Khóa chính:** `TimeKey INT` (Định dạng `HHMM`, ví dụ: `0830` là 08:30 sáng, `0` là 00:00 đêm, `-1` là không xác định).
* **Số dòng:** 1.441 dòng (1.440 phút trong ngày + 1 dòng `-1`).

| Tên trường | Kiểu dữ liệu | Ý nghĩa & Ví dụ |
| :--- | :--- | :--- |
| **TimeKey** | `INT` | Khóa thời gian (`1430` cho 14:30; `-1` cho unknown). |
| **TimeValue** | `TIME(0)` | Giá trị thời gian (`14:30:00`). |
| **Hour** | `TINYINT` | Giờ trong ngày (`0` đến `23`). |
| **Minute** | `TINYINT` | Phút trong giờ (`0` đến `59`). |
| **TimeOfDay** | `VARCHAR(30)` | Khung giờ: `Early Morning (00-05)`, `Morning Rush (06-09)`, `Midday (10-15)`, `Evening Rush (16-19)`, `Night (20-23)`. |
| **IsRushHour** | `BIT` | Giờ cao điểm (`1` cho 06:00–09:59 và 16:00–19:59; `0` còn lại). |

---

### 3.3. `dds.Dim_Location` (Chiều Địa lý Vùng Taxi)
* **Khóa chính:** `LocationKey INT IDENTITY(1,1)`.
* **Khóa tự nhiên (Natural Key):** `LocationID INT` (Mã vùng TLC từ `1` đến `265`).

| Tên trường | Kiểu dữ liệu | Ý nghĩa & Ví dụ |
| :--- | :--- | :--- |
| **LocationKey** | `INT` | Khóa thay thế tự tăng. |
| **LocationID** | `INT` | Mã định danh vùng của TLC (`1` đến `265`, `-1` cho missing). |
| **Borough** | `VARCHAR(50)` | Quận hành chính (`Manhattan, Brooklyn, Queens, Bronx, Staten Island, EWR, Unknown, N/A`). |
| **Zone** | `VARCHAR(100)` | Tên phân vùng cụ thể (`Times Square, JFK Airport,...`). |
| **ServiceZone** | `VARCHAR(50)` | Vùng dịch vụ (`Yellow Zone, Boro Zone, Airports, EWR, N/A`). |
| **HasPolygonGeometry** | `BIT` | `1` nếu có polygon trên Shapefile (263 zone); `0` nếu không có hình học (Mã 264 - Unknown và 265 - Outside NYC). |

---

### 3.4. `dds.Dim_Vendor` (Chiều Nhà cung cấp TPEP)
* **Khóa chính:** `VendorKey INT IDENTITY(1,1)`.
* **Khóa tự nhiên:** `VendorID INT` (`1, 2, 6, 7`).

| Tên trường | Kiểu dữ liệu | Ý nghĩa & Ví dụ |
| :--- | :--- | :--- |
| **VendorKey** | `INT` | Khóa thay thế tự tăng. |
| **VendorID** | `INT` | Mã TLC gốc (`1, 2, 6, 7, -1`). |
| **VendorName** | `VARCHAR(100)` | Tên đầy đủ: `Creative Mobile Technologies, LLC` (1), `Curb Mobility, LLC` (2), `Myle Technologies Inc` (6), `Helix` (7). |
| **VendorAbbreviation**| `VARCHAR(20)` | Tên viết tắt đối chiếu đề bài: `CMT` (1), `VTS / Curb` (2), `Myle` (6), `Helix` (7). |

---

### 3.5. `dds.Dim_PaymentType` (Chiều Hình thức Thanh toán)
* **Khóa chính:** `PaymentTypeKey INT IDENTITY(1,1)`.
* **Khóa tự nhiên:** `PaymentTypeID INT` (`0` đến `6`).

| Tên trường | Kiểu dữ liệu | Ý nghĩa & Ví dụ |
| :--- | :--- | :--- |
| **PaymentTypeKey** | `INT` | Khóa thay thế tự tăng. |
| **PaymentTypeID** | `INT` | Mã TLC (`0: Flex Fare, 1: Credit card, 2: Cash, 3: No charge, 4: Dispute, 5: Unknown, 6: Voided trip, -1: Missing`). |
| **PaymentTypeName** | `VARCHAR(50)` | Nhãn hiển thị trực quan cho báo cáo. |
| **IsDigitalPayment**| `BIT` | `1` nếu là Thẻ tín dụng/Flex Fare số hóa; `0` nếu là Tiền mặt/Không thu phí. |

---

### 3.6. `dds.Dim_RateCode` (Chiều Biểu giá Cước)
* **Khóa chính:** `RateCodeKey INT IDENTITY(1,1)`.
* **Khóa tự nhiên:** `RateCodeID INT` (`1` đến `6`, `99`).

| Tên trường | Kiểu dữ liệu | Ý nghĩa & Ví dụ |
| :--- | :--- | :--- |
| **RateCodeKey** | `INT` | Khóa thay thế tự tăng. |
| **RateCodeID** | `INT` | Mã TLC (`1: Standard, 2: JFK, 3: Newark, 4: Nassau/Westchester, 5: Negotiated, 6: Group ride, 99: Special/Null, -1: Missing`). |
| **RateCodeName** | `VARCHAR(100)` | Tên biểu cước hiển thị. |
| **IsFlatRate** | `BIT` | `1` nếu là cước cố định (JFK); `0` nếu là cước theo đồng hồ. |

---

### 3.7. `dds.Dim_PassengerGroup` (Chiều Phân nhóm Hành khách)
* **Khóa chính:** `PassengerGroupKey INT IDENTITY(1,1)`.

| Tên trường | Kiểu dữ liệu | Ý nghĩa & Quy tắc |
| :--- | :--- | :--- |
| **PassengerGroupKey** | `INT` | Khóa thay thế tự tăng. |
| **GroupCode** | `VARCHAR(30)` | Mã nhóm (`solo, group_2_4, group_5_plus, zero_or_unspecified, missing, out_of_range`). |
| **GroupName** | `VARCHAR(50)` | Tên hiển thị (`1 Hành khách (Solo)`, `Nhóm 2–4 người`, `Nhóm từ 5 người trở lên`, `Không ghi nhận`,...). |
| **MinPassengers** | `TINYINT` | Cận dưới số khách (1 cho solo, 2 cho nhóm 2-4, 5 cho nhóm 5+). |
| **MaxPassengers** | `TINYINT` | Cận trên số khách (1 cho solo, 4 cho nhóm 2-4, 99 cho nhóm 5+). |

---

## 4. Chính sách Xử lý Dòng Mặc định (Unknown Record Policy)

Để đảm bảo toàn vẹn dữ liệu và loại trừ triệt để tình trạng mất dữ liệu khi `JOIN` trong SQL hoặc Power BI:
- **Tất cả 7 bảng Dimension đều chứa một dòng mặc định với Khóa mang giá trị `-1`**:
  + `DateKey = -1`: Ngày không xác định (`1900-01-01`).
  + `TimeKey = -1`: Giờ không xác định (`00:00:00`).
  + `LocationKey / LocationID = -1`: Vùng không xác định (`Unknown Location`).
  + `VendorKey / VendorID = -1`: Nhà cung cấp chưa rõ (`Unknown Vendor`).
  + `PaymentTypeKey / PaymentTypeID = -1`: Phương thức chưa rõ (`Unspecified`).
  + `RateCodeKey / RateCodeID = -1`: Biểu giá chưa rõ (`Unspecified Rate`).
  + `PassengerGroupKey = -1`: Nhóm khách chưa rõ (`Missing / Unrecorded`).
- Trong quá trình ETL từ Staging vào Fact, nếu bất kỳ cột khóa ngoại nào có giá trị `NULL` hoặc giá trị không tìm thấy trong Dimension, hệ thống sẽ tự động gán giá trị `-1`.

---

*Tài liệu này là đặc tả chuẩn xác để sinh mã nguồn SQL DDL trong các bước tiếp theo.*
