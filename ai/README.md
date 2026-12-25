# Grounded Generative & Predictive AI Layer — NYC-Taxi-BI (Nhóm 08)

Thư mục `ai/` bổ sung **3 gói năng lực AI** chạy trực tiếp trên tầng Parquet Export (`data/exports/parquet/`) bằng **DuckDB `:memory:`** (không bao giờ giữ Single-Writer Lock trên `warehouse.duckdb` và không cho LLM tự sinh SQL):

1. **Gói 1 — In-Dashboard AI Executive Summary (`ai/generate_executive_summaries.py`):**
   - Quét một lượt duy nhất trên 18 lát cắt cố định `Năm (ALL/2024/2025) × Quận (Toàn NYC + 5 Quận)`.
   - Gọi Google Gemini (`gemini-3.5-flash-lite`) strictly grounded theo JSON KPI (hỗ trợ `--offline` deterministic fallback khi không có API key hoặc mất mạng).
   - Xuất tệp `ai_executive_summary.parquet` (nhúng vào Power BI cô lập — `0` quan hệ — đọc qua DAX `LOOKUPVALUE` trên Trang 1 & Trang 7, tự động fallback về DAX động khi lọc thêm Hãng/Tháng/Thanh toán).
2. **Gói 2 — Streamlit Grounded AI Copilot (`ai/app.py`):**
   - Ứng dụng web 4 tab: *(1) Tổng quan & Hỏi–Đáp AI*, *(2) Chẩn đoán AR-01/AR-02/AR-03*, *(3) Trợ lý Kiểm toán Audit DQ Severity 1–5*, và *(4) Dự báo 30 ngày 2026 & Ngày bất thường*.
   - Có khung kiểm toán **Anti-Hallucination Audit Trail** hiển thị nguyên văn JSON bằng chứng đã gửi cho AI và lớp phòng thủ chống Prompt Injection (`<user_question>` delimiter, allowlist tham số, giới hạn độ dài & token, tự che bí mật API key).
3. **Gói 3 — Predictive BI: Dự báo 30 ngày 2026 & Phát hiện Ngày Bất thường (`ai/forecast_and_anomaly.py`):**
   - Huấn luyện mô hình hồi quy mùa vụ có điều chuẩn (`Ridge` với thành phần điều hòa Fourier, ngày lễ Mỹ, cuối tuần và độ trễ AR `lag 1/7/14/28` + `rolling 7/28`) trên chuỗi `731` ngày `2024-01-01 → 2025-12-31`, kiểm định Backtest trên **Q4/2025 (`MAPE`, `RMSE`, `MAE`)** và dự báo **30 ngày đầu 2026 (`2026-01-01 → 2026-01-30`)** kèm dải sai số xấp xỉ 90% theo RMSE dự báo đệ quy 30 ngày.
   - Kết hợp `IsolationForest` + Z-score phần dư mùa vụ (`|Z| >= 2.2`) phát hiện các ngày biến động bất thường (chỉ gắn nhãn ngày lễ/cuối năm khi lịch xác nhận; các ngày khác ghi "chưa xác định nguyên nhân"). Doanh thu bị cờ `F04_EXTREME_TOTAL` được loại trước khi huấn luyện.
   - Xuất `ai_daily_forecast_anomaly.parquet` phục vụ trực tiếp **Trang 7 Power BI (`7. Dự báo AI & Bất thường`)** và Tab 4 Streamlit.

## Hướng dẫn chạy nhanh

```powershell
# 1. Cài đặt thư viện & cấu hình GEMINI_API_KEY trong .env (tùy chọn; để trống vẫn chạy chế độ Offline)
pip install -r requirements.txt
Copy-Item config\.env.example .env

# 2. Sinh 18 bản tóm tắt AI cho Power BI (dùng --offline nếu chưa nhập GEMINI_API_KEY)
python ai/generate_executive_summaries.py --offline
# Hoặc gọi Gemini API thật khi đã có GEMINI_API_KEY trong .env:
# python ai/generate_executive_summaries.py

# 3. Chạy mô hình ML dự báo 30 ngày 2026 & phát hiện ngày bất thường (< 10 giây)
python ai/forecast_and_anomaly.py

# 4. Mở ứng dụng Streamlit AI Copilot
streamlit run ai/app.py
```
