"""Generates the two executive PDF deliverables via ReportLab:
  1. reports/cfo_memo.pdf     — strictly ONE-PAGE executive CFO memo
  2. reports/final_report.pdf — complete technical & business analytics report

Uses matplotlib's bundled DejaVuSans TTF so the Indian Rupee symbol (₹) renders cleanly.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

import matplotlib
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.data_loader import AUDIT_DIR, FIGURES_DIR, REPORTS_DIR, ensure_output_dirs

# Register Unicode-safe DejaVu Sans fonts (full ₹ glyph support!)
_TTF_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DVS", str(_TTF_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVS-Bold", str(_TTF_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DVS-Oblique", str(_TTF_DIR / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("DVS-Mono", str(_TTF_DIR / "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("DVS", normal="DVS", bold="DVS-Bold", italic="DVS-Oblique", boldItalic="DVS-Bold")

# Palette
NAVY = colors.HexColor("#0F172A")
BLUE = colors.HexColor("#2563EB")
VIOLET = colors.HexColor("#7C3AED")
EMERALD = colors.HexColor("#059669")
CRIMSON = colors.HexColor("#DC2626")
AMBER = colors.HexColor("#D97706")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F8FAFC")
BLUE_BG = colors.HexColor("#EFF6FF")
RED_BG = colors.HexColor("#FEF2F2")
GREEN_BG = colors.HexColor("#ECFDF5")
BORDER = colors.HexColor("#CBD5E1")
GRID = colors.HexColor("#E2E8F0")


def _styles() -> dict[str, ParagraphStyle]:
    return {
        "cover_kicker": ParagraphStyle("ck", fontName="DVS-Bold", fontSize=10, textColor=VIOLET, spaceAfter=6),
        "cover_title": ParagraphStyle("ct", fontName="DVS-Bold", fontSize=24, leading=30, textColor=NAVY, spaceAfter=12),
        "cover_sub": ParagraphStyle("cs", fontName="DVS", fontSize=12, leading=17, textColor=SLATE, spaceAfter=18),
        "h1": ParagraphStyle("h1", fontName="DVS-Bold", fontSize=14, leading=18, textColor=NAVY, spaceBefore=12, spaceAfter=6),
        "h2": ParagraphStyle("h2", fontName="DVS-Bold", fontSize=10.5, leading=14, textColor=BLUE, spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("body", fontName="DVS", fontSize=8.4, leading=12.0, textColor=NAVY, spaceAfter=5),
        "body_tight": ParagraphStyle("bt", fontName="DVS", fontSize=7.5, leading=10.2, textColor=NAVY, spaceAfter=3),
        "bullet": ParagraphStyle("bul", fontName="DVS", fontSize=8.1, leading=11.2, leftIndent=12, bulletIndent=4, textColor=NAVY, spaceAfter=2.2),
        "bullet_memo": ParagraphStyle("bm", fontName="DVS", fontSize=7.6, leading=10.4, leftIndent=11, bulletIndent=3, textColor=NAVY, spaceAfter=2.0),
        "caption": ParagraphStyle("cap", fontName="DVS-Oblique", fontSize=7.2, leading=9.5, textColor=SLATE, alignment=TA_CENTER, spaceAfter=6),
        "sql": ParagraphStyle("sql", fontName="DVS-Mono", fontSize=5.8, leading=7.3, textColor=NAVY, backColor=LIGHT_BG, borderPadding=4, spaceAfter=5),
        "tbl_hdr": ParagraphStyle("th", fontName="DVS-Bold", fontSize=7.0, leading=9.0, textColor=colors.white),
        "tbl_cell": ParagraphStyle("tc", fontName="DVS", fontSize=6.8, leading=8.8, textColor=NAVY),
        "tbl_cell_r": ParagraphStyle("tcr", fontName="DVS", fontSize=6.8, leading=8.8, textColor=NAVY, alignment=TA_RIGHT),
        "callout": ParagraphStyle("co", fontName="DVS", fontSize=8.0, leading=11.0, textColor=NAVY),
    }


def _styled_table(data: list[list], col_widths: list[float], right_align_cols: set[int] | None = None, font_size: float = 6.8, pad: float = 3.5) -> Table:
    st = _styles()
    ra = right_align_cols or set()
    hdr_style = ParagraphStyle("th_dyn", parent=st["tbl_hdr"], fontSize=font_size + 0.1, leading=font_size + 2.2)
    c_style = ParagraphStyle("tc_dyn", parent=st["tbl_cell"], fontSize=font_size, leading=font_size + 2.0)
    cr_style = ParagraphStyle("tcr_dyn", parent=st["tbl_cell_r"], fontSize=font_size, leading=font_size + 2.0)

    wrapped = []
    for r_idx, row in enumerate(data):
        wrow = []
        for c_idx, val in enumerate(row):
            s_val = str(val)
            if r_idx == 0:
                wrow.append(Paragraph(s_val, hdr_style))
            else:
                wrow.append(Paragraph(s_val, cr_style if c_idx in ra else c_style))
        wrapped.append(wrow)

    tbl = Table(wrapped, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, NAVY),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, GRID),
    ]))
    return tbl


def _callout(text: str, bg=BLUE_BG, accent=BLUE, width: float = 17.6 * cm, pad: float = 7) -> Table:
    st = ParagraphStyle("co_dyn", fontName="DVS", fontSize=7.7, leading=10.6, textColor=NAVY)
    t = Table([[Paragraph(text, st)]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, accent),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]))
    return t


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(GRID)
    canvas.line(1.7 * cm, 1.3 * cm, A4[0] - 1.7 * cm, 1.3 * cm)
    canvas.setFont("DVS", 6.8)
    canvas.setFillColor(SLATE)
    canvas.drawString(1.7 * cm, 0.85 * cm, "Zippto Night Owl — Business Analytics & Experimentation (v1.1 Dataset)")
    canvas.drawRightString(A4[0] - 1.7 * cm, 0.85 * cm, f"Page {doc.page}")
    canvas.restoreState()


def build_cfo_memo(data: dict) -> Path:
    """Build strictly ONE-PAGE executive CFO memo."""
    ps, ue, exp = data["ps"], data["ue"], data["exp"]
    out_path = REPORTS_DIR / "cfo_memo.pdf"
    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        leftMargin=1.35 * cm, rightMargin=1.35 * cm,
        topMargin=0.85 * cm, bottomMargin=0.75 * cm,
        title="Zippto Night Owl — One-Page CFO Decision Memo",
    )
    W = A4[0] - 2.7 * cm
    st = _styles()
    story = []

    # Header banner
    hdr = Table(
        [[
            Paragraph("<b>MEMORANDUM  |  EXECUTIVE DECISION BRIEF</b><br/><font size='13'><b>Should Zippto Continue Midnight-to-4 AM Delivery?</b></font>",
                      ParagraphStyle("mh", fontName="DVS", fontSize=7.2, leading=14, textColor=colors.white)),
            Paragraph("<b>TO:</b> CFO & Leadership<br/><b>FROM:</b> Analytics Team<br/><b>DATE:</b> Dec 2026 | W9–W16 Data",
                      ParagraphStyle("mr", fontName="DVS", fontSize=7.0, leading=10, textColor=colors.white, alignment=TA_RIGHT)),
        ]],
        colWidths=[W * 0.67, W * 0.33],
    )
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(hdr)
    story.append(Spacer(1, 7))

    # 1. Decision Box
    story.append(_callout(
        "<b>1. DECISION: CONTINUE WITH MODIFICATIONS</b>  —  Do <u>not</u> discontinue Night Owl outright, and do <u>not</u> keep subsidizing free delivery across all 4 cities. "
        "<b>Immediately (a) eliminate free night delivery (reinstate ₹25 fee) and (b) pause night ops in Gurugram & Hyderabad</b> while operating Bengaluru & Mumbai as lean night hubs. "
        "If orders hold, BLR + MUM at a ₹25 fee move from <b>-₹1.02L</b> to <b>+₹1.54L</b> (best case). With a 10% order drop they still make about <b>+₹0.35L</b>. Hub consolidation (up to <b>+₹6.69L</b>) is untested.",
        bg=GREEN_BG, accent=EMERALD, width=W, pad=6,
    ))
    story.append(Spacer(1, 6))

    # KPI Strip (4 numbers)
    n_po = ue["financial_summary"]["night"]["per_order"]
    d_po = ue["financial_summary"]["day"]["per_order"]
    kpi_tbl = Table(
        [[
            Paragraph("<b><font size='11' color='#DC2626'>-₹6.32 L</font></b><br/>8-Wk Night CM<br/>(-₹21.52/ord vs Day +₹97.17)", ParagraphStyle("k", fontName="DVS", fontSize=6.6, leading=9.2, alignment=TA_CENTER, textColor=NAVY)),
            Paragraph("<b><font size='11' color='#D97706'>84% Loss</font></b><br/>GUR + HYD Share<br/>(-₹5.29L at ~23 ord/sn)", ParagraphStyle("k", fontName="DVS", fontSize=6.6, leading=9.2, alignment=TA_CENTER, textColor=NAVY)),
            Paragraph("<b><font size='11' color='#DC2626'>+36.6% → 0%</font></b><br/>Free-Del Lift Decay<br/>(W1→W8, p=0.994 in W8)", ParagraphStyle("k", fontName="DVS", fontSize=6.6, leading=9.2, alignment=TA_CENTER, textColor=NAVY)),
            Paragraph("<b><font size='11' color='#059669'>85.7%</font></b><br/>Night Repeat Rate<br/>(7,687 / 8,968 buyers)", ParagraphStyle("k", fontName="DVS", fontSize=6.6, leading=9.2, alignment=TA_CENTER, textColor=NAVY)),
        ]],
        colWidths=[W / 4] * 4,
    )
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 6))

    # 2. Three Strongest Pieces of Evidence
    story.append(Paragraph("<b>2. THREE STRONGEST PIECES OF EVIDENCE</b>", ParagraphStyle("sh", fontName="DVS-Bold", fontSize=8.6, textColor=NAVY, spaceAfter=2)))
    ev = [
        ("<b>Contribution Margin vs Day:</b> Every night order earns <b>+₹48.71 before fixed overhead</b> (₹113.71 net rev − ₹58 rider − ₹7 packaging), "
         "but ₹2,300/store-night fixed cost across 896 eligible store-nights (₹20.61L, or ₹70.23/order) drives Night CM to <b>-₹21.52/order</b> (refund-adjusted: -₹24.36) vs Day <b>+₹97.17/order</b>. "
         "Break-even requires <b>47.2 ord/store-night</b> (current mix) or <b>37.1 ord/store-night</b> at a ₹25 fee. Only Bengaluru (45.0) and Mumbai (40.1) clear the ₹25-fee level. Note: CM ≠ company operating profit (excludes central G&amp;A/tech)."),
        ("<b>Free-Delivery Experiment (ITT, n=42,000):</b> Free delivery lifted night orders/user by <b>+14.85% overall</b> (0.7467 vs 0.6501, p=1.66e-10), "
         "<b>but decayed monotonically from +36.57% in W1 to -0.03% in W8 (p=0.994; slope -4.26 pp/wk, R²=0.81)</b> while Control held flat (~0.082 ord/user/wk). "
         "Total CM fell by <b>-₹14.16/user</b> (95% CI [-₹20.42, -₹8.13], p=8.4e-6) and Free Delivery accounted for <b>82% (-₹5.19L)</b> of total night CM loss."),
        ("<b>Repeat Behaviour & No Daytime Halo:</b> Genuine night habit exists — <b>85.72% repeat rate</b> (7,687/8,968 night buyers placed ≥2 orders), with W9 cohort retention staying >30% through W+7. "
         "However, night users order the <u>exact same</u> volume during daytime as non-night users (<b>3.44 vs 3.44 orders</b>, p=0.97, observational). Night Owl is a standalone niche, not a daytime growth engine."),
    ]
    for item in ev:
        story.append(Paragraph(item, st["bullet_memo"], bulletText="•"))
    story.append(Spacer(1, 5))

    # 3. Financial Impact Table (8-Week Actuals)
    story.append(Paragraph("<b>3. FINANCIAL IMPACT — 8-WEEK ACTUALS (W9–W16: 28 SEP – 22 NOV 2026)</b>", ParagraphStyle("sh2", fontName="DVS-Bold", fontSize=8.6, textColor=NAVY, spaceAfter=2)))
    nf = ue["financial_summary"]["night"]
    df_ = ue["financial_summary"]["day"]
    tf = ue["financial_summary"]["total"]
    fin_data = [
        ["Component", "Night (29,343)", "Night / Ord", "Day (144,383)", "Day / Ord", "Total (173,726)"],
        ["Gross GMV", f"₹{nf['gross_gmv_inr']/1e5:.2f} L", f"₹{nf['per_order']['aov_inr']:.2f}", f"₹{df_['gross_gmv_inr']/1e5:.2f} L", f"₹{df_['per_order']['aov_inr']:.2f}", f"₹{tf['gross_gmv_inr']/1e5:.2f} L"],
        ["Discounts", f"₹{nf['discounts_inr']/1e5:.2f} L", f"₹{nf['per_order']['discount_inr']:.2f}", f"₹{df_['discounts_inr']/1e5:.2f} L", f"₹{df_['per_order']['discount_inr']:.2f}", f"₹{tf['discounts_inr']/1e5:.2f} L"],
        ["Net Goods Margin (22%)", f"₹{nf['net_goods_margin_inr']/1e5:.2f} L", f"₹{nf['per_order']['net_goods_margin_inr']:.2f}", f"₹{df_['net_goods_margin_inr']/1e5:.2f} L", f"₹{df_['per_order']['net_goods_margin_inr']:.2f}", f"₹{tf['net_goods_margin_inr']/1e5:.2f} L"],
        ["Delivery Fee Revenue*", f"₹{nf['delivery_fee_revenue_inr']/1e5:.2f} L", f"₹{nf['per_order']['delivery_fee_inr']:.2f}", f"₹{df_['delivery_fee_revenue_inr']/1e5:.2f} L", f"₹{df_['per_order']['delivery_fee_inr']:.2f}", f"₹{tf['delivery_fee_revenue_inr']/1e5:.2f} L"],
        ["Rider + Packaging Costs", f"-₹{(nf['rider_cost_inr']+nf['packaging_cost_inr'])/1e5:.2f} L", f"-₹{nf['per_order']['rider_cost_inr']+nf['per_order']['packaging_cost_inr']:.2f}", f"-₹{(df_['rider_cost_inr']+df_['packaging_cost_inr'])/1e5:.2f} L", f"-₹{df_['per_order']['rider_cost_inr']+df_['per_order']['packaging_cost_inr']:.2f}", f"-₹{(tf['rider_cost_inr']+tf['packaging_cost_inr'])/1e5:.2f} L"],
        ["Store-Night Overhead (896 sn)", f"-₹{nf['store_night_overhead_inr']/1e5:.2f} L", f"-₹{nf['per_order']['store_night_overhead_inr']:.2f}", "₹0.00", "₹0.00", f"-₹{tf['store_night_overhead_inr']/1e5:.2f} L"],
        ["Contribution Margin", f"-₹{abs(nf['total_cm_inr'])/1e5:.2f} L", f"-₹{abs(nf['per_order']['cm_inr']):.2f}", f"₹{df_['total_cm_inr']/1e5:.2f} L", f"₹{df_['per_order']['cm_inr']:.2f}", f"₹{tf['total_cm_inr']/1e5:.2f} L"],
    ]
    story.append(_styled_table(fin_data, [W * 0.28, W * 0.145, W * 0.135, W * 0.145, W * 0.135, W * 0.16], {1, 2, 3, 4, 5}, font_size=6.5, pad=2.8))
    story.append(Paragraph("*Static waived fee subsidy on 15,754 free-delivery night orders = ₹3.94 Lakh (₹25 × 15,754).", ParagraphStyle("fn", fontName="DVS-Oblique", fontSize=6.2, textColor=SLATE, spaceBefore=2, spaceAfter=5)))

    # Embedded compact 2-panel novelty chart
    img_path = FIGURES_DIR / "fig4_novelty_decay.png"
    if img_path.exists():
        story.append(Image(str(img_path), width=W * 0.90, height=W * 0.30))
        story.append(Paragraph("Figure: Free-delivery treatment effect fades from +36.6% in Launch Week 1 to -0.03% in Week 8 while Control demand remains flat.", ParagraphStyle("fc", fontName="DVS-Oblique", fontSize=6.1, textColor=SLATE, alignment=TA_CENTER, spaceAfter=3)))

    # 4 & 5 side by side: Risks | Recommended Next Steps
    risk_txt = (
        "<b>4. KEY RISKS & LIMITATIONS</b><br/>"
        "• <b>Fee elasticity:</b> Reinstating ₹25 could drop volume ~5–15%; at -10% BLR+MUM stay positive (+₹35K), but the margin for error is thin.<br/>"
        "• <b>Short horizon:</b> Only 8 post-launch weeks; no annual seasonality or holiday effects observed.<br/>"
        "• <b>Overhead & cost shocks:</b> +₹10/order night rider inflation adds -₹2.93L loss across 4 cities.<br/>"
        "• <b>CM ≠ Profit:</b> Excludes tech, marketing, corporate G&amp;A, and working capital."
    )
    next_txt = (
        "<b>5. RECOMMENDED NEXT STEPS (90-DAY PLAN)</b><br/>"
        "1. <b>Day 1:</b> Sunset blanket free night delivery; charge ₹25 fee (or ₹29–35 test for carts &lt;₹400).<br/>"
        "2. <b>Week 2:</b> Pause GUR & HYD night ops (saves ₹5.29L / 8 wks) until pilot demand exceeds 40 ord/sn.<br/>"
        "3. <b>Week 4:</b> Pilot hub consolidation (2 night dark stores/city in BLR & MUM) preserving 15-min SLA.<br/>"
        "4. <b>Day 60–90:</b> Gate further expansion on ≥+₹10 CM/order sustained over 8 consecutive weeks."
    )
    box_tbl = Table(
        [[Paragraph(risk_txt, ParagraphStyle("rb", fontName="DVS", fontSize=6.9, leading=9.8, textColor=NAVY)),
          Paragraph(next_txt, ParagraphStyle("nb", fontName="DVS", fontSize=6.9, leading=9.8, textColor=NAVY))]],
        colWidths=[W * 0.49, W * 0.51],
    )
    box_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), RED_BG),
        ("BACKGROUND", (1, 0), (1, 0), BLUE_BG),
        ("LINEBEFORE", (0, 0), (0, 0), 2.5, CRIMSON),
        ("LINEBEFORE", (1, 0), (1, 0), 2.5, BLUE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(box_tbl)

    # Bottom footer line
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "<i>Verified sources: Zippto Night Owl v1.1 (340,249 raw → 316,981 clean delivered orders; 23/23 reconciliation checks PASS). "
        "Hypothetical fee/consolidation scenarios are explicitly labeled and assume static order elasticity unless stated.</i>",
        ParagraphStyle("mf", fontName="DVS", fontSize=5.9, leading=7.6, textColor=SLATE, alignment=TA_CENTER),
    ))

    doc.build(story)
    print(f"Generated 1-page CFO Memo: {out_path}")
    return out_path


def build_final_report(data: dict) -> Path:
    """Build complete ~13-15 page executive & technical PDF report."""
    ps, ue, exp, fc, recon, sql_res = data["ps"], data["ue"], data["exp"], data["fc"], data["recon"], data["sql_res"]
    dq_df, city_audit = data["dq_df"], data["city_audit"]

    out_path = REPORTS_DIR / "final_report.pdf"
    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        leftMargin=1.7 * cm, rightMargin=1.7 * cm,
        topMargin=1.5 * cm, bottomMargin=1.7 * cm,
        title="Zippto Night Owl: Business Performance, Unit Economics & Experiment Analysis",
    )
    W = A4[0] - 3.4 * cm
    st = _styles()
    story = []

    def add_fig(fname: str, caption: str, aspect: float = 0.41):
        p = FIGURES_DIR / fname
        if p.exists():
            story.append(Image(str(p), width=W * 0.98, height=W * aspect))
            story.append(Paragraph(caption, st["caption"]))

    # ---------------- COVER PAGE ----------------
    story.append(Spacer(1, 3.2 * cm))
    story.append(Paragraph("ZIPPTO ANALYTICS CASE STUDY  •  INDIA AI OPEN ROUND 2", st["cover_kicker"]))
    story.append(Paragraph("ZIPTTO NIGHT OWL:<br/>BUSINESS PERFORMANCE,<br/>UNIT ECONOMICS &amp;<br/>EXPERIMENT ANALYSIS", st["cover_title"]))
    story.append(Paragraph(
        "An independent, end-to-end evaluation of midnight-to-4 AM grocery delivery across Bengaluru, Mumbai, Gurugram, and Hyderabad — "
        "combining reproducible data engineering, DuckDB SQL analytics, financial unit economics, causal experimentation, and 4-week demand forecasting.",
        st["cover_sub"],
    ))
    story.append(Spacer(1, 0.8 * cm))
    meta_tbl = Table([
        ["Dataset", "zippto_night_owl_v1.1 (340,249 raw rows → 316,981 clean delivered orders)"],
        ["Observation Period", "16 weeks: 3 Aug – 22 Nov 2026 (Night launch: 28 Sep 2026, Weeks 9–16)"],
        ["Experiment Design", "Randomized free-delivery test (n = 42,000 assigned users, ITT analysis)"],
        ["Reconciliation Gate", f"{recon['passed']} / {recon['total_checks']} independent SQL ↔ Pandas checks PASSED"],
        ["Stack", "Python, Pandas, NumPy, DuckDB SQL, SciPy, Scikit-learn, Streamlit, Plotly, ReportLab"],
        ["Date", "December 2026"],
    ], colWidths=[W * 0.3, W * 0.7])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.8, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, GRID),
        ("FONTNAME", (0, 0), (0, -1), "DVS-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "DVS"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
        ("TEXTCOLOR", (1, 0), (1, -1), SLATE),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 1.8 * cm))
    story.append(_callout(
        "<b>EXECUTIVE RECOMMENDATION: CONTINUE WITH MODIFICATIONS</b><br/>"
        "Both CFO and Growth are partially right — Night Owl retains loyal repeat customers (<b>85.7%</b>), but burns <b>-₹6.32 Lakh</b> in 8 weeks "
        "due to (1) low-density cities (Gurugram &amp; Hyderabad = 84% of losses) and (2) an unprofitable free-delivery subsidy whose +14.85% lift completely vanishes by Week 8 (-0.03%, p=0.994). "
        "Reinstating the ₹25 delivery fee and pausing GUR/HYD turns Bengaluru &amp; Mumbai contribution-margin positive (+₹1.54L hypothetical; +₹6.69L with hub consolidation).",
        bg=BLUE_BG, accent=BLUE, width=W, pad=10,
    ))
    story.append(PageBreak())

    # ---------------- 1–3. EXEC SUMMARY, BACKGROUND, DATASET ----------------
    story.append(Paragraph("1. Executive Summary", st["h1"]))
    story.append(Paragraph(
        "Eight weeks ago (28 September 2026), Zippto launched <b>Night Owl</b> (00:00–04:00 IST delivery) in 16 of its 28 dark stores "
        "(4 per city across Bengaluru, Mumbai, Gurugram, and Hyderabad) and randomized 42,000 customers into a free-delivery experiment "
        "(<b>free_delivery</b>: ₹0 night fee, n=21,098 vs <b>control</b>: ₹25 night fee, n=20,902). "
        "The CFO contends night delivery burns cash; Growth argues it builds long-term habit. This report provides an evidence-based resolution.",
        st["body"],
    ))
    exec_bullets = [
        "<b>Profitability:</b> Night orders generate <b>+₹48.71/order pre-overhead CM</b>, but ₹2,300/store-night fixed cost (896 eligible store-nights = ₹20.61L, ₹70.23/order) pushes overall Night CM to <b>-₹21.52/order (-₹6,31,513 total; -₹24.36 refund-adjusted)</b> versus Day <b>+₹97.17/order (+₹1.40 Cr)</b>.",
        "<b>City Concentration:</b> <b>Hyderabad (-₹52.14/order, -₹2.64L)</b> and <b>Gurugram (-₹50.65/order, -₹2.65L)</b> drive 84% of night losses at ~23 orders/store-night. Bengaluru (-₹1.77/order, 45.0 ord/sn) and Mumbai (-₹9.41/order, 40.1 ord/sn) sit near break-even (47.2 current mix; 37.1 at ₹25 fee).",
        "<b>Experiment &amp; Novelty Effect:</b> Primary ITT lift is <b>+14.85%</b> (0.7467 vs 0.6501 night orders/user, p=1.66e-10). However, weekly lift decays linearly from <b>+36.57% (W1) to -0.03% (W8, p=0.994)</b> — a classic novelty effect (slope -4.26 pp/wk, R²=0.81). Free delivery lowers total CM by <b>-₹14.16/user</b> (p=8.4e-6) and drives 82% (-₹5.19L) of night CM losses.",
        "<b>Customer Habit &amp; Spillover:</b> Night repeat rate is <b>85.72%</b> (7,687 / 8,968 night buyers placed ≥2 orders), yet night users show zero incremental daytime ordering (3.44 vs 3.44 day orders, p=0.97, observational).",
        "<b>Forecast:</b> Best backtested model (SES + Day-of-Week Seasonality, holdout MAPE = 3.15%) projects stable status-quo demand of ~<b>3,533 night orders/week</b> (95% PI: 3,315–3,751 by W20).",
    ]
    for b in exec_bullets:
        story.append(Paragraph(b, st["bullet"], bulletText="•"))

    story.append(Paragraph("2. Business Background &amp; 3. Dataset Overview", st["h1"]))
    story.append(Paragraph(
        "The dataset (zippto_night_owl_v1.1) spans 16 complete weeks (Monday 3 Aug – Sunday 22 Nov 2026) and includes <b>orders.csv</b> (340,249 raw rows), "
        "<b>customers.csv</b> (42,000), <b>stores.csv</b> (28 stores; 16 night-enabled), <b>riders.csv</b> (240 riders; 60/city), "
        "<b>experiment_assignment.csv</b> (42,000 users assigned 28 Sep 2026), <b>cost_sheet.json</b> (22% goods margin, ₹7 packaging, ₹2,300 store-night cost), "
        "and <b>cost_rider_by_hour.csv</b> (₹58/order 00:00–03:59, ₹42/order 04:00–05:59 &amp; 22:00–23:59, ₹34/order 06:00–21:59 IST). "
        "Operational definitions follow <i>questions.md</i> exactly: Night = 00:00 ≤ t &lt; 04:00 IST; Since Launch = ≥ 28 Sep 2026 00:00 IST.",
        st["body"],
    ))
    add_fig("fig6_weekly_orders_16w.png", "Figure 1: Clean delivered orders across all 16 weeks (n = 316,981). Night delivery launched at Week 9 (28 Sep 2026).", aspect=0.35)

    # ---------------- 4–5. DATA QUALITY & CLEANING ----------------
    story.append(Paragraph("4. Data Quality Assessment &amp; 5. Cleaning Methodology", st["h1"]))
    story.append(Paragraph(
        "Every raw row was inspected before writing transformations. Six verified data-quality conditions were resolved deterministically "
        "using reusable Python modules (`src/data_cleaning.py`), preserving raw fields (`created_at_raw`, `city_raw`) and writing full audit logs to `audit/`.",
        st["body"],
    ))
    dq_tbl_data = [["Issue", "Raw Affected", "Cleaning Action", "Removed", "Retained", "Validation"]]
    for _, r in dq_df.iterrows():
        dq_tbl_data.append([r["Issue"], f"{int(r['Raw rows affected']):,}", r["Cleaning action"], f"{int(r['Rows removed']):,}", f"{int(r['Rows retained']):,}", r["Validation"]])
    story.append(_styled_table(dq_tbl_data, [W * 0.165, W * 0.095, W * 0.285, W * 0.095, W * 0.095, W * 0.265], {1, 3, 4}, font_size=6.1, pad=2.8))
    story.append(Spacer(1, 5))

    story.append(Paragraph(
        "<b>Key Reconciliation Counts:</b> Raw rows = <b>340,249</b> → Deduplication (-3,702: 3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED; 17 test duplicates) → "
        "<b>336,547</b> → Test-order removal (-900 unique; 917 raw test rows) → <b>335,647</b> → Status split: <b>316,981 DELIVERED</b>, "
        "<b>10,005 REFUNDED</b> (linked to original delivered orders via stripped `-R` suffix), <b>8,661 CANCELLED</b>. "
        "Post-cleaning anomalies remaining: <b>0</b> unmapped cities, <b>0</b> FK violations, <b>0</b> duplicate order IDs, <b>0</b> discount &gt; GMV (all 163 raw cases were `C_TEST_QA` test orders!), "
        "and <b>0</b> invalid delivery times. Notably, <b>17,710 legacy_pos rows</b> switch between Night and Day after UTC→IST conversion, and "
        "<b>4,303 refunds</b> cross the Night/Day boundary due to a deterministic +6.0-hour refund delay.",
        st["body"],
    ))

    # City mapping mini-table
    cm_data = [["Raw City String", "Canonical City", "Raw Row Count"]] + [
        [repr(r["city_raw"]), r["city"], f"{int(r['raw_row_count']):,}"] for _, r in city_audit.iterrows()
    ]
    story.append(Paragraph("<b>Canonical City Mapping Audit (13 Raw Variants → 4 Canonical Cities):</b>", st["h2"]))
    story.append(_styled_table(cm_data, [W * 0.35, W * 0.35, W * 0.30], {2}, font_size=6.4, pad=2.2))

    # ---------------- 6. ANALYTICAL METHODOLOGY ----------------
    story.append(Paragraph("6. Analytical Methodology &amp; Star Schema", st["h1"]))
    story.append(Paragraph(
        "Cleaned tables are persisted in DuckDB (`data/processed/zippto.duckdb`) and native Parquet files: "
        "<b>fact_orders</b> (316,981 delivered orders with IST timestamps, refunds, costs, and CM), "
        "<b>fact_refunds</b> (10,005 refunds linked to original order attributes), "
        "<b>fact_cancelled</b> (8,661), <b>fact_store_nights</b> (896 complete calendar rows = 16 night-enabled stores × 56 nights), "
        "<b>dim_customers</b> (42,000), <b>dim_stores</b> (28), <b>dim_riders</b> (240), <b>dim_experiment</b> (42,000), and <b>dim_rider_cost</b> (24 hours). "
        "Contribution margin follows the formula in cost_sheet.json: "
        "<i>Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee; CM = Net Revenue − Rider Cost − ₹7 Packaging − Store-Night Overhead.</i> "
        "We also report a refund-adjusted sensitivity (refunded margin reversed) side by side. Note that zero-order store-nights are tracked explicitly as stranded fixed overhead; here all 896 store-nights recorded 10–66 orders (0 zero-order nights).",
        st["body"],
    ))
    story.append(PageBreak())

    # ---------------- 7. ALL 12 BUSINESS QUESTIONS ----------------
    story.append(Paragraph("7. Answers to All 12 Mandatory Business Questions", st["h1"]))
    q_master = [
        ["#", "Business Question", "Exact Result", "Validation / Interpretation"],
        ["Q1", "Delivered orders after cleaning (all 16 weeks)", "316,981", "143,255 pre-launch + 173,726 post-launch; 0 duplicates"],
        ["Q2", "Net GMV by city since launch, ranked", "1. Bengaluru: ₹3,21,23,772\n2. Mumbai: ₹2,91,64,027\n3. Gurugram: ₹1,70,17,373\n4. Hyderabad: ₹1,68,15,853", "Total ₹9.51 Cr; discounts excluded from Net GMV = GMV − Refunds"],
        ["Q3", "Share of orders since launch that are night (%)", "16.89%", "29,343 night / 173,726 total post-launch delivered"],
        ["Q4", "Average order value (gross GMV) since launch", "Night: ₹475.08 | Day: ₹575.30", "Night baskets are ₹100.22 (-17.4%) smaller than Day"],
        ["Q5", "On-time % since launch (delivered ≤ promised)", "Night: 80.31% | Day: 66.58%", "Night uses 15-min SLA (avg 12.5m) vs Day 10-min (9.1m); 0 excluded"],
        ["Q6", "Contribution margin / order since launch", "Night: -₹21.52 (refund-adj -₹24.36)\nDay: +₹97.17 (refund-adj +₹94.88)", "Includes full ₹20.61L store-night overhead (896 × ₹2,300)"],
        ["Q7", "City with most negative CM per night order", "Hyderabad: -₹52.14 / order", "Rank worst→best: HYD -₹52.14, GUR -₹50.65, MUM -₹9.41, BLR -₹1.77"],
        ["Q8", "Night repeat rate (≥2 / ≥1 night buyer)", "85.72%", "7,687 repeat / 8,968 night buyers (avg 3.27 orders/buyer)"],
        ["Q9", "Refund rate (refunded GMV / gross GMV)", "Night: 2.72% | Day: 1.81%", "Attributed to original order cohort (4,303 cross night/day)"],
        ["Q10", "Duplicate order rows removed", "3,702", "3,477 DEL + 123 REF + 102 CAN; 0 normalized conflicts"],
        ["Q11", "Raw rows stamped in UTC", "102,224", "Exact 1:1 match: source_system='legacy_pos' &amp; 'Z' suffix"],
        ["Q12", "Experiment night orders/user &amp; % lift", "Free: 0.7467 | Ctrl: 0.6501\n+14.85% lift", "ITT n=42,000; 95% CI [+0.0678, +0.1262], p=1.66e-10 (fades to 0% W8)"],
    ]
    story.append(_styled_table(q_master, [W * 0.055, W * 0.30, W * 0.285, W * 0.36], set(), font_size=6.7, pad=3.2))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Reproducible DuckDB SQL Queries (Q1–Q12)", st["h2"]))
    for qid in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q12"]:
        if qid in sql_res:
            sql_txt = sql_res[qid]["query"].strip()
            story.append(KeepTogether([
                Paragraph(f"<b>{qid}</b> ({sql_res[qid]['file']})", ParagraphStyle("qt", fontName="DVS-Bold", fontSize=7.0, textColor=BLUE, spaceBefore=3, spaceAfter=1)),
                Preformatted(sql_txt, st["sql"]),
            ]))
    raw_sql = (Path(__file__).resolve().parents[1] / "sql" / "00_raw_audit.sql").read_text(encoding="utf-8")
    for qid, block in zip(["Q10", "Q11"], [b for b in raw_sql.split(";") if "SELECT" in b]):
        body = block[block.index("SELECT"):].strip()
        story.append(KeepTogether([
            Paragraph(f"<b>{qid}</b> (00_raw_audit.sql, run on the raw orders.csv)", ParagraphStyle("qt", fontName="DVS-Bold", fontSize=7.0, textColor=BLUE, spaceBefore=3, spaceAfter=1)),
            Preformatted(body, st["sql"]),
        ]))
    story.append(Paragraph(
        "<b>Note on Q10 &amp; Q11:</b> Duplicate count (3,702) and UTC-stamped raw row count (102,224) are computed directly on the raw pre-deduplication dataset in `src/data_cleaning.py` and logged in `audit/pipeline_summary.json` and `audit/duplicate_orders_audit.csv`. Post-cleaning delivered orders retaining `is_utc_raw=True` total 94,603.",
        st["body_tight"],
    ))
    story.append(PageBreak())

    # ---------------- 8–10. UNIT ECONOMICS, CITY, HOUR ----------------
    story.append(Paragraph("8. Unit Economics &amp; Financial Reconciliation", st["h1"]))
    add_fig("fig1_night_waterfall.png", "Figure 2: Per-order night contribution margin waterfall. Fixed store-night overhead (₹70.23/order) turns +₹48.71 pre-OH CM into -₹21.52 final CM.", aspect=0.42)

    nf, df_, tf = ue["financial_summary"]["night"], ue["financial_summary"]["day"], ue["financial_summary"]["total"]
    rec_rows = [
        ["Financial Component", "Night (INR)", "Day (INR)", "Total (INR)"],
        ["Gross GMV", f"₹{nf['gross_gmv_inr']:,.2f}", f"₹{df_['gross_gmv_inr']:,.2f}", f"₹{tf['gross_gmv_inr']:,.2f}"],
        ["Discounts", f"₹{nf['discounts_inr']:,.2f}", f"₹{df_['discounts_inr']:,.2f}", f"₹{tf['discounts_inr']:,.2f}"],
        ["Refunds (positive amount)", f"₹{nf['refunds_inr']:,.2f}", f"₹{df_['refunds_inr']:,.2f}", f"₹{tf['refunds_inr']:,.2f}"],
        ["Net Goods Margin (22% post-disc &amp; ref)", f"₹{nf['net_goods_margin_inr']:,.2f}", f"₹{df_['net_goods_margin_inr']:,.2f}", f"₹{tf['net_goods_margin_inr']:,.2f}"],
        ["Delivery Fee Revenue", f"₹{nf['delivery_fee_revenue_inr']:,.2f}", f"₹{df_['delivery_fee_revenue_inr']:,.2f}", f"₹{tf['delivery_fee_revenue_inr']:,.2f}"],
        ["Net Revenue", f"₹{nf['net_revenue_inr']:,.2f}", f"₹{df_['net_revenue_inr']:,.2f}", f"₹{tf['net_revenue_inr']:,.2f}"],
        ["Rider Cost", f"-₹{nf['rider_cost_inr']:,.2f}", f"-₹{df_['rider_cost_inr']:,.2f}", f"-₹{tf['rider_cost_inr']:,.2f}"],
        ["Packaging Cost (₹7/order)", f"-₹{nf['packaging_cost_inr']:,.2f}", f"-₹{df_['packaging_cost_inr']:,.2f}", f"-₹{tf['packaging_cost_inr']:,.2f}"],
        ["Night-Store Overhead (896 × ₹2,300)", f"-₹{nf['store_night_overhead_inr']:,.2f}", "₹0.00", f"-₹{tf['store_night_overhead_inr']:,.2f}"],
        ["Total Contribution Margin (Post-Refund)", f"₹{nf['total_cm_inr']:,.2f}", f"₹{df_['total_cm_inr']:,.2f}", f"₹{tf['total_cm_inr']:,.2f}"],
        ["CM / Order (Cost sheet | Refund-adjusted)", f"-₹21.52 | -₹24.36", f"₹97.17 | ₹94.88", f"₹77.13 | ₹74.74"],
    ]
    story.append(_styled_table(rec_rows, [W * 0.40, W * 0.20, W * 0.20, W * 0.20], {1, 2, 3}, font_size=6.8, pad=2.8))
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "<b>Important Distinction:</b> Contribution margin measures order-level variable profitability after store-night operating cost. "
        "It excludes central engineering, marketing, customer support, corporate G&amp;A, and depreciation — so positive CM does <i>not</i> automatically imply company-level net profit.",
        st["body_tight"],
    ))

    story.append(Paragraph("9. City-wise Profitability &amp; Break-Even Analysis", st["h1"]))
    add_fig("fig2_city_economics.png", "Figure 3: All 4 cities lose money under the blended free-delivery mix, but Bengaluru and Mumbai clear the ₹25-fee break-even threshold (37.1 ord/store-night).", aspect=0.39)

    c_tbl = [["City", "Night Ord", "Ord/SN", "Overhead/Ord", "CM/Ord (₹)", "Total CM (₹)", "BE (Mix)", "BE (₹25)", "Hyp. CM @ ₹25"]]
    for r in ue["city_night_ue"]:
        c_tbl.append([
            r["city"], f"{r['night_orders']:,}", f"{r['orders_per_store_night']:.1f}",
            f"₹{r['overhead_per_order_inr']:.2f}", f"₹{r['cm_per_order_inr']:.2f}",
            f"₹{r['total_cm_inr']:,.0f}", f"{r['breakeven_orders_per_sn_current_mix']:.1f}",
            f"{r['breakeven_orders_per_sn_fee25']:.1f}", f"₹{r['hypothetical_cm_if_all_fee25_same_vol_inr']:,.0f}",
        ])
    story.append(_styled_table(c_tbl, [W * 0.125, W * 0.095, W * 0.08, W * 0.135, W * 0.105, W * 0.135, W * 0.09, W * 0.095, W * 0.14], {1, 2, 3, 4, 5, 6, 7, 8}, font_size=6.3, pad=2.8))

    story.append(Paragraph("10. Hour-wise Profitability &amp; Store-Night Leverage", st["h1"]))
    add_fig("fig3_hourly_cm.png", "Figure 4: All 4 night hours (00:00–03:59 IST) are uniformly unprofitable (-₹24.17 to -₹25.10/order); every daytime hour (06:00–23:59 IST) earns +₹87 to +₹97/order.", aspect=0.37)

    # Volume curve table
    vc_tbl = [["Orders / Store-Night", "Store-Nights", "Avg Orders", "Avg Store-Night CM (₹)", "Avg CM / Order (₹)", "% Profitable Nights"]]
    for r in ue["store_night_volume_curve"]:
        vc_tbl.append([r["orders_bin"], f"{r['store_nights']}", f"{r['avg_orders']:.1f}", f"₹{r['avg_store_night_cm_inr']:,.0f}", f"₹{r['avg_cm_per_order_inr']:.2f}", f"{r['pct_profitable_nights']:.1f}%"])
    story.append(_styled_table(vc_tbl, [W * 0.19, W * 0.14, W * 0.14, W * 0.20, W * 0.17, W * 0.16], {1, 2, 3, 4, 5}, font_size=6.7, pad=2.6))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Sensitivity Scenarios (Hypothetical — NOT Observed Results):</b>", st["h2"]))
    add_fig("fig9_sensitivity.png", "Figure 5: Pausing Gurugram & Hyderabad and reinstating the ₹25 delivery fee turns BLR+MUM profitable (+₹1.54L; +₹6.69L with 2-hub consolidation).", aspect=0.43)
    story.append(PageBreak())

    # ---------------- 11–13. EXPERIMENT, SIGNIFICANCE, NOVELTY ----------------
    story.append(Paragraph("11. Randomized Experiment Analysis (ITT, n = 42,000)", st["h1"]))
    srm = exp["randomization"]["srm"]
    story.append(Paragraph(
        f"<b>Randomization &amp; SRM Validation:</b> Assignment split is <b>21,098 free_delivery (50.233%) vs 20,902 control (49.767%)</b> — "
        f"Sample Ratio Mismatch χ² = {srm['chi2_stat']}, <b>p = {srm['p_value']}</b> (no SRM flag). City distribution is balanced (χ² = {exp['randomization']['city_chi2']}, p = {exp['randomization']['city_p_value']}). "
        "All pre-launch covariates show Standardized Mean Differences |SMD| &lt; 0.01 (far below the 0.10 threshold), confirming strong experimental balance. Note: balance is judged by small effect sizes alongside p-values, never p &gt; 0.05 alone.",
        st["body"],
    ))
    bal_tbl = [["Pre-Launch Covariate", "Free Delivery", "Control", "Abs Diff", "SMD", "p-value"]]
    for r in exp["randomization"]["covariate_balance"]:
        pv_str = "—" if pd.isna(r["p_value"]) else f"{r['p_value']:.4f}"
        bal_tbl.append([r["covariate"], f"{r['treatment_mean']}", f"{r['control_mean']}", f"{r['abs_diff']:+.4f}" if abs(r["abs_diff"]) < 1 else f"{r['abs_diff']:+.2f}", "—" if r["smd"] is None else f"{r['smd']:+.4f}", pv_str])
    story.append(_styled_table(bal_tbl, [W * 0.40, W * 0.13, W * 0.13, W * 0.12, W * 0.11, W * 0.11], {1, 2, 3, 4, 5}, font_size=6.5, pad=2.5))

    story.append(Paragraph("12. Statistical Significance &amp; Confidence Intervals", st["h1"]))
    out_tbl = [["Metric", "Role", "Treatment", "Control", "Lift / Diff", "95% CI (Diff)", "p-value", "Holm Adj"]]
    for r in exp["outcomes"]:
        lift_s = f"{r['rel_lift_pct']:+.2f}%" if r["rel_lift_pct"] is not None else f"{r['abs_diff']:+.2f}*"
        pv = f"{r['p_value']:.2e}" if r["p_value"] < 0.001 else f"{r['p_value']:.4f}"
        ap = "—" if r["p_value_holm_adjusted"] is None else (f"{r['p_value_holm_adjusted']:.2e}" if r["p_value_holm_adjusted"] < 0.001 else f"{r['p_value_holm_adjusted']:.4f}")
        out_tbl.append([r["metric"], r["role"].replace("Exploratory (Conditional)", "Cond."), f"{r['treatment']:.4f}" if abs(r["treatment"]) < 10 else f"{r['treatment']:.2f}", f"{r['control']:.4f}" if abs(r["control"]) < 10 else f"{r['control']:.2f}", lift_s, f"[{r['ci_95_low']:.3f}, {r['ci_95_high']:.3f}]" if abs(r["ci_95_low"]) < 10 else f"[{r['ci_95_low']:.2f}, {r['ci_95_high']:.2f}]", pv, ap])
    story.append(_styled_table(out_tbl, [W * 0.28, W * 0.09, W * 0.095, W * 0.09, W * 0.10, W * 0.165, W * 0.09, W * 0.09], {2, 3, 4, 5, 6, 7}, font_size=6.0, pad=2.5))
    story.append(Paragraph("*Night CM/user uses negative control base (-₹5.41), so percentage lift is misleading; absolute loss worsened by -₹19.17/user (4.5× larger loss). Conditional AOV and conditional repeat rate are subject to selection bias.", ParagraphStyle("fn2", fontName="DVS-Oblique", fontSize=6.3, textColor=SLATE, spaceBefore=2, spaceAfter=4)))

    add_fig("fig5_experiment_economics.png", "Figure 6: Free delivery earns only ₹37.26 pre-overhead CM/order vs ₹61.99 in Control — accounting for ₹5.19L (82%) of the total 8-week night loss.", aspect=0.37)

    story.append(PageBreak())
    story.append(Paragraph("13. Novelty Effect Analysis (Weeks 9–16)", st["h1"]))
    add_fig("fig4_novelty_decay.png", "Figure 7: Monotonic novelty decay from +36.57% (W1, p<0.0001) to -0.03% (W8, p=0.994). Linear slope = -4.26 pp/week (R²=0.814, p=0.002).", aspect=0.38)
    story.append(Paragraph(
        "Crucially, the fading lift is <b>not</b> driven by collapsing market demand: Control weekly night frequency stayed steady (<b>0.0794 → 0.0843</b> orders/user/week), "
        "whereas Free Delivery declined from <b>0.1084 → 0.0842</b>. By Week 15 (L+7, p=0.062) the lift was no longer statistically significant at 5%; by Week 16 (L+8, p=0.994) it was indistinguishable from zero.",
        st["body"],
    ))
    story.append(PageBreak())

    # ---------------- 14–15. CUSTOMER BEHAVIOUR & FORECAST ----------------
    story.append(Paragraph("14. Customer Behaviour, Cohorts &amp; Bonus A", st["h1"]))
    add_fig("fig7_cohorts_and_frequency.png", "Figure 8: Night repeat rate is 85.72% (7,687 / 8,968 buyers). Cohort retention shows durable repeat usage among early adopters.", aspect=0.36)
    ba = exp["bonus_a_daytime_behaviour"]
    story.append(Paragraph(
        f"<b>Bonus A — Do Night Users Order More During the Day? (Observational, NOT Causal):</b> "
        f"Customers with ≥1 night order (n={ba['night_users_n']:,}) placed <b>{ba['night_users_avg_day_orders']:.4f}</b> daytime orders (₹{ba['night_users_avg_day_gmv_inr']:,.2f} GMV; {ba['night_users_day_repeat_rate_among_buyers_pct']:.2f}% day repeat rate), "
        f"virtually identical to non-night users (n={ba['non_night_users_n']:,}): <b>{ba['non_night_users_avg_day_orders']:.4f}</b> daytime orders (₹{ba['non_night_users_avg_day_gmv_inr']:,.2f} GMV; {ba['non_night_users_day_repeat_rate_among_buyers_pct']:.2f}% day repeat rate). "
        f"Welch p-values: orders p={ba['day_orders_p_value']}, GMV p={ba['day_gmv_p_value']}. Neither a daytime halo nor cannibalization is observed.",
        st["body"],
    ))

    story.append(Paragraph("15. Four-Week Night Demand Forecast (Bonus B)", st["h1"]))
    add_fig("fig8_forecast.png", "Figure 9: 4-week daily night order forecast using SES + Day-of-Week Seasonality (chronological holdout W15–W16 MAPE = 3.15%).", aspect=0.36)
    fc_bt = [["Model", "MAE (ord/day)", "RMSE (ord/day)", "MAPE (%)"]] + [
        [r["model"], f"{r['MAE']:.2f}", f"{r['RMSE']:.2f}", f"{r['MAPE_pct']:.2f}%"] for r in fc["backtest_metrics"]
    ]
    story.append(_styled_table(fc_bt, [W * 0.44, W * 0.18, W * 0.19, W * 0.19], {1, 2, 3}, font_size=6.7, pad=2.5))
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "<b>Forecast Limitations:</b> Only 8 post-launch weeks (56 days) of night history exist; annual seasonality, festivals, weather, and potential pricing/store-footprint changes are unobserved. "
        "The launch novelty spike in W9–W11 biases linear trend models downward; SES + DoW smoothing avoids extrapolating temporary hype.",
        st["body_tight"],
    ))

    # ---------------- 16–18. KEY FINDINGS, RISKS, RECOMMENDATION ----------------
    story.append(Paragraph("16. Key Findings, 17. Risks &amp; 18. Final Recommendation", st["h1"]))
    findings = [
        "1. <b>Fix data hygiene before decisions:</b> Unconverted UTC timestamps misclassify 17,710 rows; naive refund timestamps misattribute 4,303 cross-boundary refunds.",
        "2. <b>Fixed overhead dominates night losses:</b> Variable economics are healthy (+₹48.71/order pre-OH), but ₹2,300/store-night creates a steep volume threshold (47.2 ord/sn blended; 37.1 at ₹25 fee).",
        "3. <b>Scale disparity is massive:</b> BLR (45.0) &amp; MUM (40.1) are nearly 2× the order density of GUR (23.4) &amp; HYD (22.6).",
        "4. <b>Free delivery failed the ROI test:</b> Headline +14.85% lift fades to -0.03% by W8 while destroying -₹14.16 CM/user.",
        "5. <b>Recommendation — Continue with Modifications:</b> End free delivery, pause GUR &amp; HYD night operations, and pilot 2 consolidated night dark stores/city in BLR &amp; MUM (hypothetical +₹6.69L CM over 8 weeks). Revisit GUR/HYD only when demand clears 40 ord/store-night without subsidies.",
    ]
    for f in findings:
        story.append(Paragraph(f, st["bullet"], bulletText=""))

    # ---------------- 19. AI JUDGMENT ----------------
    story.append(Paragraph("19. Responsible AI Judgment &amp; Validation Log", st["h1"]))
    ai_txt = [
        "<b>Where AI Helped:</b> Accelerated drafting modular DuckDB SQL queries, scaffolding vectorized customer-level bootstrap code, creating Matplotlib/Plotly visual styling, and structuring ReportLab PDF layouts.",
        "<b>How Outputs Were Validated:</b> Every SQL metric was independently cross-checked in Pandas (`src/validation.py`: 23/23 automated checks passed with ≤₹0.10 rounding tolerance). All 3,702 duplicate groups were audited post-normalization (`audit/duplicate_orders_audit.csv`), timestamps were manually inspected across `app` vs `legacy_pos`, and all 9 Streamlit pages passed automated `AppTest` checks.",
        "<b>Where AI Was Wrong (the biggest one):</b> The AI-built margin model also deducted 22% of refunded GMV from net revenue. cost_sheet.json defines net revenue as 22% of (GMV − discount) + delivery fee, with no refund term. Recomputing all 12 answers from the raw CSVs without the project code exposed it: night CM per order is -₹21.52, not -₹24.36 (day +₹97.17, not +₹94.88). The specified formula is now the headline and the refund-adjusted figure is a labelled sensitivity.",
        "<b>A Second AI Mistake Caught &amp; Corrected:</b> During initial development, our code computed <i>relative percentage lift</i> uniformly as `(Treatment − Control) / Control × 100` for every experiment metric — and reported <b>a large positive lift</b> for `night_cm_per_user` (Control = -₹5.41, Treatment = -₹24.58)! That happened because dividing a negative difference (-₹19.17) by a negative baseline (-₹5.41) produces a misleading positive percentage that looks like a huge win to a casual reader. We caught it during output review, updated `experiment_analysis.py` to suppress `% lift` whenever `control &lt;= 0`, and reported the exact dollar deterioration (-₹19.17/user, 4.5× larger loss).",
    ]
    for a in ai_txt:
        story.append(Paragraph(a, st["bullet"], bulletText="•"))

    # ---------------- APPENDIX: METRIC DEFINITIONS ----------------
    story.append(Paragraph("Appendix: Metric Definitions &amp; Reconciliation Summary", st["h1"]))
    defs = [
        ["Term / Metric", "Exact Definition Used Across SQL, Python, Dashboard &amp; PDF"],
        ["Night vs Day", "Night: 00:00 ≤ order_time_ist &lt; 04:00 IST. Day: all other hours. Classified ONLY after UTC→IST conversion."],
        ["Since Launch", "Orders placed on or after 28 Sep 2026, 00:00 IST (Weeks 9–16; 56 exact nights)."],
        ["Net GMV", "Delivered Gross GMV − Positive Refund GMV (equivalently GMV + Signed Refund GMV)."],
        ["Refund Rate", "Positive Refunded GMV ÷ Original Gross GMV × 100, grouped by original order cohort."],
        ["Net Revenue (Primary)", "22% × (GMV − Discount) + Original Delivery Fee Revenue."],
        ["Contribution Margin", "Net Revenue − Rider Cost (hourly) − ₹7 Packaging − Store-Night Overhead (₹2,300 × eligible nights)."],
        ["Intention-to-Treat (ITT)", "All 42,000 assigned users analyzed in original assigned arm, including zero-order users."],
        ["Reconciliation Gate", f"{recon['passed']} / {recon['total_checks']} automated assertions PASSED (see reports/reconciliation_audit.csv)."],
    ]
    story.append(_styled_table(defs, [W * 0.28, W * 0.72], set(), font_size=6.6, pad=2.6))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    print(f"Generated Final Business Report: {out_path}")
    return out_path


def generate_all_reports() -> dict[str, Path]:
    ensure_output_dirs()
    with open(AUDIT_DIR / "pipeline_summary.json", "r", encoding="utf-8") as fh:
        ps = json.load(fh)
    with open(REPORTS_DIR / "unit_economics_results.json", "r", encoding="utf-8") as fh:
        ue = json.load(fh)
    with open(REPORTS_DIR / "experiment_results.json", "r", encoding="utf-8") as fh:
        exp = json.load(fh)
    with open(REPORTS_DIR / "forecast_results.json", "r", encoding="utf-8") as fh:
        fc = json.load(fh)
    with open(REPORTS_DIR / "reconciliation_audit.json", "r", encoding="utf-8") as fh:
        recon = json.load(fh)
    with open(REPORTS_DIR / "sql_results.json", "r", encoding="utf-8") as fh:
        sql_res = json.load(fh)
    dq_df = pd.read_csv(AUDIT_DIR / "data_quality_summary.csv")
    city_audit = pd.read_csv(AUDIT_DIR / "city_mapping_audit.csv")

    payload = {
        "ps": ps, "ue": ue, "exp": exp, "fc": fc,
        "recon": recon, "sql_res": sql_res, "dq_df": dq_df, "city_audit": city_audit,
    }
    memo_path = build_cfo_memo(payload)
    report_path = build_final_report(payload)
    append_memo_to_report(report_path, memo_path)
    return {"cfo_memo": memo_path, "final_report": report_path}


def append_memo_to_report(report_path: Path, memo_path: Path) -> None:
    """Add the one-page CFO memo as the final page(s) of the full report, so one file holds both."""
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for source in (report_path, memo_path):
        for page in PdfReader(str(source)).pages:
            writer.add_page(page)
    with report_path.open("wb") as fh:
        writer.write(fh)
    print(f"Appended CFO memo to the final report: {report_path}")


if __name__ == "__main__":
    generate_all_reports()
