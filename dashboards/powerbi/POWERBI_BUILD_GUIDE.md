# Hướng dẫn Mở, Làm mới và Kiểm chứng Power BI Dashboard (Nhóm 08)

Tài liệu này hướng dẫn sử dụng bộ Dashboard hoàn chỉnh gồm **5 trang / 49 biểu đồ / 51 chỉ số DAX tiếng Việt**, đáp ứng đầy đủ **13/13 yêu cầu** (`8` Yêu cầu Cơ bản `BR-01..BR-08` + `5` Yêu cầu Nâng cao `AR-01..AR-05`) trên toàn bộ **89.888.448 chuyến hợp lệ (2024–2025)**.

---

## 1. Hai cách mở Dashboard trên Power BI Desktop

### Cách 1 — Mở xem trực tiếp (khuyến nghị khi chấm bài / trình bày)
- Mở trực tiếp tệp [NYC_Taxi_BI_Nhom08.pbix](NYC_Taxi_BI_Nhom08.pbix) (`~23,7 MB`) bằng **Power BI Desktop**.
- Toàn bộ mô hình dữ liệu (`11` bảng, `8` quan hệ, `51` chỉ số DAX) và dữ liệu tổng hợp OLAP đã được nạp sẵn, không cần thiết lập lại đường dẫn cục bộ.

### Cách 2 — Mở dạng dự án mã nguồn (`.pbip`) để chỉnh sửa hoặc làm mới dữ liệu
1. Bảo đảm đã chạy `etl/python/run_phase3_etl.py` để tạo đủ 16 tệp Parquet/GeoJSON trong `data/exports/parquet/`.
2. Mở tệp [NYC_Taxi_BI_Nhom08.pbip](NYC_Taxi_BI_Nhom08.pbip) bằng **Power BI Desktop**.
3. Nếu đường dẫn thư mục dự án khác máy gốc, vào **Home → Transform data → Edit parameters** và cập nhật tham số `ExportFolderPath` trỏ tới thư mục `data\exports\parquet` trên máy của bạn → bấm **Apply changes / Refresh**.

> **Lưu ý để hiển thị Bản đồ GIS ở Trang 2:**
> Nếu Power BI Desktop báo *"Map and filled map visuals are disabled"*, bật 1 lần tại:
> **`File → Options and settings → Options → Global → Security`** → tích **`Use Map and Filled Map visuals`** → bấm **OK** và mở lại tệp.

---

## 2. Cấu trúc 5 trang Dashboard & Ánh xạ 13 Yêu cầu

| Trang | Tên hiển thị trong Power BI | Trực quan chính | Yêu cầu đáp ứng |
|---|---|---|---|
| **Trang 1** | `1. Tổng quan vận hành` | 5 bộ lọc (Năm, Tháng, Quận đón, Nhà cung cấp, Thanh toán); 5 thẻ KPI; Biểu đồ cột–đường 24 tháng (Drill-down `Năm → Quý–Năm → Tháng–Năm`); Donut 4 nhà cung cấp; Bảng xếp hạng tuyến đường đón→trả; Thanh ngang doanh thu theo quận | `BR-01`, `BR-02`, `BR-06`, `BR-08` |
| **Trang 2** | `2. Bản đồ GIS & Thời gian` | Bộ lọc Năm, Tháng, Vai trò (`Đón khách / Trả khách`); Thẻ KPI vùng ngoài bản đồ (Mã 264 & 265 = `249K`); Bản đồ mật độ 263 khu vực NYC; Ma trận doanh thu `Quận × 12 tháng`; Đường 24 giờ `Ngày thường vs Cuối tuần`; Ma trận `Thứ × 5 khung giờ` | `BR-04`, `BR-08`, `AR-05` |
| **Trang 3** | `3. Thanh toán & Dịch vụ` | Bộ lọc Năm, Tháng, Quận đón, Biểu giá cước; Cột chồng 100% cơ cấu thanh toán 24 tháng; Ma trận `Nhóm hành khách × 6 mức cự ly`; Cột–đường `% Tip (thẻ) & Tốc độ TB` theo 4 biểu giá chính; Bảng minh bạch quy mô mẫu trên toàn bộ 8 biểu giá | `BR-03`, `BR-05`, `BR-08`, `AR-01` |
| **Trang 4** | `4. Phân tích chuyên sâu` | Bộ lọc Năm (`2024/2025`), Quận đón; Biểu đồ Thác nước (`Waterfall`) phân rã biến động `Tháng 5 → Tháng 6`; Cột chồng cấu phần USD/chuyến `2024 vs 2025` (nổi bật `Phí CBD mới (2025)`); Bảng 7 cột tăng trưởng `MoM & YoY` cho cả Số chuyến & Doanh thu (kỳ thiếu ghi rõ `"Chưa có dữ liệu"`); Khung Diễn giải định lượng trọng tâm | `AR-02`, `AR-03`, `AR-04` |
| **Trang 5** | `5. Doanh thu Ngày & Giờ` | 5 bộ lọc (Năm, Tháng, Quận đón, Nhà cung cấp, Giờ 0–23h); Đường diễn biến doanh thu theo từng ngày; Cột chồng doanh thu theo 24 giờ; Bảng tra cứu chi tiết `Quận × Khu vực đón × Nhà cung cấp × Giờ` | `BR-02`, `BR-07` |

---

## 3. Số liệu đối soát chuẩn (không lọc)

| Chỉ tiêu | Giá trị đối soát (DuckDB = Power BI) |
|---|---|
| Tổng số chuyến hợp lệ | `89,888,448` (`90M`) |
| Tổng doanh thu thực (Net) | `$2,456,825,580.10` (`$2.46bn`) |
| Tổng hành khách ghi nhận | `97,533,859` (`98M`) |
| Doanh thu bình quân mỗi chuyến | `$27.33` |
| Tỷ lệ khuyết hành khách | `17.47%` |
| Lượt đón ngoài bản đồ (Mã 264 & 265) | `249,001` (`249K`) |

Danh mục công thức DAX tham chiếu đầy đủ nằm tại [../dax/nyc_taxi_measures.dax](../dax/nyc_taxi_measures.dax), giao diện sử dụng theme chuẩn hóa [NYC_Taxi_Executive_Theme.json](NYC_Taxi_BI_Nhom08.Report/StaticResources/RegisteredResources/NYC_Taxi_Executive_Theme.json).
