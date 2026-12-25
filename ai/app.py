"""Package 2 — Streamlit Grounded AI Copilot for NYC Yellow Taxi BI (2024-2025).

Reads exported ZSTD Parquet files (or streams raw Parquet read-only as fallback) via
in-memory DuckDB (`:memory:`) with ZERO Single-Writer Lock on `warehouse.duckdb`.
Never allows the LLM to generate or execute SQL — all numbers are computed deterministically
and inspected via an expandable JSON Audit Trail beneath every AI answer.

Run:
    streamlit run ai/app.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ai.data_bridge import (  # noqa: E402
    BOROUGH_EN_TO_VI,
    call_gemini_grounded,
    detect_data_mode,
    get_ai_artifacts_dir,
    get_ar01_ratecode_table,
    get_ar02_ar03_diagnostics,
    get_dq_audit_summary,
    get_export_dir,
    get_monthly_series,
    get_slice_kpis,
)

st.set_page_config(
    page_title="NYC Yellow Taxi AI Copilot · Nhóm 08 (CSC12107)",
    page_icon="🚕",
    layout="wide",
)

# ------------------------------------------------------------------------------
# Cached Read-Only Queries (DuckDB :memory:, 0 Single-Writer Lock)
# ------------------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner="Đang truy vấn DuckDB OLAP...")
def cached_slice_kpis(year: int | None, month: int | None, borough: str | None, vendor: str | None) -> dict[str, Any]:
    return get_slice_kpis(year=year, month=month, borough=borough, vendor=vendor)


@st.cache_data(ttl=600, show_spinner="Đang tải chuỗi 24 tháng...")
def cached_monthly(year: int | None, borough: str | None, vendor: str | None) -> pd.DataFrame:
    return get_monthly_series(year=year, borough=borough, vendor=vendor)


@st.cache_data(ttl=600, show_spinner="Đang tải bảng AR-01...")
def cached_ar01(year: int | None, borough: str | None) -> pd.DataFrame:
    return get_ar01_ratecode_table(year=year, borough=borough)


@st.cache_data(ttl=600, show_spinner="Đang tính phân rã AR-02 & AR-03...")
def cached_ar02_ar03(borough: str | None) -> dict[str, Any]:
    return get_ar02_ar03_diagnostics(borough=borough)


@st.cache_data(ttl=600, show_spinner="Đang tải nhật ký kiểm toán DQ Severity 1-5...")
def cached_dq_audit() -> tuple[pd.DataFrame, pd.DataFrame]:
    return get_dq_audit_summary()


@st.cache_data(ttl=600)
def cached_forecast_artifacts() -> tuple[pd.DataFrame | None, dict[str, Any] | None]:
    exp_pq = get_export_dir() / "ai_daily_forecast_anomaly.parquet"
    art_pq = get_ai_artifacts_dir() / "ai_daily_forecast_anomaly.parquet"
    pq_path = exp_pq if exp_pq.exists() else (art_pq if art_pq.exists() else None)
    metrics_path = get_ai_artifacts_dir() / "forecast_metrics.json"
    df = pd.read_parquet(pq_path) if pq_path else None
    metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else None
    return df, metrics


# ------------------------------------------------------------------------------
# Sidebar Controls
# ------------------------------------------------------------------------------
st.sidebar.title("🚕 NYC Taxi AI Copilot")
st.sidebar.caption("CSC12107 · Nhóm 08 · Grounded DuckDB + Gemini")

try:
    active_mode = detect_data_mode()
    st.sidebar.success(
        "Nguồn: Parquet ZSTD Export (0 lock)"
        if active_mode == "parquet_exports"
        else "Nguồn: Stream 24 Parquet gốc (Read-Only)"
    )
except Exception as exc:
    st.error(f"Không tìm thấy dữ liệu nguồn Parquet: {exc}")
    st.stop()

yr_opt = st.sidebar.selectbox("Năm phân tích", ["Tất cả (2024–2025)", 2024, 2025])
sel_year = None if isinstance(yr_opt, str) else int(yr_opt)

mo_opt = st.sidebar.selectbox("Tháng", ["Tất cả"] + list(range(1, 13)))
sel_month = None if isinstance(mo_opt, str) else int(mo_opt)

boro_opts = ["Toàn NYC"] + list(BOROUGH_EN_TO_VI.keys())
boro_choice = st.sidebar.selectbox(
    "Quận đón (Borough)",
    boro_opts,
    format_func=lambda b: "Toàn NYC" if b == "Toàn NYC" else BOROUGH_EN_TO_VI.get(b, b),
)
sel_borough = None if boro_choice == "Toàn NYC" else boro_choice

vendor_choice = st.sidebar.selectbox("Nhà cung cấp TPEP", ["Tất cả", "VTS / Curb", "CMT", "Helix", "Myle"])
sel_vendor = None if vendor_choice == "Tất cả" else vendor_choice

has_key = bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())
offline_mode = st.sidebar.toggle(
    "Chế độ Offline an toàn (không gọi API)",
    value=not has_key,
    help="Khi bật hoặc chưa cài GEMINI_API_KEY trong .env, hệ thống trả về phân tích định lượng trực tiếp từ DuckDB.",
)
st.sidebar.caption(f"Model cấu hình: `{os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')}`")

# ------------------------------------------------------------------------------
# Header
# ------------------------------------------------------------------------------
st.title("NYC Yellow Taxi Grounded AI Copilot (2024–2025)")
st.caption(
    "Trợ lý BI định lượng chống ảo giác (Zero-Hallucination): mọi số liệu được DuckDB OLAP tính toán cố định "
    "trước khi gửi sang Gemini — tuyệt đối không để LLM tự sinh SQL."
)

tab1, tab2, tab3, tab4 = st.tabs(
    [
        "1. Tổng quan & Hỏi–Đáp AI",
        "2. Chẩn đoán AR-01 · AR-02 · AR-03",
        "3. Trợ lý Kiểm toán Audit DQ",
        "4. Dự báo 30 ngày 2026 & Bất thường",
    ]
)

# ------------------------------------------------------------------------------
# TAB 1: Executive KPIs + Free-Form Grounded Vietnamese Q&A
# ------------------------------------------------------------------------------
with tab1:
    kpis = cached_slice_kpis(sel_year, sel_month, sel_borough, sel_vendor)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Tổng số chuyến", f"{kpis['trip_count']:,}")
    c2.metric("Doanh thu thực (Net)", f"${kpis['net_revenue_usd']/1e6:,.2f}M")
    c3.metric("Doanh thu BQ/chuyến (RPT)", f"${kpis['rpt_usd']:.2f}")
    wt_tip_str = f"{kpis['weighted_tip_pct_card']:.2f}%" if kpis["weighted_tip_pct_card"] is not None else "N/A"
    c4.metric("Tip thẻ gia quyền", wt_tip_str)
    c5.metric("Tỷ lệ khuyết hành khách", f"{kpis['missing_passenger_pct']:.2f}%")

    monthly_df = cached_monthly(sel_year, sel_borough, sel_vendor)
    if not monthly_df.empty:
        st.subheader("Xu hướng Doanh thu thực (USD) & Sản lượng chuyến theo tháng")
        ch_df = monthly_df.set_index("year_month")[["net_revenue_usd", "trip_count"]]
        col_l, col_r = st.columns(2)
        with col_l:
            st.caption("Doanh thu thực (USD)")
            st.bar_chart(ch_df["net_revenue_usd"])
        with col_r:
            st.caption("Số chuyến hợp lệ")
            st.line_chart(ch_df["trip_count"])

    st.divider()
    st.subheader("Hỏi–Đáp Tiếng Việt có Grounding (Zero-Hallucination Q&A)")
    preset_questions = [
        "Tóm tắt hiệu suất vận hành, doanh thu, phí CBD 2025 và rủi ro chất lượng dữ liệu của lát cắt hiện tại.",
        "Tại sao tỷ lệ khuyết hành khách tăng mạnh và ảnh hưởng gì đến doanh thu bình quân mỗi chuyến?",
        "Đề xuất 3 hành động điều phối đội xe dựa trên cơ cấu thanh toán và tháng cao điểm hiện tại.",
    ]
    q_pick = st.selectbox("Chọn nhanh câu hỏi gợi ý", preset_questions)
    custom_q = st.text_input(
        "Hoặc nhập câu hỏi riêng (tối đa 600 ký tự):",
        value="",
        placeholder="Ví dụ: So sánh tốc độ gia quyền và tỷ lệ tip thẻ trong lát cắt đang chọn...",
    )
    final_q = custom_q.strip() or q_pick

    if st.button("Phân tích bằng AI", type="primary", key="btn_qa"):
        ctx = {
            "kpi_slice": kpis,
            "monthly_trend": monthly_df.to_dict(orient="records")[-12:] if not monthly_df.empty else [],
        }
        with st.spinner("Đang tổng hợp phân tích từ số liệu đã đối soát..."):
            ans, src_mode, model_used = call_gemini_grounded(
                final_q, ctx, system_role="executive", offline=offline_mode
            )
        st.info(ans)
        st.caption(f"Chế độ: `{src_mode}` · Model: `{model_used}`")
        with st.expander("Xem JSON bằng chứng đã gửi cho AI (Anti-Hallucination Audit Trail)"):
            st.json(ctx)

# ------------------------------------------------------------------------------
# TAB 2: AR-01 Weighted vs Unweighted + AR-02/AR-03 Diagnostics
# ------------------------------------------------------------------------------
with tab2:
    st.subheader("AR-01: Đối chiếu Tỷ lệ Tip % Gia quyền vs Không trọng số & Tốc độ Gia quyền")
    ar01_df = cached_ar01(sel_year, sel_borough)
    st.dataframe(ar01_df, width="stretch", hide_index=True)

    st.subheader("AR-02 (Phân rã Tháng 5 → Tháng 6) & AR-03 (Phí CBD 2025 vs Bẫy Ngoại lệ GPS)")
    diag = cached_ar02_ar03(sel_borough)
    if diag["ar02_may_to_june"]:
        st.dataframe(pd.DataFrame(diag["ar02_may_to_june"]), width="stretch", hide_index=True)

    c_a, c_b = st.columns(2)
    c_a.json(diag["ar03_yearly_comparison"]["2024"])
    c_b.json(diag["ar03_yearly_comparison"]["2025"])

    if st.button("AI Diễn giải Chuyên sâu AR-01 · AR-02 · AR-03", key="btn_diag"):
        diag_ctx = {"ar01_table": ar01_df.to_dict(orient="records"), "diagnostics": diag}
        with st.spinner("Đang phân tích gốc rễ..."):
            ans, src_mode, model_used = call_gemini_grounded(
                "Giải thích ngắn gọn 3 phát hiện quan trọng nhất từ AR-01 (sai lệch Tip không trọng số ở Negotiated fare), "
                "AR-02 (phân rã Tháng 5->6 gồm hiệu ứng số ngày lịch 31 vs 30) và AR-03 (phí CBD 2025 vs pha loãng Flex Fare).",
                diag_ctx,
                system_role="executive",
                offline=offline_mode,
            )
        st.success(ans)
        st.caption(f"Chế độ: `{src_mode}` · Model: `{model_used}`")
        with st.expander("Xem JSON bằng chứng chẩn đoán"):
            st.json(diag_ctx)

# ------------------------------------------------------------------------------
# TAB 3: Audit DQ Investigator (Severity 1-5 Reject vs Suspect)
# ------------------------------------------------------------------------------
with tab3:
    st.subheader("Giám sát Chất lượng Dữ liệu 10 Quy tắc Động (`etl.dq_rules` · Severity 1–5)")
    dq_df, dq_monthly = cached_dq_audit()
    rej_total = int(dq_df[dq_df["action"] == "REJECT"]["affected_rows"].sum())
    sus_total = int(dq_df[dq_df["action"] == "SUSPECT"]["affected_rows"].sum())

    m1, m2, m3 = st.columns(3)
    m1.metric("Quy tắc đang bật", f"{len(dq_df)} quy tắc (R/A/F)")
    m2.metric("Cách ly cứng (Reject Sev 4–5)", f"{rej_total:,} dòng")
    m3.metric("Lượt gắn cờ nghi ngờ (Suspect Sev 1–3)", f"{sus_total:,} lượt")

    st.dataframe(dq_df, width="stretch", hide_index=True)
    if not dq_monthly.empty:
        st.caption("Xu hướng lượt cảnh báo DQ theo từng tháng (2024–2025)")
        piv = dq_monthly.pivot_table(index="year_month", columns="action", values="affected_rows", aggfunc="sum").fillna(0)
        st.bar_chart(piv)

    if st.button("AI Kiểm toán Chất lượng Dữ liệu & Gợi ý Tinh chỉnh Quy tắc", key="btn_dq"):
        dq_ctx = {
            "dq_rules_summary": dq_df.to_dict(orient="records"),
            "reject_total_rows": rej_total,
            "suspect_flag_hits": sus_total,
        }
        with st.spinner("Đang đánh giá rủi ro chất lượng dữ liệu..."):
            ans, src_mode, model_used = call_gemini_grounded(
                "Đánh giá tình trạng chất lượng dữ liệu theo 2 nhánh Reject (Sev 4-5) và Suspect (Sev 1-3), "
                "chỉ ra 2 rủi ro lớn nhất cần ưu tiên xử lý ở nguồn và đề xuất tinh chỉnh cụ thể cho etl.dq_rules.",
                dq_ctx,
                system_role="audit",
                offline=offline_mode,
            )
        st.warning(ans)
        st.caption(f"Chế độ: `{src_mode}` · Model: `{model_used}`")
        with st.expander("Xem JSON Audit DQ đã gửi cho AI"):
            st.json(dq_ctx)

# ------------------------------------------------------------------------------
# TAB 4: Predictive BI — 30-Day 2026 Forecast & Anomaly Detection
# ------------------------------------------------------------------------------
with tab4:
    st.subheader("Dự báo Doanh thu & Sản lượng 30 ngày đầu 2026 + Phát hiện Ngày Bất thường")
    fc_df, fc_metrics = cached_forecast_artifacts()
    if fc_df is None or fc_metrics is None:
        st.warning("Chưa có dữ liệu dự báo. Chạy lệnh `python ai/forecast_and_anomaly.py` để huấn luyện mô hình (< 10 giây).")
    else:
        geo_list = list(fc_metrics["borough_metrics"].keys())
        geo_sel = st.selectbox("Chọn phạm vi địa lý dự báo", geo_list, index=0)
        gm = fc_metrics["borough_metrics"][geo_sel]

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Holdout Q4/2025 Revenue MAPE", f"{gm['revenue_q4_mape_pct']:.2f}%")
        k2.metric("Holdout Q4/2025 Trips MAPE", f"{gm['trips_q4_mape_pct']:.2f}%")
        k3.metric("Dự báo DT 30 ngày 01/2026", f"${gm['forecast_30d_revenue_usd']/1e6:,.2f}M")
        k4.metric("Số ngày bất thường phát hiện", f"{gm['anomaly_days_detected']} ngày")

        sub = fc_df[fc_df["borough"] == geo_sel].copy()
        sub["full_date"] = pd.to_datetime(sub["full_date"])
        # Plot last 120 days of 2025 + 30 days of Jan 2026 for crisp visibility
        recent = sub[sub["full_date"] >= pd.Timestamp("2025-09-01")].set_index("full_date")
        st.caption(f"So sánh Doanh thu Thực tế (09–12/2025) & Dự báo AI (01/2026) — {geo_sel}")
        st.line_chart(recent[["actual_revenue_usd", "forecast_revenue_usd"]])

        anom_tbl = (
            sub[sub["is_anomaly"]]
            .assign(abs_z=lambda d: d["anomaly_z_score"].abs())
            .sort_values("abs_z", ascending=False)
            [["full_date", "actual_revenue_usd", "forecast_revenue_usd", "actual_trips", "anomaly_z_score", "anomaly_reason"]]
            .head(15)
        )
        st.caption(f"Top ngày biến động bất thường (IsolationForest + |Z| >= 2.2) — {geo_sel}")
        st.dataframe(anom_tbl, width="stretch", hide_index=True)

        if st.button("AI Diễn giải Dự báo 01/2026 & Ngày Bất thường", key="btn_fc"):
            fc_ctx = {
                "geography": geo_sel,
                "model": fc_metrics["model"],
                "metrics": gm,
                "top_anomalies": anom_tbl.head(6).to_dict(orient="records"),
            }
            with st.spinner("Đang phân tích kết quả dự báo..."):
                ans, src_mode, model_used = call_gemini_grounded(
                    "Nhận xét độ chính xác backtest Q4/2025 (MAPE), triển vọng doanh thu & số chuyến 30 ngày đầu 2026, "
                    "và giải thích nguyên nhân các ngày bất thường nổi bật nhất.",
                    fc_ctx,
                    system_role="forecast",
                    offline=offline_mode,
                )
            st.success(ans)
            st.caption(f"Chế độ: `{src_mode}` · Model: `{model_used}`")
            with st.expander("Xem JSON dự báo đã gửi cho AI"):
                st.json(fc_ctx)
