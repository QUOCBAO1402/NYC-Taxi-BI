"""Render the Phase 3 Final Report Markdown into a standalone, print-ready A4 + interactive
FIT-HCMUS academic HTML document with zero external CDN dependencies and crisp inline SVG charts.

Usage:
    .venv/bin/python scripts/render_phase3_report_html.py
"""
from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "docs" / "reports" / "phase-03-final"
MD_PATH = REPORT_DIR / "Nhom08_22127107_23127182_23127192_22127328.md"
HTML_PATH = REPORT_DIR / "Nhom08_22127107_23127182_23127192_22127328.html"


# ------------------------------------------------------------------------------
# Crisp Inline SVG Charts Grounded 100% in Verified Full 89.89M DuckDB Numbers
# ------------------------------------------------------------------------------
def svg_dq_audit_severity() -> str:
    rows = [
        ("F03 · Khuyết số khách (Sev 1)", 15701366, "#3B82F6", "Suspect"),
        ("A03 · Cự ly <= 0 dặm (Sev 2)", 2179249, "#F59E0B", "Suspect"),
        ("F01 · Tổng tiền <= 0 USD (Sev 2)", 1594801, "#F59E0B", "Suspect"),
        ("F02 · Số khách = 0 (Sev 1)", 661400, "#3B82F6", "Suspect"),
        ("A01 · Tốc độ > 80 mph (Sev 3)", 26943, "#EA580C", "Suspect"),
        ("A02 · Cự ly > 100 dặm (Sev 3)", 4483, "#EA580C", "Suspect"),
        ("R01–R03 · Cách ly cứng (Sev 4–5)", 3874, "#DC2626", "Reject"),
    ]
    # Use log10 scale bar width so both 15.7M and 3,874 remain legible & proportional to order of magnitude
    import math
    max_log = math.log10(20_000_000)
    bar_x = 245
    bar_max_w = 430
    row_h = 34
    h = 70 + len(rows) * row_h + 24
    parts = [
        f'<svg viewBox="0 0 820 {h}" class="chart-svg" role="img" aria-label="Phân bố kiểm toán DQ Severity 1-5">',
        '<rect width="820" height="100%" fill="#FFFFFF" rx="8"/>',
        '<text x="20" y="28" font-size="14" font-weight="700" fill="#1B365D">Phân bố Quy mô Phát hiện theo Thang Severity 1–5 (Thang log10 · 89,89 triệu dòng)</text>',
        '<text x="20" y="46" font-size="11" fill="#4B5563">Tách bạch nhánh Cách ly cứng (Reject Sev 4–5 = 3.874 dòng) và 6 cờ Cảnh báo giữ lại DW (Suspect Sev 1–3)</text>',
    ]
    for idx, (label, val, color, act) in enumerate(rows):
        y = 66 + idx * row_h
        w = max(12.0, (math.log10(max(val, 10)) / max_log) * bar_max_w)
        parts.append(f'<text x="{bar_x - 10}" y="{y + 17}" text-anchor="end" font-size="11.5" fill="#1F2937">{html.escape(label)}</text>')
        parts.append(f'<rect x="{bar_x}" y="{y + 3}" width="{bar_max_w}" height="20" rx="4" fill="#F1F5F9"/>')
        parts.append(f'<rect x="{bar_x}" y="{y + 3}" width="{w:.1f}" height="20" rx="4" fill="{color}"/>')
        val_txt = f"{val:,}".replace(",", ".") + f" ({act})"
        parts.append(f'<text x="{bar_x + w + 8:.1f}" y="{y + 17}" font-size="11" font-weight="600" fill="#111827">{val_txt}</text>')
    parts.append("</svg>")
    return (
        '<figure class="report-figure svg-figure">'
        + "\n".join(parts)
        + '<figcaption><em>Hình 3.2: Biểu đồ quy mô kiểm toán chất lượng dữ liệu hai nhánh Reject (Severity 4–5) và Suspect (Severity 1–3) trên 89.892.322 bản ghi.</em></figcaption>'
        + "</figure>"
    )


def svg_ar01_tip_comparison() -> str:
    # Compare Weighted Tip % vs Median Tip % vs Unweighted Mean across 5 main RateCodes
    items = [
        ("Standard rate", 23.70, 26.61, 26.02),
        ("JFK Flat Rate", 20.03, 23.13, 20.03),
        ("Newark", 19.39, 23.31, 19.69),
        ("Nassau / Westch.", 15.02, 20.42, 16.21),
        ("Negotiated fare*", 14.94, 20.23, 136.44),
    ]
    w, h = 820, 310
    plot_x, plot_y, plot_w, plot_h = 62, 68, 730, 175
    max_y = 40.0  # Cap axis at 40% and annotate 136.44% overflow break cleanly
    group_w = plot_w / len(items)
    bar_w = 32
    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="So sánh Tip % AR-01">',
        f'<rect width="{w}" height="{h}" fill="#FFFFFF" rx="8"/>',
        '<text x="20" y="26" font-size="14" font-weight="700" fill="#1B365D">AR-01: So sánh Tỷ lệ Tip % Gia quyền, Trung vị và Không trọng số (Giao dịch Thẻ tín dụng)</text>',
        # Legend
        '<rect x="20" y="38" width="12" height="12" rx="2" fill="#1B365D"/><text x="38" y="48" font-size="11" fill="#1F2937">Tip % Gia quyền (SUM tip / SUM fare)</text>',
        '<rect x="265" y="38" width="12" height="12" rx="2" fill="#0F766E"/><text x="283" y="48" font-size="11" fill="#1F2937">Trung vị Tip % (PERCENTILE_CONT 0.5)</text>',
        '<rect x="520" y="38" width="12" height="12" rx="2" fill="#DC2626" opacity="0.82"/><text x="538" y="48" font-size="11" fill="#1F2937">Không trọng số cũ (dễ méo ngoại lệ)</text>',
    ]
    # Gridlines
    for tick in [0, 10, 20, 30, 40]:
        gy = plot_y + plot_h - (tick / max_y) * plot_h
        parts.append(f'<line x1="{plot_x}" y1="{gy:.1f}" x2="{plot_x + plot_w}" y2="{gy:.1f}" stroke="#E5E7EB" stroke-dasharray="3,3"/>')
        parts.append(f'<text x="{plot_x - 8}" y="{gy + 4:.1f}" text-anchor="end" font-size="10.5" fill="#6B7280">{tick}%</text>')
    parts.append(f'<line x1="{plot_x}" y1="{plot_y + plot_h}" x2="{plot_x + plot_w}" y2="{plot_y + plot_h}" stroke="#9CA3AF"/>')

    for i, (lbl, wt, med, unw) in enumerate(items):
        gx = plot_x + i * group_w + (group_w - 3 * bar_w - 12) / 2
        for j, (val, col) in enumerate([(wt, "#1B365D"), (med, "#0F766E"), (unw, "#DC2626")]):
            bx = gx + j * (bar_w + 6)
            capped = min(val, max_y)
            bh = (capped / max_y) * plot_h
            by = plot_y + plot_h - bh
            opacity = ' opacity="0.82"' if j == 2 else ""
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w}" height="{bh:.1f}" rx="3" fill="{col}"{opacity}/>')
            val_lbl = f"{val:.1f}%" if val < 100 else "136,4%!"
            lbl_col = "#B91C1C" if val > 100 else "#111827"
            parts.append(f'<text x="{bx + bar_w/2:.1f}" y="{by - 5:.1f}" text-anchor="middle" font-size="10" font-weight="700" fill="{lbl_col}">{val_lbl}</text>')
            if val > max_y:
                # Visual axis-break zig-zag mark
                parts.append(f'<line x1="{bx - 2:.1f}" y1="{by + 16:.1f}" x2="{bx + bar_w + 2:.1f}" y2="{by + 12:.1f}" stroke="#FFFFFF" stroke-width="3"/>')
        parts.append(f'<text x="{plot_x + i * group_w + group_w/2:.1f}" y="{plot_y + plot_h + 18}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#1F2937">{lbl}</text>')

    parts.append('<text x="20" y="295" font-size="10.5" fill="#6B7280">*Ghi chú: Nhóm Negotiated fare bị đẩy lên 136,44% ở công thức không trọng số do các cuốc fare = $0,01–$1; công thức gia quyền đưa về đúng 14,94% (Trung vị 20,23%).</text>')
    parts.append("</svg>")
    return (
        '<figure class="report-figure svg-figure">'
        + "\n".join(parts)
        + '<figcaption><em>Hình 4.1: Đối chiếu Tỷ lệ Tip % gia quyền, Trung vị và Không trọng số trên 5 biểu giá cước chủ đạo (AR-01).</em></figcaption>'
        + "</figure>"
    )


def svg_ar02_waterfall_2025() -> str:
    # Waterfall May 2025 -> June 2025 ($M)
    # 123.43 -> -7.23 (Volume) -> +2.33 (Price/RPT) -> -0.14 (Interaction) -> 118.39
    w, h = 820, 295
    plot_x, plot_y, plot_w, plot_h = 66, 62, 720, 175
    min_y, max_y = 105.0, 128.0
    def sy(v: float) -> float:
        return plot_y + plot_h - ((v - min_y) / (max_y - min_y)) * plot_h

    bars = [
        ("Doanh thu T5/2025", 105.0, 123.43, "#1B365D", "$123,43M"),
        ("Hiệu ứng Sản lượng", 116.20, 123.43, "#DC2626", "-$7,23M"),
        ("Hiệu ứng Giá (RPT)", 116.20, 118.52, "#15803D", "+$2,33M"),
        ("Tương tác", 118.39, 118.52, "#D97706", "-$0,14M"),
        ("Doanh thu T6/2025", 105.0, 118.39, "#1B365D", "$118,39M"),
    ]
    step_w = plot_w / len(bars)
    bw = 86
    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="Waterfall AR-02 T5 sang T6 năm 2025">',
        f'<rect width="{w}" height="{h}" fill="#FFFFFF" rx="8"/>',
        '<text x="20" y="26" font-size="14" font-weight="700" fill="#1B365D">AR-02: Biểu đồ Thác nước Phân rã Biến động Doanh thu Tháng 5 → Tháng 6/2025 (Triệu USD)</text>',
        '<text x="20" y="44" font-size="11" fill="#4B5563">Tổng chênh lệch -$5,04M (-4,08%) = Sản lượng -$7,23M + Giá/chuyến +$2,33M + Tương tác -$0,14M (T5 có 31 ngày vs T6 có 30 ngày)</text>',
    ]
    for tick in [105, 110, 115, 120, 125]:
        gy = sy(tick)
        parts.append(f'<line x1="{plot_x}" y1="{gy:.1f}" x2="{plot_x + plot_w}" y2="{gy:.1f}" stroke="#E5E7EB" stroke-dasharray="3,3"/>')
        parts.append(f'<text x="{plot_x - 8}" y="{gy + 4:.1f}" text-anchor="end" font-size="10.5" fill="#6B7280">${tick}M</text>')

    connectors = [(0, 123.43), (1, 116.20), (2, 118.52), (3, 118.39)]
    for idx, level in connectors:
        x1 = plot_x + idx * step_w + (step_w + bw) / 2
        x2 = plot_x + (idx + 1) * step_w + (step_w - bw) / 2
        yl = sy(level)
        parts.append(f'<line x1="{x1:.1f}" y1="{yl:.1f}" x2="{x2:.1f}" y2="{yl:.1f}" stroke="#94A3B8" stroke-dasharray="4,3"/>')

    for idx, (lbl, y0, y1, col, txt) in enumerate(bars):
        bx = plot_x + idx * step_w + (step_w - bw) / 2
        top = sy(max(y0, y1))
        bot = sy(min(y0, y1))
        bh = max(4.0, bot - top)
        parts.append(f'<rect x="{bx:.1f}" y="{top:.1f}" width="{bw}" height="{bh:.1f}" rx="4" fill="{col}"/>')
        parts.append(f'<text x="{bx + bw/2:.1f}" y="{top - 6:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{col}">{txt}</text>')
        parts.append(f'<text x="{bx + bw/2:.1f}" y="{plot_y + plot_h + 19}" text-anchor="middle" font-size="11" font-weight="600" fill="#1F2937">{lbl}</text>')

    parts.append('<text x="20" y="282" font-size="10.5" fill="#6B7280">Lưu ý: Trục tung cắt từ $105M để phóng đại rõ biên độ phân rã; sau chuẩn hóa số ngày lịch, doanh thu/ngày T5 → T6/2025 chỉ giảm -0,89%.</text>')
    parts.append("</svg>")
    return (
        '<figure class="report-figure svg-figure">'
        + "\n".join(parts)
        + '<figcaption><em>Hình 4.2: Biểu đồ thác nước phân rã biến động doanh thu Tháng 5 sang Tháng 6 năm 2025 theo ba hiệu ứng (AR-02).</em></figcaption>'
        + "</figure>"
    )


def svg_ar03_rpt_and_gps() -> str:
    # Left panel: RPT components delta (2025 - 2024); Right panel: Clean vs Raw GPS distance
    w, h = 820, 290
    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="Phân rã AR-03 và Ngoại lệ GPS">',
        f'<rect width="{w}" height="{h}" fill="#FFFFFF" rx="8"/>',
        '<text x="20" y="26" font-size="14" font-weight="700" fill="#1B365D">AR-03: Biến động Cấu phần RPT (2025 − 2024) và Đối chiếu Cự ly Sạch so với Cự ly Nhiễu GPS</text>',
        # Left panel: Diverging bar of RPT component deltas
        '<text x="20" y="50" font-size="12" font-weight="700" fill="#374151">A. Chênh lệch USD/chuyến (2025 − 2024)</text>',
    ]
    deltas = [
        ("Phí CBD mới 2025", +0.5295, "#15803D"),
        ("Cước gốc (fare)", -0.8489, "#DC2626"),
        ("Tiền tip", -0.4656, "#DC2626"),
        ("Phụ phí tắc nghẽn NY", -0.3475, "#EA580C"),
        ("Phụ phí cao điểm", -0.2216, "#EA580C"),
        ("Cầu đường & Sân bay", -0.0845, "#F59E0B"),
    ]
    zero_x = 305
    scale = 145.0  # px per $1
    parts.append(f'<line x1="{zero_x}" y1="62" x2="{zero_x}" y2="256" stroke="#64748B" stroke-width="1.2"/>')
    for idx, (lbl, val, col) in enumerate(deltas):
        y = 70 + idx * 30
        bw = abs(val) * scale
        bx = zero_x if val >= 0 else zero_x - bw
        parts.append(f'<text x="165" y="{y + 15}" text-anchor="end" font-size="11" fill="#1F2937">{lbl}</text>')
        parts.append(f'<rect x="{bx:.1f}" y="{y + 2}" width="{bw:.1f}" height="18" rx="3" fill="{col}"/>')
        sign = "+" if val >= 0 else ""
        tx = bx + bw + 6 if val >= 0 else bx - 6
        anch = "start" if val >= 0 else "end"
        parts.append(f'<text x="{tx:.1f}" y="{y + 15}" text-anchor="{anch}" font-size="10.5" font-weight="700" fill="{col}">{sign}${val:.2f}</text>')

    # Divider
    parts.append('<line x1="468" y1="42" x2="468" y2="262" stroke="#E2E8F0"/>')
    # Right panel: Clean vs Raw GPS distance
    parts.append('<text x="490" y="50" font-size="12" font-weight="700" fill="#374151">B. Cự ly TB: Sạch (&lt;=80 mph) vs Nhiễu GPS</text>')
    dist_groups = [
        ("Cự ly Sạch (+2,51%)", 3.43, 3.51, "#0F766E", "#14B8A6"),
        ("Cự ly Thô (+37,52%!)", 4.98, 6.84, "#94A3B8", "#DC2626"),
    ]
    base_y = 232
    max_d = 8.0
    ph = 152.0
    for gi, (glbl, d24, d25, c24, c25) in enumerate(dist_groups):
        gx = 520 + gi * 150
        for bi, (dv, col, yr) in enumerate([(d24, c24, "2024"), (d25, c25, "2025")]):
            bx = gx + bi * 54
            bh = (dv / max_d) * ph
            by = base_y - bh
            parts.append(f'<rect x="{bx}" y="{by:.1f}" width="42" height="{bh:.1f}" rx="4" fill="{col}"/>')
            parts.append(f'<text x="{bx + 21}" y="{by - 6:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{col}">{dv:.2f} mi</text>')
            parts.append(f'<text x="{bx + 21}" y="{base_y + 15}" text-anchor="middle" font-size="10.5" fill="#4B5563">{yr}</text>')
        parts.append(f'<text x="{gx + 48}" y="{base_y + 32}" text-anchor="middle" font-size="11" font-weight="700" fill="#1F2937">{glbl}</text>')
    parts.append(f'<line x1="490" y1="{base_y}" x2="800" y2="{base_y}" stroke="#9CA3AF"/>')
    parts.append("</svg>")
    return (
        '<figure class="report-figure svg-figure">'
        + "\n".join(parts)
        + '<figcaption><em>Hình 4.3: Phân rã biến động cấu phần RPT (2025 so với 2024) và đối chiếu bẫy ngoại lệ GPS giữa cự ly sạch và cự ly thô (AR-03).</em></figcaption>'
        + "</figure>"
    )


# ------------------------------------------------------------------------------
# Lightweight Zero-Dependency Markdown -> Semantic FIT-HCMUS HTML Converter
# ------------------------------------------------------------------------------
def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\u00C0-\u1EF9]+", "-", text.lower()).strip("-")
    return s[:64] or "sec"


def format_inline(text: str) -> str:
    # Handle known display/inline LaTeX tokens cleanly offline
    text = text.replace(r"$\Delta$", "&Delta;")
    text = text.replace(r"$n_{\mathcal{T}}$", "<em>n</em><sub>T</sub>")
    text = text.replace(r"$n_{\mathcal{S}}$", "<em>n</em><sub>S</sub>")
    text = text.replace(r"$\mathcal{T}$", "<strong>T</strong>")
    text = text.replace(r"$\mathcal{S}$", "<strong>S</strong>")
    text = text.replace(
        r"$\frac{1}{n}\sum \frac{\text{tip}_i}{\text{fare}_i}$",
        "(1/<em>n</em>) &middot; &Sigma;(tip<sub><em>i</em></sub> / fare<sub><em>i</em></sub>)",
    )
    text = re.sub(
        r"\$\\Delta R = \(N_6 - N_5\)\\text\{RPT\}_5 \+ N_5\(\\text\{RPT\}_6 - \\text\{RPT\}_5\) \+ \(N_6 - N_5\)\(\\text\{RPT\}_6 - \\text\{RPT\}_5\)\$",
        "<em>&Delta;R</em> = (<em>N</em><sub>6</sub> &minus; <em>N</em><sub>5</sub>)&middot;RPT<sub>5</sub> + <em>N</em><sub>5</sub>&middot;(RPT<sub>6</sub> &minus; RPT<sub>5</sub>) + (<em>N</em><sub>6</sub> &minus; <em>N</em><sub>5</sub>)(RPT<sub>6</sub> &minus; RPT<sub>5</sub>)",
        text,
    )

    # Escape raw HTML first, but preserve our controlled math entities/tags using placeholders
    tokens: list[str] = []

    def stash(html_snip: str) -> str:
        tokens.append(html_snip)
        return f"\x00TOK{len(tokens) - 1}\x00"

    # Protect already-converted inline math tags
    for pat in [
        r"<em>[^<]+</em>(?:<sub>[^<]+</sub>)?",
        r"<strong>T</strong>",
        r"<strong>S</strong>",
        r"&Delta;",
        r"&Sigma;",
        r"&minus;",
        r"&middot;",
        r"<sub>(?:[^<]|<em>[^<]+</em>)+</sub>",
    ]:
        text = re.sub(pat, lambda m: stash(m.group(0)), text)

    # Code spans
    text = re.sub(r"`([^`]+)`", lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"), text)
    # Bare URLs
    text = re.sub(
        r"(https?://[^\s<>\)]+)",
        lambda m: stash(f'<a href="{html.escape(m.group(1))}" target="_blank" rel="noopener">{html.escape(m.group(1))}</a>'),
        text,
    )

    out = html.escape(text)
    # Bold+Italic, Bold, Italic
    out = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", out)
    # Highlight IEEE citations [1]..[8] cleanly
    out = re.sub(r"\[(\d+)\]", r'<a class="cite" href="#ref-\1">[\1]</a>', out)

    for idx, snip in reversed(list(enumerate(tokens))):
        out = out.replace(f"\x00TOK{idx}\x00", snip)
    return out


def render_display_equation(raw: str) -> str:
    if "Weighted Tip" in raw:
        eq = 'Weighted Tip % &nbsp;=&nbsp; 100 &times; <span class="frac"><span class="num">&Sigma;<sub><em>i</em> &isin; T</sub> tip_amount_usd<sub><em>i</em></sub></span><span class="den">&Sigma;<sub><em>i</em> &isin; T</sub> fare_amount_usd<sub><em>i</em></sub></span></span>'
        num = "(4.1)"
    elif "Weighted Speed" in raw:
        eq = 'Weighted Speed (mph) &nbsp;=&nbsp; <span class="frac"><span class="num">&Sigma;<sub><em>i</em> &isin; S</sub> trip_distance_miles<sub><em>i</em></sub></span><span class="den">(1/3600) &middot; &Sigma;<sub><em>i</em> &isin; S</sub> duration_seconds<sub><em>i</em></sub></span></span>'
        num = "(4.2)"
    else:
        eq = html.escape(raw)
        num = ""
    return f'<div class="equation-row"><div class="equation-expr">{eq}</div><div class="equation-num">{num}</div></div>'


def convert_markdown_body(md_text: str) -> tuple[str, list[tuple[int, str, str]]]:
    # Strip top cover block (before "## Thông tin Nhóm") since we render a dedicated formal FIT-HCMUS cover
    marker = "## Thông tin Nhóm, Phân công Công việc và Đánh giá Đóng góp"
    body_md = md_text[md_text.index(marker) :]
    lines = body_md.splitlines()

    html_parts: list[str] = []
    toc: list[tuple[int, str, str]] = []
    i = 0
    in_refs = False
    in_toc_md = False

    while i < len(lines):
        ln = lines[i]
        stripped = ln.strip()

        # Skip the raw Markdown "## Mục lục" section because HTML has a rich interactive TOC & print TOC
        if stripped == "## Mục lục":
            in_toc_md = True
            i += 1
            continue
        if in_toc_md:
            if stripped == "---":
                in_toc_md = False
            i += 1
            continue

        if not stripped:
            i += 1
            continue

        if stripped == "---":
            html_parts.append('<hr class="section-divider"/>')
            i += 1
            continue

        # Code blocks
        if stripped.startswith("```"):
            lang = stripped[3:].strip() or "text"
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            html_parts.append(
                f'<pre class="code-block lang-{html.escape(lang)}"><code>{html.escape(chr(10).join(code_lines))}</code></pre>'
            )
            continue

        # Display equation $$...$$
        if stripped.startswith("$$") and stripped.endswith("$$"):
            html_parts.append(render_display_equation(stripped[2:-2].strip()))
            i += 1
            continue

        # Headings
        m_h = re.match(r"^(#{2,4})\s+(.+)$", stripped)
        if m_h:
            lvl = len(m_h.group(1))
            title = m_h.group(2).strip()
            hid = slugify(title)
            if lvl in (2, 3):
                toc.append((lvl, hid, title))
            in_refs = title == "Tài liệu tham khảo"
            cls = "chapter-heading" if (lvl == 2 and (title.startswith("Chương ") or title.startswith("Phụ lục ") or title == "Tài liệu tham khảo")) else ""
            cls_attr = f' class="{cls}"' if cls else ""
            html_parts.append(f'<h{lvl} id="{hid}"{cls_attr}>{format_inline(title)}</h{lvl}>')

            # Inject interactive SVG figures right at the start of their matching analytical sections!
            if title.startswith("3.2. Hệ thống Quy tắc Động"):
                pass  # injected after Table 3.1 below
            i += 1
            continue

        # Image + Caption pair
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if m_img:
            alt, src = m_img.group(1), m_img.group(2)
            caption = ""
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("*Hình "):
                caption = lines[i + 1].strip()
                i += 1
            html_parts.append(
                f'<figure class="report-figure">'
                f'<img src="{html.escape(src)}" alt="{html.escape(alt)}" loading="lazy"/>'
                f'<figcaption>{format_inline(caption) if caption else html.escape(alt)}</figcaption>'
                f"</figure>"
            )
            i += 1
            continue

        # Table caption paragraph "**Bảng X.Y:** ..."
        if re.match(r"^\*\*Bảng [0-9A]+\.[0-9]+:\*\*", stripped):
            html_parts.append(f'<p class="table-caption">{format_inline(stripped)}</p>')
            i += 1
            continue

        # Markdown Table
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            hdr_cells = [c.strip() for c in stripped.strip("|").split("|")]
            align_cells = [c.strip() for c in lines[i + 1].strip().strip("|").split("|")]
            aligns = []
            for a in align_cells:
                if a.startswith(":") and a.endswith(":"):
                    aligns.append("center")
                elif a.endswith(":"):
                    aligns.append("right")
                else:
                    aligns.append("left")
            i += 2
            rows_html = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rcells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                tds = []
                for ci, cell in enumerate(rcells):
                    al = aligns[ci] if ci < len(aligns) else "left"
                    tds.append(f'<td style="text-align:{al}">{format_inline(cell)}</td>')
                rows_html.append("<tr>" + "".join(tds) + "</tr>")
                i += 1
            ths = "".join(
                f'<th style="text-align:{aligns[ci] if ci < len(aligns) else "left"}">{format_inline(c)}</th>'
                for ci, c in enumerate(hdr_cells)
            )
            tbl_html = f'<div class="table-wrap"><table><thead><tr>{ths}</tr></thead><tbody>{"".join(rows_html)}</tbody></table></div>'
            html_parts.append(tbl_html)

            # Inject crisp SVG charts right after their matching quantitative tables!
            if any("R01_OUTSIDE_SCOPE" in r for r in rows_html):
                html_parts.append(svg_dq_audit_severity())
            elif any("Negotiated fare" in r for r in rows_html):
                html_parts.append(svg_ar01_tip_comparison())
            elif any("Hiệu ứng Sản lượng" in c for c in hdr_cells):
                html_parts.append(svg_ar02_waterfall_2025())
            elif any("cbd_congestion_fee" in r and "0,5295" in r for r in rows_html):
                html_parts.append(svg_ar03_rpt_and_gps())
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                item_txt = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                items.append(f"<li>{format_inline(item_txt)}</li>")
                i += 1
            html_parts.append("<ol>" + "".join(items) + "</ol>")
            continue

        # Unordered list
        if stripped.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(f"<li>{format_inline(lines[i].strip()[2:])}</li>")
                i += 1
            html_parts.append("<ul>" + "".join(items) + "</ul>")
            continue

        # IEEE Reference entry
        if in_refs and re.match(r"^\[(\d+)\]\s+", stripped):
            m_ref = re.match(r"^\[(\d+)\]\s+(.+)$", stripped)
            rnum, rtxt = m_ref.group(1), m_ref.group(2)
            html_parts.append(f'<p class="ref-item" id="ref-{rnum}"><span class="ref-num">[{rnum}]</span> {format_inline(rtxt)}</p>')
            i += 1
            continue

        # Regular paragraph (merge consecutive plain lines)
        para_lines = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt == "---"
                or nxt.startswith("#")
                or nxt.startswith("|")
                or nxt.startswith("- ")
                or nxt.startswith("```")
                or nxt.startswith("$$")
                or nxt.startswith("![")
                or re.match(r"^\d+\.\s+", nxt)
                or re.match(r"^\*\*Bảng [0-9A]+\.[0-9]+:\*\*", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        p_txt = " ".join(para_lines)
        p_cls = ' class="note-para"' if p_txt.startswith("*(") else ""
        html_parts.append(f"<p{p_cls}>{format_inline(p_txt)}</p>")

    return "\n".join(html_parts), toc


def build_html_document(body_html: str, toc: list[tuple[int, str, str]]) -> str:
    nav_items = "\n".join(
        f'<a class="toc-link lvl-{lvl}" href="#{hid}">{html.escape(title)}</a>'
        for lvl, hid, title in toc
    )
    print_toc_items = "\n".join(
        f'<li class="ptoc-lvl-{lvl}"><a href="#{hid}">{html.escape(title)}</a></li>'
        for lvl, hid, title in toc
    )

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Báo cáo Tổng kết Đồ án CSC12107 — Nhóm 08 (NYC Yellow Taxi BI 2024–2025)</title>
  <style>
    :root {{
      --navy: #1B365D;
      --navy-dark: #102440;
      --teal: #0F766E;
      --amber: #D97706;
      --ink: #1F2937;
      --muted: #4B5563;
      --border: #D8E0EC;
      --bg: #F4F6FA;
      --card: #FFFFFF;
    }}
    * {{ box-sizing: border-box; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
      color: var(--ink);
      background: var(--bg);
      line-height: 1.65;
      font-size: 15px;
    }}
    .layout {{
      display: grid;
      grid-template-columns: 290px minmax(0, 1fr);
      min-height: 100vh;
    }}
    /* Sidebar TOC (Screen only) */
    .sidebar {{
      position: sticky;
      top: 0;
      height: 100vh;
      overflow-y: auto;
      background: var(--navy-dark);
      color: #E2E8F0;
      padding: 20px 16px 32px;
      border-right: 1px solid #1E3A5F;
    }}
    .sidebar-brand {{
      padding-bottom: 14px;
      margin-bottom: 14px;
      border-bottom: 1px solid rgba(255,255,255,0.14);
    }}
    .sidebar-brand .badge {{
      display: inline-block;
      background: #F59E0B;
      color: #111827;
      font-size: 11px;
      font-weight: 800;
      padding: 2px 8px;
      border-radius: 999px;
      letter-spacing: 0.4px;
      margin-bottom: 6px;
    }}
    .sidebar-brand h1 {{
      font-size: 15px;
      margin: 0 0 4px;
      color: #FFFFFF;
      line-height: 1.35;
    }}
    .sidebar-brand p {{
      font-size: 12px;
      margin: 0;
      color: #94A3B8;
    }}
    .print-btn {{
      width: 100%;
      margin: 10px 0 16px;
      padding: 9px 12px;
      border: none;
      border-radius: 6px;
      background: #0F766E;
      color: #FFFFFF;
      font-weight: 700;
      font-size: 12.5px;
      cursor: pointer;
    }}
    .print-btn:hover {{ background: #115E59; }}
    .toc-link {{
      display: block;
      text-decoration: none;
      color: #CBD5E1;
      padding: 5px 8px;
      border-radius: 5px;
      font-size: 12.5px;
      line-height: 1.35;
      margin-bottom: 2px;
    }}
    .toc-link:hover {{ background: rgba(255,255,255,0.09); color: #FFFFFF; }}
    .toc-link.lvl-2 {{ font-weight: 700; color: #F8FAFC; margin-top: 6px; }}
    .toc-link.lvl-3 {{ padding-left: 20px; font-size: 12px; color: #94A3B8; }}

    /* Main Paper Sheet */
    .main {{
      padding: 28px 34px 64px;
      max-width: 1040px;
      width: 100%;
      margin: 0 auto;
    }}
    .paper {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 48px 56px;
      box-shadow: 0 6px 24px rgba(15, 23, 42, 0.06);
    }}

    /* Formal FIT-HCMUS Framed Cover Page */
    .cover-page {{
      border: 3px double var(--navy);
      padding: 36px 42px;
      margin-bottom: 40px;
      text-align: center;
      background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 18%, #FFFFFF 100%);
    }}
    .cover-uni {{
      font-family: "Times New Roman", Georgia, serif;
      font-size: 15px;
      font-weight: 700;
      color: var(--navy);
      letter-spacing: 0.4px;
      line-height: 1.5;
    }}
    .cover-divider {{
      width: 160px;
      height: 2px;
      background: var(--navy);
      margin: 14px auto 26px;
    }}
    .cover-type {{
      font-size: 16px;
      font-weight: 700;
      color: var(--teal);
      letter-spacing: 1px;
      margin-bottom: 12px;
      text-transform: uppercase;
    }}
    .cover-title {{
      font-family: "Times New Roman", Georgia, serif;
      font-size: 23px;
      font-weight: 700;
      color: var(--navy-dark);
      line-height: 1.4;
      margin: 0 auto 28px;
      max-width: 780px;
    }}
    .cover-meta {{
      width: 100%;
      max-width: 660px;
      margin: 0 auto 28px;
      border-collapse: collapse;
      text-align: left;
      font-size: 14px;
    }}
    .cover-meta td {{
      padding: 7px 12px;
      border: 1px solid #CBD5E1;
      vertical-align: top;
    }}
    .cover-meta td:first-child {{
      width: 195px;
      font-weight: 700;
      background: #F1F5F9;
      color: var(--navy);
    }}
    .cover-footer {{
      font-family: "Times New Roman", Georgia, serif;
      font-size: 14.5px;
      font-weight: 700;
      color: var(--ink);
      margin-top: 22px;
    }}

    /* Executive KPI Highlight Ribbon */
    .kpi-ribbon {{
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 10px;
      margin: 0 0 32px;
    }}
    .kpi-tile {{
      background: #F8FAFC;
      border: 1px solid var(--border);
      border-top: 3px solid var(--navy);
      border-radius: 6px;
      padding: 11px 12px;
      text-align: center;
    }}
    .kpi-tile.accent {{ border-top-color: var(--teal); }}
    .kpi-val {{ font-size: 18px; font-weight: 800; color: var(--navy); line-height: 1.25; }}
    .kpi-lbl {{ font-size: 11.5px; color: var(--muted); margin-top: 3px; }}

    /* Print TOC block */
    .print-toc {{
      background: #F8FAFC;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 18px 24px;
      margin: 24px 0 32px;
    }}
    .print-toc h2 {{ margin-top: 0; border-bottom: 1px solid var(--border); padding-bottom: 6px; }}
    .print-toc ul {{ list-style: none; padding: 0; margin: 0; columns: 2; column-gap: 28px; }}
    .print-toc li {{ margin: 3px 0; break-inside: avoid; }}
    .print-toc li.ptoc-lvl-2 {{ font-weight: 700; margin-top: 8px; }}
    .print-toc li.ptoc-lvl-3 {{ padding-left: 14px; font-size: 13px; }}
    .print-toc a {{ color: var(--ink); text-decoration: none; }}
    .print-toc a:hover {{ color: var(--teal); text-decoration: underline; }}

    /* Typography */
    h2 {{
      font-size: 20px;
      color: var(--navy);
      border-bottom: 2px solid var(--navy);
      padding-bottom: 6px;
      margin: 34px 0 14px;
    }}
    h3 {{
      font-size: 16.5px;
      color: #1E3A5F;
      margin: 24px 0 10px;
    }}
    h4 {{
      font-size: 15px;
      color: var(--teal);
      margin: 18px 0 8px;
    }}
    p {{ text-align: justify; margin: 0 0 12px; }}
    .note-para {{ font-size: 13.5px; color: var(--muted); }}
    ul, ol {{ margin: 0 0 14px; padding-left: 24px; }}
    li {{ margin-bottom: 6px; text-align: justify; }}
    code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.88em;
      background: #EEF2F7;
      color: #0F172A;
      padding: 1px 5px;
      border-radius: 4px;
    }}
    pre.code-block {{
      background: #0F172A;
      color: #E2E8F0;
      padding: 14px 16px;
      border-radius: 7px;
      overflow-x: auto;
      font-size: 12.3px;
      line-height: 1.5;
      margin: 14px 0 18px;
    }}
    pre.code-block code {{ background: transparent; color: inherit; padding: 0; font-size: inherit; }}
    hr.section-divider {{ border: none; border-top: 1px solid var(--border); margin: 26px 0; }}

    /* Tables (FIT-HCMUS: Caption ABOVE table!) */
    .table-caption {{
      font-size: 13.5px;
      color: var(--navy);
      margin: 18px 0 6px;
      text-align: left;
    }}
    .table-wrap {{
      overflow-x: auto;
      margin: 0 0 18px;
      border: 1px solid var(--border);
      border-radius: 6px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
      line-height: 1.45;
    }}
    thead th {{
      background: var(--navy);
      color: #FFFFFF;
      font-weight: 700;
      padding: 8px 10px;
      border-bottom: 2px solid var(--navy-dark);
    }}
    tbody td {{
      padding: 7px 10px;
      border-bottom: 1px solid #E5E7EB;
      vertical-align: top;
    }}
    tbody tr:nth-child(even) {{ background: #F8FAFC; }}
    tbody tr:last-child td {{ border-bottom: none; }}

    /* Figures (FIT-HCMUS: Caption BELOW figure!) */
    .report-figure {{
      margin: 18px 0 22px;
      text-align: center;
      background: #FAFCFF;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      break-inside: avoid;
    }}
    .report-figure img {{
      max-width: 100%;
      height: auto;
      border-radius: 4px;
      display: block;
      margin: 0 auto;
    }}
    .chart-svg {{
      width: 100%;
      height: auto;
      display: block;
      margin: 0 auto;
    }}
    .report-figure figcaption {{
      margin-top: 10px;
      font-size: 13px;
      color: var(--muted);
      text-align: center;
    }}

    /* Numbered Equations */
    .equation-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      background: #F8FAFC;
      border-left: 3px solid var(--teal);
      padding: 12px 18px;
      margin: 14px 0 16px;
      border-radius: 0 6px 6px 0;
      font-family: "Times New Roman", Georgia, serif;
      font-size: 15.5px;
    }}
    .equation-expr {{ flex: 1; text-align: center; }}
    .equation-num {{ font-weight: 700; color: var(--navy); padding-left: 16px; }}
    .frac {{
      display: inline-flex;
      flex-direction: column;
      align-items: center;
      vertical-align: middle;
      margin: 0 4px;
    }}
    .frac .num {{ border-bottom: 1px solid #1F2937; padding: 0 6px 2px; }}
    .frac .den {{ padding: 2px 6px 0; }}

    /* References */
    .cite {{ color: var(--teal); font-weight: 700; text-decoration: none; }}
    .cite:hover {{ text-decoration: underline; }}
    .ref-item {{
      padding-left: 34px;
      text-indent: -34px;
      font-size: 13.5px;
      margin-bottom: 8px;
    }}
    .ref-num {{ font-weight: 700; color: var(--navy); }}

    @media (max-width: 980px) {{
      .layout {{ grid-template-columns: 1fr; }}
      .sidebar {{ position: static; height: auto; }}
      .main {{ padding: 14px; }}
      .paper {{ padding: 22px 18px; }}
      .kpi-ribbon {{ grid-template-columns: repeat(2, 1fr); }}
      .print-toc ul {{ columns: 1; }}
    }}

    /* Crisp FIT-HCMUS A4 Print Rules */
    @media print {{
      @page {{
        size: A4 portrait;
        margin: 2.2cm 1.8cm 2.4cm 2.5cm;
      }}
      body {{
        background: #FFFFFF;
        font-family: "Times New Roman", Times, Georgia, serif;
        font-size: 12pt;
        line-height: 1.48;
      }}
      .sidebar, .print-btn {{ display: none !important; }}
      .layout {{ display: block; }}
      .main {{ padding: 0; max-width: 100%; }}
      .paper {{ border: none; box-shadow: none; padding: 0; }}
      .cover-page {{ page-break-after: always; min-height: 23.8cm; display: flex; flex-direction: column; justify-content: space-between; }}
      .chapter-heading {{ page-break-before: always; }}
      .table-wrap, .report-figure, pre.code-block, .equation-row {{ break-inside: avoid; }}
      pre.code-block {{ background: #F8FAFC; color: #111827; border: 1px solid #CBD5E1; white-space: pre-wrap; }}
      a {{ color: inherit; text-decoration: none; }}
    }}
  </style>
</head>
<body>
  <div class="layout">
    <aside class="sidebar">
      <div class="sidebar-brand">
        <span class="badge">CSC12107 · NHÓM 08</span>
        <h1>Báo cáo Tổng kết Giai đoạn 3</h1>
        <p>NYC Yellow Taxi BI (2024–2025)</p>
      </div>
      <button class="print-btn" onclick="window.print()">In / Xuất bản PDF chuẩn A4</button>
      <nav aria-label="Mục lục báo cáo">
        {nav_items}
      </nav>
    </aside>

    <main class="main">
      <article class="paper">
        <!-- Formal FIT-HCMUS Cover Page -->
        <section class="cover-page">
          <div>
            <div class="cover-uni">
              ĐẠI HỌC QUỐC GIA THÀNH PHỐ HỒ CHÍ MINH<br />
              TRƯỜNG ĐẠI HỌC KHOA HỌC TỰ NHIÊN<br />
              KHOA CÔNG NGHỆ THÔNG TIN
            </div>
            <div class="cover-divider"></div>
          </div>

          <div>
            <div class="cover-type">Báo cáo Tổng kết Đồ án Môn học (Giai đoạn 3 — Hoàn thiện)</div>
            <h1 class="cover-title">
              XÂY DỰNG HỆ THỐNG KHO DỮ LIỆU, PHÂN TÍCH ĐA CHIỀU OLAP VÀ BẢNG ĐIỀU KHIỂN TRÍ TUỆ KINH DOANH CHO DỮ LIỆU NYC YELLOW TAXI GIAI ĐOẠN 2024–2025
            </h1>

            <table class="cover-meta">
              <tr><td>Môn học</td><td>CSC12107 – Hệ thống Thông tin phục vụ Trí tuệ Kinh doanh (<em>Information Systems for Business Intelligence</em>)</td></tr>
              <tr><td>Giảng viên hướng dẫn</td><td>Cô Hồ Thị Hoàng Vy &middot; Thầy Tiết Gia Hồng</td></tr>
              <tr><td>Nhóm thực hiện</td><td><strong>Nhóm 08</strong></td></tr>
              <tr>
                <td>Sinh viên thực hiện</td>
                <td>
                  <code>22127107</code> &mdash; Nguyễn Thế Hiển<br />
                  <code>23127182</code> &mdash; Nguyễn Trường Duy<br />
                  <code>23127192</code> &mdash; Nguyễn Văn Hộp<br />
                  <code>22127328</code> &mdash; Nguyễn Quốc Bảo
                </td>
              </tr>
              <tr><td>Nền tảng triển khai</td><td>DuckDB 2.0.1 &middot; dbt-duckdb 1.11.1 &middot; Mage.ai 0.9.79 &middot; Power BI PBIP (TMDL v4.2 / PBIR v4.0)</td></tr>
            </table>
          </div>

          <div class="cover-footer">Thành phố Hồ Chí Minh, tháng 12 năm 2026</div>
        </section>

        <!-- Executive Snapshot Ribbon -->
        <section class="kpi-ribbon" aria-label="Chỉ số tổng quan hệ thống">
          <div class="kpi-tile"><div class="kpi-val">89,89 triệu</div><div class="kpi-lbl">Chuyến hợp lệ (24 tháng)</div></div>
          <div class="kpi-tile"><div class="kpi-val">$2,46 tỷ</div><div class="kpi-lbl">Doanh thu Net (lệch tối đa $0,002637)</div></div>
          <div class="kpi-tile accent"><div class="kpi-val">98 / 98</div><div class="kpi-lbl">dbt + 14/14 đối soát gốc</div></div>
          <div class="kpi-tile accent"><div class="kpi-val">1,72–7,41 ms</div><div class="kpi-lbl">9 Truy vấn 5 Phép toán OLAP</div></div>
          <div class="kpi-tile"><div class="kpi-val">7 Trang · 91 DAX</div><div class="kpi-lbl">Power BI + Audit + AI 30d</div></div>
        </section>

        <!-- Print-ready TOC -->
        <section class="print-toc">
          <h2>Mục lục Báo cáo</h2>
          <ul>{print_toc_items}</ul>
        </section>

        <!-- Main Academic Report Body -->
        {body_html}
      </article>
    </main>
  </div>
</body>
</html>
"""


def main() -> int:
    md_text = MD_PATH.read_text(encoding="utf-8")
    body_html, toc = convert_markdown_body(md_text)
    full_html = build_html_document(body_html, toc)
    HTML_PATH.write_text(full_html, encoding="utf-8")
    print(f"[PASS] Generated standalone HTML report: {HTML_PATH.relative_to(ROOT).as_posix()} ({HTML_PATH.stat().st_size / 1024:.1f} KB, {len(toc)} TOC entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
