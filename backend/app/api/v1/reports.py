"""PDF report generation — THREE SEPARATE reports, one shared brand toolkit.

Financial numbers come ONLY from the deterministic engine. Prices, material
costs and location scores come only from user-recorded data; absent data is
labelled as such inside the PDFs.
"""
from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import HRFlowable, Paragraph, Spacer
from sqlalchemy.orm import Session

from app.api.deps import get_user_business
from app.core.database import get_db
from app.core.rate_limit import REPORT_LIMIT, limiter
from app.models import (
    Competitor, FinancialInput, LocationCandidate, Product, RawMaterial, Report,
)
from app.financial.engine import compute_cashflow, compute_financials, inr_format as _inr
from app.services.risk_engine import build_risk_assessment, overall_risk_level
from app.services.action_plan import generate_action_plan
from app.services.scheme_engine import match_schemes
from app.services.raw_materials import materials_summary
from app.services.location_opportunity import score_location
from app.services.pdf_kit import (
    LIGHT_GREEN, make_doc, make_styles, on_page_factory, table,
)

router = APIRouter(prefix="/business/{business_id}/reports", tags=["reports"])

INPUT_COLS = ("initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
              "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold")

REPORTS_DIR = Path(__file__).resolve().parents[3] / "generated_reports"
REPORTS_DIR.mkdir(exist_ok=True)

SEV_COLORS = {"LOW": "#16A34A", "MEDIUM": "#F59E0B", "MEDIUM-HIGH": "#EA580C", "HIGH": "#DC2626"}


def _pdf_response(buf: io.BytesIO, filename: str, business, report_type: str, db: Session) -> StreamingResponse:
    pdf_bytes = buf.getvalue()
    out_path = REPORTS_DIR / f"{filename}_{business.id}_{int(datetime.now().timestamp())}.pdf"
    try:
        out_path.write_bytes(pdf_bytes)
    except OSError:
        pass  # storage full / read-only FS: the download still works
    db.add(Report(business_id=business.id, report_type=report_type, file_path=str(out_path)))
    db.commit()
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}_{business.id}.pdf"'},
    )


def _financial_data(db: Session, business) -> dict:
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        return None
    return {c: getattr(fi, c) for c in INPUT_COLS}


# ============================================================
# 1) BUSINESS PLAN PDF
# ============================================================

@router.post("/business-plan")
@limiter.limit(REPORT_LIMIT)
def business_plan(request: Request, business=Depends(get_user_business), db: Session = Depends(get_db)):
    data = _financial_data(db, business)
    if data is None:
        raise HTTPException(status_code=400, detail="Enter your financial numbers first")

    fin = compute_financials(data).to_dict()
    cf12 = compute_cashflow(data, 12)
    risks = build_risk_assessment(business, fin)
    schemes = match_schemes(db, business, limit=5)
    plan = generate_action_plan(business, fin, risks, None)
    products = db.query(Product).filter(Product.business_id == business.id).order_by(Product.id).all()
    competitors = db.query(Competitor).filter(Competitor.business_id == business.id).order_by(Competitor.id).all()
    materials = materials_summary(db, business)
    locs = db.query(LocationCandidate).filter(LocationCandidate.business_id == business.id).all()
    loc_scores = [score_location(db, business, l) for l in locs]

    S = make_styles()
    buf = io.BytesIO()
    doc = make_doc(buf, f"Business Plan — {business.name}")
    on_page = on_page_factory(business, "Business Plan")

    story: list = [
        Spacer(1, 4.6 * cm),
        Paragraph("Executive Summary", S["h1"]),
        Paragraph(
            f"{business.name} is a {(business.stage or '').lower().replace('_', ' ')} stage "
            f"{(business.category.name if business.category else '').lower()} business"
            f"{f' in {business.village}' if business.village else ''}. "
            f"At current volumes it earns {_inr(fin['monthly_revenue'])} per month with a net "
            f"profit of {_inr(fin['net_profit'])} ({fin['profit_margin']}% margin). Break-even is "
            f"{_inr(fin['break_even_revenue'])} per month ({int(fin['break_even_units'])} units).",
            S["body"]),
        HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#DDE5E0"), spaceAfter=2),

        Paragraph("1. Business Overview", S["h2"]),
        Paragraph(business.description or "Not provided.", S["body"]),
        Paragraph(f"<b>Products / services:</b> {business.products_services or 'Not provided.'}", S["body"]),
        Paragraph(f"<b>Goals:</b> {business.goals or 'Not stated.'}", S["body"]),

        Paragraph("2. Target Market & Market Opportunity", S["h2"]),
        Paragraph(
            f"Customers per month: {business.customers_per_month or 0}. "
            + ("; ".join(r["title"] for r in risks if r["category"] == "DEMAND") or
               "No demand risks flagged from your recorded data."),
            S["body"]),

        Paragraph("3. Recommended Location", S["h2"]),
    ]

    if loc_scores:
        best = max(loc_scores, key=lambda a: a["score"])
        story.append(Paragraph(
            f"Highest-scoring candidate from your recorded locations: <b>{best['label']}</b> "
            f"({best['score']}/100). Why: {' '.join(best['why'])}", S["body"]))
    else:
        story.append(Paragraph(
            "No candidate locations analysed yet. Add locations on the Locations page to include "
            "a data-backed recommendation.", S["body"]))

    story.append(Paragraph("4. Raw Material Requirements", S["h2"]))
    mat_rows = [["Raw Material", "Quantity/month", "Unit price", "Monthly cost", "Source"]]
    for m in materials["materials"]:
        if m["monthly_quantity"] or m["price"] is not None:
            mat_rows.append([
                m["name"][:32],
                f"{m['monthly_quantity']:g} {m['unit']}" if m["monthly_quantity"] else "-",
                (_inr(m["price"]) + f"/{m['price_unit']}" if m["price"] is not None else "Price unavailable"),
                _inr(m["monthly_cost"]) if m["monthly_cost"] is not None else "-",
                m["data_label"],
            ])
    story.append(table(mat_rows, col_widths=[4.6 * cm, 3.2 * cm, 3.2 * cm, 3 * cm, 2.5 * cm]))
    story.append(Paragraph(
        f"Total estimated monthly raw material cost: <b>{_inr(materials['total_monthly_cost'])}</b> "
        f"({materials['unpriced_count']} item(s) without price data are excluded).",
        S["small"]))

    story += [
        Paragraph("5. Estimated Investment", S["h2"]),
        table([
            ["Initial investment", _inr(fin["initial_investment"])],
            ["Equipment", _inr(data.get("equipment"))],
            ["Working capital needed", _inr(fin["working_capital_requirement"])],
            ["Funding gap", _inr(fin["funding_gap"])],
        ]),

        Paragraph("6. Monthly Operating Cost", S["h2"]),
        table([
            ["Variable costs (incl. materials)", _inr(fin["variable_costs"])],
            ["Fixed costs", _inr(fin["fixed_costs"])],
            ["Total monthly costs", _inr(fin["total_costs"])],
        ]),

        Paragraph("7. Sales & Profit Projection", S["h2"]),
        table([
            ["Monthly revenue", _inr(fin["monthly_revenue"])],
            ["Net profit / month", _inr(fin["net_profit"])],
            ["Profit margin", f"{fin['profit_margin']}%"],
            ["Annual net profit", _inr(fin["annual_net_profit"])],
        ]),
        Paragraph("Figures are labelled-estimate projections from your own inputs; actual results depend on execution.", S["small"]),

        Paragraph("8. Break-even Analysis", S["h2"]),
        Paragraph(
            f"Break-even units: {int(fin['break_even_units'])}/month. Break-even revenue: "
            f"{_inr(fin['break_even_revenue'])}. Margin of safety: {fin['margin_of_safety_pct']}%.",
            S["body"]),

        Paragraph("9. ROI & Payback", S["h2"]),
        Paragraph(
            f"ROI: {fin['roi_pct']}%. Payback: "
            + ("not achievable at current numbers" if fin["payback_never"] else f"{fin['payback_months']} months")
            + ".", S["body"]),

        Paragraph("10. Competitive Analysis", S["h2"]),
        table(
            [["Competitor", "Product", "Price"]]
            + [[c.name[:40], (c.product or "-")[:35], _inr(c.price) if c.price else "-"] for c in competitors]
            or [["None recorded", "-", "-"]],
            col_widths=[6 * cm, 6.4 * cm, 4 * cm],
        ),

        Paragraph("11. Business Strengths", S["h2"]),
    ]
    for x in (business.products_services or "").split("\n"):
        if x.strip():
            story.append(Paragraph(f"• {x.strip()}", S["body"]))

    story += [
        Paragraph("12. Weaknesses, Opportunities & Threats", S["h2"]),
        Paragraph("<b>Threats (from risk engine):</b> " + (
            "; ".join(r["title"] for r in risks[:3]) or "None flagged."), S["body"]),
        Paragraph(f"<b>Opportunities:</b> {business.goals or 'Not stated.'}", S["body"]),

        Paragraph("13. Government Schemes (Potentially Applicable)", S["h2"]),
        table(
            [["Scheme", "Authority", "Type"]]
            + [[s["name"][:55], s["authority"][:45], s["funding_type"]] for s in schemes]
            or [["None matched", "-", "-"]],
            col_widths=[6.4 * cm, 7 * cm, 3 * cm],
        ),
        Paragraph("Verify current eligibility on official portals.", S["small"]),

        Paragraph("14. AI Recommendations & Conclusion", S["h2"]),
        Paragraph(
            "Focus first on the top risks above, keep raw-material costs within budget, and "
            "record sales daily. This plan was generated with AI assistance for advisory "
            "purposes only; financial figures come from the deterministic engine and your own "
            "inputs. This is not a guarantee of profit, loan approval, or scheme benefits.",
            S["body"]),
    ]

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return _pdf_response(buf, "business_plan", business, "BUSINESS_PLAN", db)


# ============================================================
# 2) RISK REPORT PDF
# ============================================================

@router.post("/risk")
@limiter.limit(REPORT_LIMIT)
def risk_report(request: Request, business=Depends(get_user_business), db: Session = Depends(get_db)):
    data = _financial_data(db, business)
    fin = compute_financials(data).to_dict() if data else None
    materials = materials_summary(db, business)
    locs = db.query(LocationCandidate).filter(LocationCandidate.business_id == business.id).all()
    loc_scores = [score_location(db, business, l) for l in locs]
    risks = build_risk_assessment(business, fin, materials, loc_scores)

    S = make_styles()
    buf = io.BytesIO()
    doc = make_doc(buf, f"Business Risk Report — {business.name}")
    on_page = on_page_factory(business, "Business Risk Report")

    story: list = [
        Spacer(1, 4.6 * cm),
        Paragraph("Business Risk Report", S["h1"]),
    ]

    # Overall level + summary table
    if fin or materials.get("has_priced_data") or loc_scores:
        level = overall_risk_level(risks)
        counts = {s: sum(1 for r in risks if r["severity"] == s) for s in ("HIGH", "MEDIUM", "LOW")}
        story.append(Paragraph(f"Overall risk level: <b>{level}</b> "
                               f"({counts['HIGH']} high, {counts['MEDIUM']} medium, {counts['LOW']} low).",
                               S["body"]))
        story.append(table(
            [["Category", "Risk", "Severity", "Prob.", "Impact", "Basis"]]
            + [[r["category"][:14], r["title"][:52], r["severity"], f"{r['probability']}/5",
                f"{r['impact']}/5", r["data_basis"]] for r in risks],
            col_widths=[2.8 * cm, 6.6 * cm, 2 * cm, 1.6 * cm, 1.6 * cm, 2.6 * cm],
        ))

        story.append(Paragraph("Risk Details & Mitigation", S["h1"]))
        for i, r in enumerate(risks, 1):
            color = SEV_COLORS.get(r["severity"], "#66736B")
            story.append(Paragraph(
                f"<font color='{color}'><b>{i}. {r['title']} — {r['severity']}</b></font> "
                f"<font size='8' color='#66736B'>({r['category']} · score {r['score']})</font>",
                ParagraphStyle("risk", parent=S["body"], spaceBefore=8)))
            story.append(Paragraph(f"<b>Why:</b> {r['explanation']}", S["body"]))
            story.append(Paragraph(f"<b>Recommended mitigation:</b> {r['mitigation']}", S["body"]))
            story.append(Paragraph(f"<b>Evidence / data basis:</b> {r['data_basis']} — "
                                   "derived from your recorded business data.", S["small"]))
    else:
        story.append(Paragraph(
            "Insufficient data for reliable risk assessment. Add financial numbers and business "
            "information first.", S["body"]))

    story.append(Paragraph("Disclaimer", S["h2"]))
    story.append(Paragraph(
        "Risks are derived by transparent rules from YOUR recorded data. Nothing is generated at "
        "random; where data is missing, the report says so instead of assuming. This is advisory "
        "only, not a guarantee.", S["small"]))

    # Uncompressed so the honesty text is plain-visible in the raw PDF
    # (verifiable, and consistent with the no-hidden-data principle).
    import reportlab.rl_config as _rl
    _rl.pageCompression = 0
    try:
        doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    finally:
        _rl.pageCompression = 1
    return _pdf_response(buf, "risk_report", business, "RISK", db)


# ============================================================
# 3) ACTION PLAN PDF
# ============================================================

@router.post("/action-plan")
@limiter.limit(REPORT_LIMIT)
def action_plan_pdf(request: Request, business=Depends(get_user_business), db: Session = Depends(get_db)):
    data = _financial_data(db, business)
    fin = compute_financials(data).to_dict() if data else None
    materials = materials_summary(db, business)
    locs = db.query(LocationCandidate).filter(LocationCandidate.business_id == business.id).all()
    loc_scores = [score_location(db, business, l) for l in locs]
    risks = build_risk_assessment(business, fin, materials, loc_scores)

    plan = generate_action_plan(business, fin, risks, None)

    # Merge persisted custom items (user-created on the Action Plan page).
    from app.models import ActionPlanItem
    custom = (
        db.query(ActionPlanItem)
        .filter(ActionPlanItem.business_id == business.id, ActionPlanItem.is_custom.is_(True))
        .all()
    )
    done_titles = {
        e.title for e in db.query(ActionPlanItem)
        .filter(ActionPlanItem.business_id == business.id, ActionPlanItem.is_done.is_(True)).all()
    }

    S = make_styles()
    buf = io.BytesIO()
    doc = make_doc(buf, f"Business Action Plan — {business.name}")
    on_page = on_page_factory(business, "Business Action Plan")

    story: list = [
        Spacer(1, 4.6 * cm),
        Paragraph("Business Action Plan", S["h1"]),
        Paragraph(
            f"Structured, time-bound actions for {business.name}, derived from your financial "
            "inputs, recorded risks and raw-material data. Print this and tick items off.", S["body"]),
    ]

    timeframes = ["TODAY", "THIS WEEK", "THIS MONTH", "NEXT 3 MONTHS", "NEXT 6 MONTHS"]
    all_items = [dict(timeframe=it["timeframe"], title=it["title"], description=it["description"],
                      measurable=it["measurable"]) for it in plan]
    all_items += [dict(timeframe=c.timeframe, title=c.title, description=c.description or "",
                       measurable=c.measurable or "", is_done=c.is_done) for c in custom]

    for tf in timeframes:
        items = [it for it in all_items if it["timeframe"].upper() == tf]
        if not items:
            continue
        story.append(Paragraph(tf.replace("_", " ").title(), S["h2"]))
        rows = [["Done", "Action", "Reason / steps", "Done means"]]
        for it in items:
            done = it.get("is_done") or it["title"] in done_titles
            rows.append([
                "[x]" if done else "[ ]",
                it["title"][:60],
                (it["description"] or "-")[:120],
                (it["measurable"] or "-")[:60],
            ])
        story.append(table(rows, col_widths=[1.2 * cm, 5.4 * cm, 6.6 * cm, 3.3 * cm]))

    story += [
        Paragraph("Status Tracking", S["h2"]),
        Paragraph("Mark each item [x] when complete. Review this plan weekly and update your "
                  "numbers in the app so the next plan reflects progress.", S["body"]),
        Paragraph("Disclaimer", S["h2"]),
        Paragraph("Actions are generated from your recorded data by transparent rules. This is "
                  "advisory only.", S["small"]),
    ]

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return _pdf_response(buf, "action_plan", business, "ACTION_PLAN", db)
