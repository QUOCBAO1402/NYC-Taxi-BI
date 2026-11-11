# Chạy lại khảo sát giai đoạn 1

Mọi lệnh chạy từ gốc `NYC-Taxi-BI`. Python chỉ đọc dữ liệu nguồn. Kết quả tổng hợp được ghi lại trong `evidence/`, từ điển trong `metadata/data-dictionary/`, hình trong `figures/`; không ghi đè bìa `report.docx`.

## Môi trường

Dùng Python 3.12 và các thư viện trong `etl/python/requirements-profiling.txt`. Có thể tạo môi trường riêng rồi cài requirements; không cài vào môi trường hệ thống dùng chung. Lần khảo sát này dùng Python 3.12.14 cùng thư viện tạm trong `tmp/phase1/deps/`; các script tự nhận vị trí đó nếu còn tồn tại. Thư mục `tmp/` không được theo dõi Git.

## Trình tự

```powershell
python etl/python/profile_sources.py
python etl/python/profile_supplement.py
python scripts/profile_amount_diagnostics.py
python tests/data-quality/verify_phase1.py
python scripts/build_phase1_report.py
```

`profile_sources.py` chạy toàn bộ 89.892.322 dòng. Phép nhóm trùng chính xác dùng dữ liệu tạm trên đĩa; cần dự phòng ít nhất khoảng 30 GB đĩa trống và đủ RAM cho giới hạn bộ nhớ đã cấu hình. Thời gian phụ thuộc phần cứng. Không cần SQL Server hay SSIS. Bằng chứng được ghi lại khi chạy lại; giữ một bản kết quả cũ nếu cần đối chiếu nhiều lần chạy.

## Báo cáo Word và mục lục

`build_phase1_report.py` dựng file mới từ bìa gốc, tạo trường TOC và PAGE. Sau đó chạy `scripts/cache_phase1_toc.py` với đường dẫn PDF QA được render từ phiên bản hiện tại để điền kết quả mục lục. Cần render lại sau khi điền; nếu số trang thay đổi, chạy lại bước cache và render đến khi ổn định. Không dùng PDF từ phiên bản cũ để chốt mục lục.

Có thể cập nhật mục lục trong Microsoft Word bằng chuột phải vào mục lục, chọn cập nhật toàn bộ. Nếu sửa nội dung sau khi bàn giao, cần cập nhật lại mục lục và kiểm tra số trang.

Phần phân công và đánh giá thành viên được để trống theo yêu cầu chủ dự án. Không suy diễn đóng góp từ thứ tự tên trên bìa.
