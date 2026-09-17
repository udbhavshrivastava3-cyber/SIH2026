"""Business plan PDF generation. Financial numbers come ONLY from the deterministic engine."""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, HRFlowable,
)
from sqlalchemy.orm import Session

from app.api.deps import get_user_business
from app.core.database import get_db
from app.core.rate_limit import REPORT_LIMIT, limiter
from app.models import Competitor, FinancialInput, Product, Report
from app.financial.engine import compute_cashflow, compute_financials, inr_format as _inr
from app.services.risk_engine import build_risk_assessment
from app.services.action_plan import generate_action_plan
from app.services.scheme_engine import match_schemes

router = APIRouter(prefix="/business/{business_id}/reports", tags=["reports"])

INPUT_COLS = ("initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
              "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold")

REPORTS_DIR = Path(__file__).resolve().parents[3] / "generated_reports"
REPORTS_DIR.mkdir(exist_ok=True)

BRAND_GREEN = colors.HexColor("#087443")
LIGHT_GREEN = colors.HexColor("#E8F4EE")
GREY = colors.HexColor("#66736B")


def _decorator(business, fin: dict) -> list:
    """Cover header drawn on the first page via onPage callbacks."""
    return []


@router.post("/business-plan")
@limiter.limit(REPORT_LIMIT)
def business_plan(request: Request, business=Depends(get_user_business), db: Session = Depends(get_db)):
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        raise HTTPException(status_code=400, detail="Enter your financial numbers first")

    data = {c: getattr(fi, c) for c in INPUT_COLS}
    fin = compute_financials(data).to_dict()
    cf12 = compute_cashflow(data, 12)
    risks = build_risk_assessment(business, fin)
    schemes = match_schemes(db, business, limit=5)
    plan = generate_action_plan(business, fin, risks, None)
    products = db.query(Product).filter(Product.business_id == business.id).order_by(Product.id).all()
    competitors = db.query(Competitor).filter(Competitor.business_id == business.id).order_by(Competitor.id).all()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, title=f"Business Plan — {business.name}",
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2.4 * cm, bottomMargin=2.2 * cm,
    )

    styles = getSampleStyleSheet()
    cover_title = ParagraphStyle("CoverTitle", fontName="Helvetica-Bold", fontSize=26,
                                 leading=32, textColor=colors.white, alignment=TA_LEFT)
    cover_sub = ParagraphStyle("CoverSub", fontName="Helvetica", fontSize=12, leading=17,
                               textColor=colors.HexColor("#DDEFE5"), alignment=TA_LEFT)
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontName="Helvetica-Bold",
                        fontSize=15, textColor=BRAND_GREEN, spaceBefore=14, spaceAfter=6)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontName="Helvetica-Bold",
                        fontSize=11.5, textColor=BRAND_GREEN, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=9.5, leading=13.5)
    small = ParagraphStyle("Small", parent=body, fontSize=8, textColor=GREY)

    def on_page(canvas, doc_):
        canvas.saveState()
        page_num = canvas.getPageNumber()
        if page_num == 1:
            # Cover band
            canvas.setFillColor(BRAND_GREEN)
            canvas.rect(0, A4[1] - 6.2 * cm, A4[0], 6.2 * cm, stroke=0, fill=1)
            canvas.setFillColor(colors.HexColor("#16A05D"))
            canvas.rect(0, A4[1] - 6.45 * cm, A4[0], 0.25 * cm, stroke=0, fill=1)
            canvas.setFillColor(colors.white)
            canvas.setFont("Helvetica", 9)
            canvas.drawString(2 * cm, A4[1] - 1.15 * cm, "ARTHYUKTI  ·  BUSINESS PLAN")
            canvas.setFont("Helvetica-Bold", 24)
            canvas.drawString(2 * cm, A4[1] - 2.9 * cm, business.name[:46])
            canvas.setFont("Helvetica", 10.5)
            loc = ", ".join(x for x in (business.village, business.district, business.state) if x)
            canvas.drawString(2 * cm, A4[1] - 3.6 * cm, loc[:90] or "Location not provided")
            canvas.setFont("Helvetica", 9)
            canvas.setFillColor(colors.HexColor("#DDEFE5"))
            stage = (business.stage or "").replace("_", " ").title()
            cat = business.category.name if business.category else "General"
            canvas.drawString(2 * cm, A4[1] - 4.35 * cm, f"{stage} stage  ·  {cat}")
            canvas.setFillColor(colors.HexColor("#DDEFE5"))
            canvas.drawString(2 * cm, A4[1] - 5.4 * cm,
                              f"Generated on {datetime.now().strftime('%d %B %Y')}")
        else:
            # Running header
            canvas.setFillColor(GREY)
            canvas.setFont("Helvetica", 7.5)
            canvas.drawString(2 * cm, A4[1] - 1.3 * cm, f"{business.name} — Business Plan")
            canvas.setStrokeColor(colors.HexColor("#DDE5E0"))
            canvas.setLineWidth(0.5)
            canvas.line(2 * cm, A4[1] - 1.55 * cm, A4[0] - 2 * cm, A4[1] - 1.55 * cm)
        # Footer with page number on every page
        canvas.setFillColor(GREY)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawCentredString(A4[0] / 2, 1.1 * cm, f"Page {page_num}")
        canvas.drawString(2 * cm, 1.1 * cm, "Generated by ArthYukti")
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm,
                               "Advisory only — verify all details officially")
        canvas.restoreState()

    story: list = [
        Spacer(1, 4.6 * cm),
        Paragraph("Executive Summary", h1),
        Paragraph(
            f"{business.name} is a {(business.stage or '').lower().replace('_', ' ')} stage "
            f"{(business.category.name if business.category else '').lower()} business"
            f"{f' in {business.village}' if business.village else ''}. "
            f"At current volumes it earns {_inr(fin['monthly_revenue'])} per month with a net "
            f"profit of {_inr(fin['net_profit'])} ({fin['profit_margin']}% margin). Break-even is "
            f"{_inr(fin['break_even_revenue'])} per month ({int(fin['break_even_units'])} units).",
            body),
        HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#DDE5E0"), spaceAfter=2),

        Paragraph("Business Overview", h2),
        Paragraph(business.description or "Not provided.", body),
        Paragraph(f"<b>Products / services:</b> {business.products_services or 'Not provided.'}", body),
        Paragraph(f"<b>Goals:</b> {business.goals or 'Not stated.'}", body),

        Paragraph("Investment & Startup Costs", h2),
        _table([
            ["Initial investment", _inr(fin["initial_investment"])],
            ["Equipment", _inr(data.get("equipment"))],
            ["Working capital needed", _inr(fin["working_capital_requirement"])],
            ["Funding gap", _inr(fin["funding_gap"])],
        ]),

        Paragraph("Monthly Revenue & Costs", h2),
        _table([
            ["Revenue", _inr(fin["monthly_revenue"])],
            ["Variable costs", _inr(fin["variable_costs"])],
            ["Fixed costs", _inr(fin["fixed_costs"])],
            ["Net profit", _inr(fin["net_profit"])],
            ["Profit margin", f"{fin['profit_margin']}%"],
        ]),

        Paragraph("Break-even Analysis", h2),
        Paragraph(
            f"Break-even units: {int(fin['break_even_units'])}/month. Break-even revenue: "
            f"{_inr(fin['break_even_revenue'])}. Margin of safety: {fin['margin_of_safety_pct']}%.",
            body),

        Paragraph("ROI & Payback", h2),
        Paragraph(
            f"Annual net profit: {_inr(fin['annual_net_profit'])}. ROI: {fin['roi_pct']}%. Payback: "
            + ("not achievable at current numbers" if fin["payback_never"] else f"{fin['payback_months']} months")
            + ".", body),

        Paragraph("Product Price List", h2),
        _table(
            [["Product", "Purchase", "Selling", "Profit/unit", "Margin"]]
            + [[
                (p.name or "")[:26],
                _inr(p.purchase_price) + (f"/{p.unit}" if p.unit else ""),
                _inr(p.selling_price) + (f"/{p.unit}" if p.unit else ""),
                _inr((p.selling_price or 0) - (p.purchase_price or 0)),
                f"{round(((p.selling_price or 0) - (p.purchase_price or 0)) / p.selling_price * 100, 1)}%" if p.selling_price else "-",
            ] for p in products]
            or [["No products recorded yet", "-", "-", "-", "-"]],
            col_widths=[5.4 * cm, 2.8 * cm, 2.8 * cm, 2.6 * cm, 1.8 * cm],
        ),

        Paragraph("12-Month Cash Flow Summary", h2),
        _table([
            ["Total inflow (12 months)", _inr(sum(r["cash_inflow"] for r in cf12["rows"]))],
            ["Total outflow (12 months)", _inr(sum(r["cash_outflow"] for r in cf12["rows"]))],
            ["Closing cash (month 12)", _inr(cf12["rows"][-1]["closing_cash"]) if cf12["rows"] else "₹0"],
            ["Negative months", ", ".join(map(str, cf12["negative_months"])) or "None"],
        ]),

        Paragraph("Funding Requirement", h2),
        Paragraph(
            f"Working capital (3 months): {_inr(fin['working_capital_requirement'])}. Funding gap "
            f"beyond money in hand: {_inr(fin['funding_gap'])}. Stated funding requirement: "
            f"{_inr(business.funding_requirement)}.", body),

        Paragraph("Key Risks & Mitigation", h2),
        _table(
            [["Risk", "Level", "Recommended action"]]
            + [[r["title"][:60], r["severity"], r["mitigation"][:110]] for r in risks[:6]]
            or [["No risks identified", "-", "-"]],
            col_widths=[5.6 * cm, 1.8 * cm, 9 * cm],
        ),

        Paragraph("Government Schemes (Potentially Applicable)", h2),
        _table(
            [["Scheme", "Authority", "Type"]]
            + [[s["name"][:55], s["authority"][:45], s["funding_type"]] for s in schemes]
            or [["None matched", "-", "-"]],
            col_widths=[6.4 * cm, 7 * cm, 3 * cm],
        ),
        Paragraph("These are only potentially applicable schemes. Verify current eligibility on official portals.", small),

        Paragraph("Action Plan", h2),
        _table(
            [["When", "Action", "Done means"]]
            + [[it["timeframe"], it["title"][:70], (it["measurable"] or "-")[:70]] for it in plan[:14]]
            or [["None", "-", "-"]],
            col_widths=[2.6 * cm, 7.4 * cm, 6.4 * cm],
        ),

        Paragraph("Competitors Recorded", h2) if competitors else Spacer(1, 0),
        _table(
            [["Competitor", "Product", "Price"]]
            + [[c.name[:40], (c.product or "-")[:35], _inr(c.price) if c.price else "-"] for c in competitors]
            or [["None recorded", "-", "-"]],
            col_widths=[6 * cm, 6.4 * cm, 4 * cm],
        ) if competitors else Spacer(1, 0),

        Paragraph("Disclaimer", h2),
        Paragraph(
            "This plan was generated with the help of an AI assistant for advisory purposes only. "
            "Financial figures come from a deterministic engine and your own inputs. This is not a "
            "guarantee of profit, loan approval, or scheme benefits. Verify all scheme details on "
            "official government portals.", small),
    ]

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    pdf_bytes = buf.getvalue()

    file_name = f"business_plan_{business.id}_{int(datetime.now().timestamp())}.pdf"
    out_path = REPORTS_DIR / file_name
    out_path.write_bytes(pdf_bytes)

    db.add(Report(business_id=business.id, report_type="BUSINESS_PLAN", file_path=str(out_path)))
    db.commit()

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="business_plan_{business.id}.pdf"'},
    )


def _table(rows: list[list[str]], col_widths: list | None = None, header: bool = True) -> Table:
    """Zebra-striped professional table. Rows include the header row as row 0."""
    if col_widths is None:
        col_widths = [5 * cm, 4.5 * cm, 7 * cm]
    t = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    if header:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_GREEN),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]
        for i in range(1, len(rows)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), LIGHT_GREEN))
        style.append(("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD8D0")))
    else:
        style.append(("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")))
        style.append(("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F5F5")))
    t.setStyle(TableStyle(style))
    return t
