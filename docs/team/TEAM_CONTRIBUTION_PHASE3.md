# Bảng Phân công Công việc và Đánh giá Đóng góp — Nhóm 08 (CSC12107)

- **Môn học:** CSC12107 – Hệ thống Thông tin phục vụ Trí tuệ Kinh doanh (*Information Systems for Business Intelligence*)
- **Đề tài:** Xây dựng Hệ thống Kho dữ liệu, OLAP và Dashboard Trí tuệ Kinh doanh phân tích Dữ liệu NYC Yellow Taxi giai đoạn 2024–2025
- **Giảng viên hướng dẫn:** Cô Hồ Thị Hoàng Vy, Thầy Tiết Gia Hồng
- **Nhóm thực hiện:** Nhóm 08

## 1. Phân công Nhiệm vụ & Đánh giá Cá nhân (Tổng hợp Giai đoạn 1, 2 và 3)

| STT | MSSV | Họ và tên | Hạng mục phụ trách chính (GĐ1 · GĐ2 · GĐ3) | Mức độ hoàn thành | Tỷ lệ đóng góp |
| :---: | :---: | :--- | :--- | :---: | :---: |
| 1 | `22127107` | Nguyễn Thế Hiển | Khảo sát dữ liệu GĐ1; phân tích 13 yêu cầu nghiệp vụ (`BR-01..08`, `AR-01..05`); thiết kế kiến trúc 4 tầng DuckDB + dbt + Mage.ai; đặc tả STTM Staging → DDS; phân tích chuyên sâu AR-02, AR-03, AR-04 và tổng hợp báo cáo | 100% | 25% |
| 2 | `23127182` | Nguyễn Trường Duy | Thiết kế Star Schema DDS (`Fact_Taxi_Trip` và 7 Dimensions) và SCD Type 2 (`snap_dim_location`); triển khai dbt DDS & 7 mô hình OLAP Cube/Aggregate (công thức Weighted Tip/Speed, Clean Distance); xây dựng 9 truy vấn 5 phép toán OLAP | 100% | 25% |
| 3 | `23127192` | Nguyễn Văn Hộp | Thiết kế và triển khai tầng Staging (`stage.*`), `etl.metadata (LSET/CET)`, `etl.batch_run`, `etl.dq_rules` & `etl.dq_audit_log` (Severity 1–5); xử lý GIS (`pyshp + pyproj + shapely`, GeoJSON/TopoJSON); điều phối pipeline 9 bước Mage.ai, Idempotency SHA-256 & CRON | 100% | 25% |
| 4 | `23127328` | Nguyễn Quốc Bảo | Xây dựng bộ kiểm thử chất lượng (`98` `dbt test`, `16` kiểm tra toàn vẹn DDS, `16` luật đối soát `R01–R16`, `5` kiểm thử hồi quy); thiết kế và hiện thực Power BI Dashboard 7 trang (`20` bảng, `21` quan hệ, `96` DAX, `81` biểu đồ, `dim_date` Mark as Date Table + Time Intelligence, Drill-through, Trang 6 Audit DQ, Trang 7 Dự báo AI & Bất thường) và lớp Grounded AI (`ai/`); đóng gói `.pbip`/`.pbix` | 100% | 25% |
| | | **Tổng cộng (Nhóm 08)** | **Phối hợp rà soát chéo toàn bộ 3 giai đoạn qua Git/GitHub và hoàn thiện báo cáo tổng kết** | **100%** | **100%** |

## 2. Tự đánh giá Hiệu quả Phối hợp Toàn nhóm

| Tiêu chí đánh giá | Kết quả đạt được |
| :--- | :--- |
| **Độ phủ yêu cầu đề bài** | Hoàn thành `13/13` yêu cầu phân tích (`8` Cơ bản + `5` Nâng cao) trên toàn bộ quần thể `89.892.322` bản ghi, bổ sung đầy đủ hạng mục mở rộng Tuần 9–10 (`etl.dq_rules` động, `etl.dq_audit_log` Severity 1–5, `dbt snapshot` SCD Type 2, `dbt docs`, `dim_date` Mark as Date Table, Drill-through Trang 4 & 5, nhận định DAX động và Trang 6 Audit DQ). |
| **Tính toàn vẹn kỹ thuật** | `98/98` `dbt test` PASS, `16/16` kiểm tra toàn vẹn DDS (`0` vi phạm), `16/16` đối soát Stage ↔ DDS ↔ OLAP khớp trong ngưỡng `<= 0,01 USD` (thực đo `0,002629 USD` trên `$2.456.825.580,10`, `R15` Pickup và `R16` Dropoff lệch `0`), `5/5` kiểm thử hồi quy PASS, `TripKey` bất biến 100% qua `file_row_number=true`, `16/16` bảng Parquet↔TMDL khớp tuyệt đối. |
| **Quản lý tiến độ & mã nguồn** | Tách rõ phân hệ công việc theo mô-đun (`etl/mage_taxi`, `etl/dbt_taxi`, `olap`, `dashboards/powerbi`, `tests`, `docs`), ghim cứng phiên bản môi trường (`duckdb==2.0.1`) để chạy đồng nhất trên Windows, macOS và Docker. |
