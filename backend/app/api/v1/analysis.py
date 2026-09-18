from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_user_business
from app.core.database import get_db
from app.financial.engine import compute_cashflow, compute_financials
from app.models import (
    ActionPlanItem, Business, FinancialInput, FinancialProjection, FundingPlan, LoanReadiness,
    MarketAnalysis, RiskItem,
)
from app.schemas.analysis import ActionItemIn
from app.services.risk_engine import build_risk_assessment, overall_risk_level
from app.services.scoring import compute_business_health, compute_loan_readiness
from app.services.market_analysis import build_market_context, build_swot, compute_market_opportunity
from app.services.scheme_engine import match_schemes
from app.services.action_plan import generate_action_plan
from app.services.raw_materials import materials_summary
from app.services.location_opportunity import score_location
from app.core.cache import cached_analysis

router = APIRouter(prefix="/business/{business_id}", tags=["analysis"])

INPUT_COLS = ("initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
              "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold")


def _get_financial_inputs(db: Session, business: Business) -> dict | None:
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        return None
    return {c: getattr(fi, c) for c in INPUT_COLS}


def _fresh_financials(db: Session, business: Business):
    data = _get_financial_inputs(db, business)
    return compute_financials(data).to_dict() if data else None


@router.get("/market")
@cached_analysis("market", ttl=900)
def market(business=Depends(get_user_business), db: Session = Depends(get_db)):
    competitors = list(business.competitors)

    # Averaging recorded competitor prices gives the user a real local price
    # benchmark (ESTIMATED: their own sample, not an official statistic).
    comp_prices = [c.price for c in competitors if c.price is not None and c.price > 0]
    avg_price = round(sum(comp_prices) / len(comp_prices), 2) if comp_prices else None

    analysis = {
        "stage": business.stage,
        "demand_indicators": [
            {"indicator": "Stated monthly sales", "value": business.monthly_sales, "basis": "REAL DATA"},
            {"indicator": "Stated customers per month", "value": business.customers_per_month, "basis": "REAL DATA"},
        ],
        "customer_segments": (business.products_services or "").split("\n")[:5] if business.products_services else [],
        "competitors_mentioned": [
            {"name": c.name, "product": c.product, "price": c.price, "location": c.location,
             "strength": c.strength, "weakness": c.weakness}
            for c in competitors
        ],
        "pricing": {
            "typical_price": (business.extra or {}).get("typical_price"),
            "competitor_avg_price": avg_price,
            "basis": "ESTIMATED (average of competitor prices you recorded)" if avg_price else None,
        },
        "transportation": {"connected": bool(business.block or business.district), "notes": None},
        "seasonality": {"notes": business.category.seasonality_note if business.category else None},
    }
    score = compute_market_opportunity(analysis)
    swot = build_swot(business, _fresh_financials(db, business), [])
    if competitors:
        swot["threats"] = swot.get("threats", []) + [
            f"Local competitor: {c.name}" + (f" ({c.location})" if c.location else "")
            for c in competitors[:3]
        ]
    context = build_market_context(business)

    ma = MarketAnalysis(business_id=business.id, data={**analysis, "swot": swot}, opportunity_score=score["score"])
    db.add(ma)
    db.commit()

    return {**analysis, "swot": swot, "opportunity": score, "context": context}


@router.post("/market/competitor-price")
def competitor_price(payload: dict, business=Depends(get_user_business), db: Session = Depends(get_db)):
    """User-recorded local price — stored as REAL DATA in the pricing context."""
    price = payload.get("typical_price")
    if not isinstance(price, (int, float)) or price <= 0:
        raise HTTPException(status_code=400, detail="Provide a positive price")
    extra = business.extra or {}
    extra["typical_price"] = price
    business.extra = extra
    db.commit()
    return {"ok": True, "typical_price": price, "basis": "REAL DATA (user-recorded)"}


@router.get("/risks")
@cached_analysis("risks", ttl=600)
def risks(business=Depends(get_user_business), db: Session = Depends(get_db)):
    fin = _fresh_financials(db, business)
    # Optional context for RAW_MATERIAL / LOCATION risk categories (real data only).
    try:
        mat = materials_summary(db, business) if business.id else None
    except Exception:  # noqa: BLE001 — context must never break the risks endpoint
        mat = None
    loc_analyses = []
    try:
        from app.models import LocationCandidate
        locs = db.query(LocationCandidate).filter(LocationCandidate.business_id == business.id).all()
        loc_analyses = [score_location(db, business, l) for l in locs]
    except Exception:  # noqa: BLE001
        loc_analyses = []
    risk_list = build_risk_assessment(business, fin, mat, loc_analyses)

    # persist snapshot
    db.query(RiskItem).filter(RiskItem.business_id == business.id).delete()
    for r in risk_list:
        db.add(RiskItem(
            business_id=business.id, category=r["category"], title=r["title"],
            probability=r["probability"], impact=r["impact"], score=r["score"],
            severity=r["severity"], explanation=r["explanation"], mitigation=r["mitigation"],
            data_basis=r["data_basis"],
        ))
    db.commit()

    return {"risks": risk_list, "overall_level": overall_risk_level(risk_list)}


@router.get("/health-score")
@cached_analysis("health", ttl=600)
def health_score(business=Depends(get_user_business), db: Session = Depends(get_db)):
    fin = _fresh_financials(db, business)
    risk_list = build_risk_assessment(business, fin)
    risk_level = overall_risk_level(risk_list)

    competitors = list(business.competitors)
    analysis = {
        "stage": business.stage,
        "demand_indicators": [{"indicator": "sales", "value": business.monthly_sales}],
        "competitors_mentioned": [{"name": c.name} for c in competitors],
        "pricing": {"typical_price": (business.extra or {}).get("typical_price")},
        "transportation": {"connected": bool(business.block or business.district)},
        "seasonality": {"notes": business.category.seasonality_note if business.category else None},
    }
    market_score = compute_market_opportunity(analysis)["score"]

    # loan readiness (needs cashflow)
    loan = None
    if fin:
        cf = compute_cashflow(fin, 6)
        loan = compute_loan_readiness(business, fin, cf)

    health = compute_business_health(business, fin, market_score, loan["score"] if loan else None, risk_level)
    return {"health": health, "loan": loan, "risk_level": risk_level, "market_score": market_score}


@router.post("/funding-plan")
def funding_plan(business=Depends(get_user_business), db: Session = Depends(get_db)):
    fin = _fresh_financials(db, business)
    if not fin:
        raise HTTPException(status_code=400, detail="Enter your financial numbers first")

    working_capital = fin["working_capital_requirement"]
    equipment = float((business.extra or {}).get("equipment_needed") or 0) or fin.get("initial_investment", 0) * 0.4
    emergency = max(15000.0, float(business.monthly_expenses or 0) * 1.0)
    total = fin["initial_investment"] + working_capital + emergency
    promoter = float(business.investment_available or 0)
    debt = max(0.0, total - promoter)
    gap = max(0.0, total - promoter)

    plan = {
        "promoter_contribution": promoter,
        "debt_requirement": debt,
        "working_capital": working_capital,
        "emergency_buffer": emergency,
        "total_requirement": total,
        "funding_gap": gap,
        "rationale": {
            "equipment_share": "Equipment assumed ~40% of initial investment if not specified (ESTIMATED).",
            "working_capital": f"{fin.get('working_capital_months', 3)} months of operating cash needs (engine-computed).",
            "emergency_buffer": "One month of expenses as emergency buffer (min ₹15,000) (ESTIMATED).",
            "note": "All figures derive from the deterministic financial engine and your stated inputs.",
        },
    }
    # persist
    fp = FundingPlan(
        business_id=business.id, promoter_contribution=promoter, debt_requirement=debt,
        working_capital=working_capital, emergency_buffer=emergency,
        total_requirement=total, funding_gap=gap, rationale=plan["rationale"],
    )
    db.add(fp)
    db.commit()
    return plan


@router.get("/loan-readiness")
def loan_readiness(business=Depends(get_user_business), db: Session = Depends(get_db)):
    fin = _fresh_financials(db, business)
    if not fin:
        raise HTTPException(status_code=400, detail="Enter your financial numbers first")
    cf = compute_cashflow(fin, 6)
    loan = compute_loan_readiness(business, fin, cf)
    lr = LoanReadiness(
        business_id=business.id, score=loan["score"], factors=loan["factors"],
        strong_areas=loan["strong_areas"], weak_areas=loan["weak_areas"],
        missing_requirements=loan["missing_requirements"], recommendations=loan["recommendations"],
    )
    db.add(lr)
    db.commit()
    return loan


@router.get("/action-plan")
@cached_analysis("action_plan", ttl=600)
def action_plan(business=Depends(get_user_business), db: Session = Depends(get_db)):
    fin = _fresh_financials(db, business)
    risk_list = build_risk_assessment(business, fin)
    loan = None
    if fin:
        cf = compute_cashflow(fin, 6)
        loan = compute_loan_readiness(business, fin, cf)

    items = generate_action_plan(business, fin, risk_list, loan)

    # Preserve user-added custom items and completion state of matching engine
    # items, then replace the engine-generated part of the stored plan.
    existing = db.query(ActionPlanItem).filter(ActionPlanItem.business_id == business.id).all()
    custom = [
        {"timeframe": e.timeframe, "title": e.title, "description": e.description,
         "measurable": e.measurable, "is_done": e.is_done, "is_custom": True}
        for e in existing if e.is_custom
    ]
    done_titles = {e.title for e in existing if e.is_done}
    db.query(ActionPlanItem).filter(ActionPlanItem.business_id == business.id).delete()
    for it in items:
        db.add(ActionPlanItem(
            business_id=business.id, timeframe=it["timeframe"], title=it["title"],
            description=it["description"], measurable=it["measurable"],
            is_done=it["title"] in done_titles,
        ))
    for it in custom:
        db.add(ActionPlanItem(business_id=business.id, **it))
    db.commit()

    out = items + custom
    return {"items": out}


@router.post("/action-plan/items", response_model=None)
def add_action_item(payload: ActionItemIn, business=Depends(get_user_business),
                    db: Session = Depends(get_db)):
    """Add a user-created action item (is_custom=True, never overwritten)."""
    item = ActionPlanItem(
        business_id=business.id, timeframe=payload.timeframe, title=payload.title,
        description=payload.description, measurable=payload.measurable,
        is_done=False, is_custom=True,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id, "timeframe": item.timeframe, "title": item.title,
        "description": item.description, "measurable": item.measurable,
        "is_done": item.is_done, "is_custom": True,
    }


@router.patch("/action-plan/items/{item_id}")
def update_action_item(item_id: int, payload: dict, business=Depends(get_user_business),
                       db: Session = Depends(get_db)):
    """Mark an action item done/undone (or edit its text)."""
    item = db.get(ActionPlanItem, item_id)
    if item is None or item.business_id != business.id:
        raise HTTPException(status_code=404, detail="Action item not found")
    if "is_done" in payload:
        item.is_done = bool(payload["is_done"])
    if "title" in payload and isinstance(payload["title"], str) and payload["title"].strip():
        item.title = payload["title"].strip()[:250]
    if "timeframe" in payload and isinstance(payload["timeframe"], str):
        item.timeframe = payload["timeframe"][:20]
    db.commit()
    return {"ok": True, "id": item.id, "is_done": item.is_done}


@router.delete("/action-plan/items/{item_id}")
def delete_action_item(item_id: int, business=Depends(get_user_business), db: Session = Depends(get_db)):
    item = db.get(ActionPlanItem, item_id)
    if item is None or item.business_id != business.id:
        raise HTTPException(status_code=404, detail="Action item not found")
    db.delete(item)
    db.commit()
    return {"ok": True}


@router.get("/schemes")
@cached_analysis("schemes", ttl=1800)
def schemes(business=Depends(get_user_business), db: Session = Depends(get_db)):
    return {"schemes": match_schemes(db, business)}


@router.get("/trends")
def trends(business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Real history only: derived from stored financial projections over time.

    Returns per-metric trend arrows ONLY when at least two projections exist.
    No fabricated data: with a single projection there is no trend, and the
    response says so explicitly via `has_history: false`.
    """
    projections = (
        db.query(FinancialProjection)
        .filter(FinancialProjection.business_id == business.id)
        .order_by(FinancialProjection.created_at.asc())
        .all()
    )
    if len(projections) < 2:
        return {"has_history": False, "metrics": {}}

    def metric(key: str):
        values = [
            {"value": p.result.get(key), "at": str(p.created_at)}
            for p in projections
            if p.result and p.result.get(key) is not None
        ]
        if len(values) < 2:
            return None
        first, last = values[0]["value"], values[-1]["value"]
        if first == 0:
            direction = "up" if last > 0 else ("down" if last < 0 else "flat")
            change_pct = None
        else:
            change_pct = round((last - first) / abs(first) * 100, 1)
            direction = "up" if change_pct > 0 else ("down" if change_pct < 0 else "flat")
        return {"first": first, "latest": last, "change_pct": change_pct, "direction": direction}

    metrics = {}
    for key in ("monthly_revenue", "net_profit", "profit_margin", "fixed_costs", "variable_costs"):
        m = metric(key)
        if m:
            metrics[key] = m

    history = [
        {
            "at": str(p.created_at),
            "monthly_revenue": p.result.get("monthly_revenue"),
            "net_profit": p.result.get("net_profit"),
            "profit_margin": p.result.get("profit_margin"),
        }
        for p in projections
        if p.result
    ]
    return {"has_history": bool(metrics), "metrics": metrics, "history": history}
