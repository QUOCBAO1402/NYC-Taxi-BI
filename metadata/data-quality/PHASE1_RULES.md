# Quy tắc khảo sát giai đoạn 1

Các quy tắc dưới đây dùng để đo chất lượng dữ liệu thô, chưa áp dụng sửa hoặc xóa dữ liệu. Biểu thức SQL, số đếm và mẫu số chi tiết nằm tại `docs/reports/phase-01-profiling/evidence/quality_rules.csv`.

| Nhóm | Cách kiểm tra | Cách diễn giải |
|---|---|---|
| Thiếu | Đếm NULL của từng cột thực có trong schema | Phân biệt không có cột với NULL, 0 và nhãn N/A |
| Thời gian | Ngoài tháng file hoặc ngoài 2024–2025; trả trước đón; thời lượng 0 | Cần kiểm tra nguồn và ranh giới tháng; không ép ngày về tháng file |
| Vùng | Mã không thuộc lookup; mã 264–265; thiếu polygon | Khóa tham chiếu sai khác với mã đặc biệt có lookup nhưng thiếu hình học |
| Danh mục | Vendor 1/2/6/7; payment 0–6; rate 1–6/99; cờ Y/N | NULL kiểm tra riêng; RatecodeID 99 vẫn là trạng thái chưa rõ |
| Khoảng cách | Âm, bằng 0, trên 100 mile | Ngưỡng lớn chỉ phục vụ rà soát |
| Thời lượng | Trên 180 phút | Ngưỡng do nhóm đề xuất, không phải điều kiện loại dòng |
| Tốc độ | Trên 80 mph khi khoảng cách và thời lượng dương | Không chia cho thời lượng 0/âm |
| Tiền | Âm, tổng bằng 0, tổng trên 500 USD | Chưa xác định nguyên nhân hoàn/hủy/điều chỉnh; không tự loại |
| Phần dư tiền | Tổng tiền trừ tổng các thành phần, chỉ trên dòng đầy đủ; chênh trên 0,010001 USD | Phép chẩn đoán; có thể có khác biệt quy ước phụ thu theo vendor; không tính lại total_amount |
| Hành khách | 0, thiếu hoặc ngoài 0–6 | Không tự điền 1; chưa coi mọi nhóm ngoài khoảng là sai |
| IQR | Q1 − 1,5 IQR và Q3 + 1,5 IQR theo biến/tháng | Cờ thống kê, không phải lỗi đã xác minh |
| Trùng hoàn toàn | GROUP BY tất cả cột nguồn, so sánh toàn tập ghép theo tên | Phân biệt nhóm trùng, dòng tham gia và dòng dư |
| Khóa ứng viên | Nhóm theo vendor, thời điểm đón/trả, vùng đón/trả | Cùng khóa ứng viên có thể khác trường khác; không tự loại trùng |

Không cộng các số đếm quy tắc riêng vì chúng có thể giao nhau. `critical_review_union` dùng OR cho một tập điều kiện được ghi trong biểu thức; chưa phải tập tất cả bất thường và không phải tỷ lệ phải xóa.

Các ngưỡng 100 mile, 180 phút, 80 mph và 500 USD là lựa chọn khảo sát ban đầu của nhóm. Cần duyệt lại theo nhu cầu phân tích trước khi triển khai ETL. Danh mục mã tham chiếu TLC ngày 18/03/2025; không đồng nhất NULL với mã 99 hoặc payment_type 0.
