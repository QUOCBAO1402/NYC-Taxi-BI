# Quy tắc Xử lý Chất lượng Dữ liệu trong Kho Dữ liệu (Phase 2 Data Cleansing Rules)

Tài liệu này quy định chi tiết bộ quy tắc làm sạch dữ liệu (Data Cleansing & Filtering Policy) được áp dụng tại các tầng kiến trúc kho dữ liệu NYC Yellow Taxi, phân định giữa **Cách ly vật lý (Quarantine)**, **Gắn cờ cảnh báo (Flagging)**, và **Bộ lọc tính toán KPI (Metric Filters)**.

---

## 1. Phân cấp 3 Tầng Kiểm soát Chất lượng

```
   ┌─────────────────────────────────────────────────────────────┐
   │ 1. CÁCH LY VẬT LÝ (Hard Quarantine - Tách khỏi prepared)    │
   │    • 3 quy tắc logic bất khả kháng (3,874 dòng vi phạm)     │
   ├─────────────────────────────────────────────────────────────┤
   │ 2. GẮN CỜ CẢNH BÁO (Soft Quality Flags - Lưu vào Fact)      │
   │    • 29 cờ rà soát chất lượng (dòng vẫn nạp Fact kèm cờ)     │
   ├─────────────────────────────────────────────────────────────┤
   │ 3. BỘ LỌC CHỈ SỐ NGHIỆP VỤ (Metric-Specific KPI Filters)    │
   │    • Cột is_valid_for_kpi và điều kiện DAX/SQL cho từng KPI  │
   └─────────────────────────────────────────────────────────────┘
```

---

## 2. Chi tiết Quy tắc Xử lý

### 2.1. Quy tắc Cách ly vật lý (Quarantine Exclusions)
Các dòng này **không bao giờ nạp vào Fact Table** của DDS, mà được lưu riêng tại `stg.quarantine_tripdata`:
1. `pickup_outside_2024_2025_scope`: Thời điểm đón trước 2024-01-01 hoặc sau 2025-12-31 (59 dòng).
2. `dropoff_before_pickup`: Thời điểm trả khách xảy ra trước thời điểm đón (`dropoff < pickup`, 3.810 dòng).
3. `exact_duplicate_surplus`: Dòng trùng lặp 100% trên tất cả các cột nguồn; chỉ giữ lại dòng có `source_row_number` nhỏ nhất, dòng dư thừa chuyển vào quarantine (5 dòng).

---

### 2.2. Quy tắc Gắn cờ và Xử lý trong DDS (In-Warehouse Handling)

| Nhóm cờ cảnh báo | Số lượng phát hiện | Ý nghĩa nghiệp vụ | Chính sách xử lý tại DDS & Báo cáo |
| :--- | :--- | :--- | :--- |
| **Tiền âm (`negative_*`)** | 3.579.644 cuốc | Tranh chấp cước (`Dispute`), hoàn tiền (`Refund`), điều chỉnh kỹ thuật của nhà xe. | **Giữ nguyên số âm** trong bảng Fact để tính Doanh thu ròng (`Net Revenue`). Khi tính Doanh thu gộp hoặc vé trung bình, lọc `fare_amount_usd > 0`. |
| **Quãng đường 0 (`zero_distance`)** | 2.179.263 cuốc | Xe đón khách nhưng hủy, chờ khách tại chỗ hoặc hỏng GPS. | Giữ trong Fact để đếm số cuốc xe. **Loại trừ** khi tính khoảng cách trung bình và tốc độ. |
| **Thời lượng 0 (`zero_duration`)** | 556.004 cuốc | Cuốc xe bị hủy ngay tức thì hoặc lỗi đồng hồ. | Giữ trong Fact. **Loại trừ** khi tính thời lượng trung bình và tốc độ. |
| **Tốc độ phi lý (`speed_over_80_mph`)** | 26.945 cuốc | Nhảy tọa độ GPS hoặc lỗi ghi nhận khoảng cách. | Giữ trong Fact với cờ cảnh báo. **Loại trừ** khi tính Tốc độ trung bình (Yêu cầu nâng cao 1). |
| **Thiếu thông tin khách (`missing_passenger_count`)** | 15.703.126 cuốc | Chuyến xe tính cước tự động / Flex Fare (`payment_type = 0`). | Map `PassengerGroupKey = -1`. Khi tính `Total_Passengers`, chỉ tính trên dòng có `passenger_count IS NOT NULL`. |
| **Vùng thiếu hình học (`*_without_polygon`)** | 943.768 lượt | Mã 264 (*Unknown*) và 265 (*Outside of NYC*). | Map đúng `LocationID = 264/265` trong `Dim_Location` với `HasPolygonGeometry = 0`. Hiển thị số liệu dạng thẻ Card thay vì polygon bản đồ. |

---

## 3. Bộ lọc Nghiệp vụ Chuẩn cho từng Measure (KPI Filter Matrix)

Khi viết truy vấn SQL phân tích hoặc viết Measure trong Power BI (DAX), bắt buộc áp dụng các điều kiện lọc sau:

| Measure phân tích | Bảng Fact | Điều kiện lọc bắt buộc (Filter Condition) | Ghi chú & Rủi ro nếu không lọc |
| :--- | :--- | :--- | :--- |
| **Số lượng chuyến đi (Trip Count)** | `Fact_Taxi_Trip` | Không lọc (Đếm toàn bộ số dòng Fact) | Phản ánh chính xác 89,88 triệu cuốc xe đã phục vụ. |
| **Tổng số hành khách** | `Fact_Taxi_Trip` | `passenger_count IS NOT NULL` | Tránh ngộ nhận khách = 0 trên các chuyến thiếu dữ liệu. |
| **Tổng doanh thu cước thuần** | `Fact_Taxi_Trip` | Không lọc (hoặc `fare_amount_usd > 0` nếu tính Gross) | Bao gồm cả bù trừ hoàn phí. |
| **Tỷ lệ Tip trung bình (% Tip)** | `Fact_Taxi_Trip` | `PaymentTypeKey = 2` (Credit Card) AND `fare_amount_usd > 0` AND `tip_amount_usd >= 0` | **Bắt buộc:** Tiền mặt không ghi nhận Tip; nếu không lọc thẻ sẽ kéo tụt % tip xuống dưới 3%. |
| **Vận tốc trung bình (Avg Speed)** | `Fact_Taxi_Trip` | `trip_distance_miles > 0` AND `duration_seconds > 0` AND `speed_mph <= 80` | **Bắt buộc:** Tránh chia cho 0 và loại bỏ các chuyến có tốc độ ma (ảo). |
| **Doanh thu TB / Chuyến** | `Fact_Taxi_Trip` | `is_valid_for_kpi = 1` | Đảm bảo tính trên các cuốc xe phát sinh doanh thu thực. |
