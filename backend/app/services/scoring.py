"""Transparent, rule-based scoring. No randomness. No LLM.

Business Health Score (0-100) and Loan Readiness Score (0-100).
Every component carries earned points, max points, and a human explanation.
"""
from __future__ import annotations


SCORING_RULES = {
    "business_health": {
        "financial_health": {"max": 30, "rule": "Profit margin (0-15) + margin of safety above break-even (0-15)"},
        "market_opportunity": {"max": 20, "rule": "Market opportunity score from market analysis (0-20)"},
        "operational_readiness": {"max": 15, "rule": "Location set (3) + products defined (4) + category chosen (4) + employees/process noted (4)"},
        "growth_potential": {"max": 15, "rule": "Stage (0-5) + goals defined (5) + investment headroom (0-5)"},
        "loan_readiness": {"max": 10, "rule": "Loan readiness score x 10%"},
        "risk": {"max": 10, "rule": "10 minus risk level: LOW=10, MEDIUM=6, MEDIUM-HIGH=3, HIGH=0"},
    },
    "loan_readiness": {
        "revenue_consistency": {"max": 15, "rule": "Monthly sales recorded and above zero (15), partial if low"},
        "profitability": {"max": 15, "rule": "Positive net margin (15), thin margin (8), loss (0)"},
        "cash_flow": {"max": 15, "rule": "Positive projected closing cash over 6 months (15), negative dips (5-10)"},
        "promoter_contribution": {"max": 15, "rule": "Investment available vs funding requirement ratio"},
        "existing_debt": {"max": 10, "rule": "No existing debt reported (10)"},
        "documentation": {"max": 15, "rule": "Aadhaar/PAN/bank stated in profile extras (5 each)"},
        "business_registration": {"max": 10, "rule": "Udyam/GST/FSSAI registration noted (10)"},
        "financial_records": {"max": 5, "rule": "Sales and expenses both recorded (5)"},
    },
}


def _component(name: str, earned: float, mx: float, explanation: str) -> dict:
    return {
        "component": name,
        "earned": round(min(max(earned, 0.0), mx), 1),
        "max": mx,
        "explanation": explanation,
    }


def compute_business_health(
    business,
    financial_result: dict | None,
    market_score: float | None,
    loan_score: float | None,
    risk_level: str,
) -> dict:
    components = []

    # --- Financial health (30) ---
    fin = 0.0
    if financial_result:
        npm = financial_result.get("profit_margin", 0)
        if npm >= 20:
            fin += 15
            expl = f"Strong net margin {npm}% (full 15 points)."
        elif npm >= 10:
            fin += 10
            expl = f"Decent net margin {npm}% (10/15)."
        elif npm > 0:
            fin += 5
            expl = f"Thin margin {npm}% (5/15)."
        else:
            expl = f"Loss-making at current numbers (0/15)."
        mos = financial_result.get("margin_of_safety_pct", 0)
        if mos >= 30:
            fin += 15
            expl += f" Sales {mos}% above break-even (full 15)."
        elif mos > 0:
            fin += 8
            expl += f" Sales {mos}% above break-even (8/15)."
        else:
            expl += " Sales below break-even (0/15)."
    else:
        expl = "No financial data entered yet (0/30)."
    components.append(_component("financial_health", fin, 30, expl))

    # --- Market opportunity (20) ---
    if market_score is not None:
        mkt = market_score * 0.20
        mexpl = f"Market opportunity score {market_score}/100 x 20% = {mkt:.1f} points."
    else:
        mkt = 0.0
        mexpl = "Market analysis not run yet (0/20)."
    components.append(_component("market_opportunity", mkt, 20, mexpl))

    # --- Operational readiness (15) ---
    ops = 0.0
    oexpl = []
    if business.state and business.district:
        ops += 3
        oexpl.append("location complete (3)")
    if business.products_services:
        ops += 4
        oexpl.append("products defined (4)")
    if business.category_id:
        ops += 4
        oexpl.append("category chosen (4)")
    if business.employees or business.customers_per_month:
        ops += 4
        oexpl.append("operations info present (4)")
    components.append(_component(
        "operational_readiness", ops, 15,
        "Operational readiness: " + ("; ".join(oexpl) if oexpl else "no operational data yet") + "."
    ))

    # --- Growth potential (15) ---
    growth = 0.0
    gexpl = []
    stage_points = {"IDEA": 2, "STARTING": 3, "EXISTING": 4, "EXPANSION": 5, "STRUGGLING": 1}
    growth += stage_points.get((business.stage or "IDEA").upper(), 2)
    gexpl.append(f"stage {business.stage} ({stage_points.get((business.stage or '').upper(), 2)})")
    if business.goals:
        growth += 5
        gexpl.append("goals defined (5)")
    inv = float(business.investment_available or 0)
    fr = float(business.funding_requirement or 0)
    if fr > 0 and inv >= fr:
        growth += 5
        gexpl.append("self-funded headroom (5)")
    elif fr == 0 and inv > 0:
        growth += 3
        gexpl.append("some investment available (3)")
    components.append(_component("growth_potential", growth, 15, "Growth potential: " + "; ".join(gexpl) + "."))

    # --- Loan readiness (10) ---
    if loan_score is not None:
        lr = loan_score * 0.10
        lexpl = f"Loan readiness {loan_score}/100 x 10% = {lr:.1f} points."
    else:
        lr = 0.0
        lexpl = "Loan readiness not assessed yet (0/10)."
    components.append(_component("loan_readiness", lr, 10, lexpl))

    # --- Risk (10) ---
    risk_pts = {"LOW": 10, "MEDIUM": 6, "MEDIUM-HIGH": 3, "HIGH": 0}.get(risk_level, 5)
    components.append(_component("risk", risk_pts, 10, f"Overall risk level {risk_level} maps to {risk_pts}/10."))

    total = round(sum(c["earned"] for c in components), 1)
    return {
        "score": total,
        "max": 100,
        "components": components,
        "rules": SCORING_RULES["business_health"],
    }


def compute_loan_readiness(business, financial_result: dict | None, cashflow: dict | None, profile=None) -> dict:
    factors = []

    # Revenue consistency (15)
    sales = float(business.monthly_sales or 0)
    if sales > 0:
        rev = 15.0
        rexpl = f"Monthly sales recorded: ₹{sales:,.0f}."
    else:
        rev = 0.0
        rexpl = "No monthly sales recorded."
    factors.append(_component("revenue_consistency", rev, 15, rexpl))

    # Profitability (15)
    if financial_result:
        npm = financial_result.get("profit_margin", 0)
        if npm >= 15:
            pf, pexpl = 15.0, f"Net margin {npm}% is healthy."
        elif npm > 0:
            pf, pexpl = 8.0, f"Thin net margin {npm}%."
        else:
            pf, pexpl = 0.0, f"Negative margin {npm}%."
    else:
        pf, pexpl = 0.0, "No financial data."
    factors.append(_component("profitability", pf, 15, pexpl))

    # Cash flow (15)
    if cashflow and cashflow.get("rows"):
        neg = cashflow.get("negative_months") or []
        if not neg:
            cf, cexpl = 15.0, "Projected cash stays positive across the forecast."
        elif len(neg) <= 2:
            cf, cexpl = 8.0, f"Cash dips negative in {len(neg)} month(s)."
        else:
            cf, cexpl = 4.0, f"Cash negative in {len(neg)} months."
    else:
        cf, cexpl = 0.0, "No cash-flow forecast yet."
    factors.append(_component("cash_flow", cf, 15, cexpl))

    # Promoter contribution (15)
    fr = float(business.funding_requirement or 0)
    inv = float(business.investment_available or 0)
    if fr > 0:
        ratio = inv / fr
        if ratio >= 0.25:
            pc, pcexpl = 15.0, f"Contribution ₹{inv:,.0f} is {ratio*100:.0f}% of funding need (banks usually want 10-25%)."
        elif ratio > 0:
            pc, pcexpl = 7.0, f"Contribution ₹{inv:,.0f} covers {ratio*100:.0f}% of the funding need."
        else:
            pc, pcexpl = 0.0, "No contribution stated against funding requirement."
    else:
        pc, pcexpl = 5.0, "No funding requirement stated; contribution cannot be judged (neutral 5)."
    factors.append(_component("promoter_contribution", pc, 15, pcexpl))

    # Existing debt (10)
    extra = business.extra or {}
    has_debt = bool(extra.get("existing_debt"))
    factors.append(_component("existing_debt", 0.0 if has_debt else 10.0, 10,
                              "Existing debt reported." if has_debt else "No existing debt reported."))

    # Documentation (15)
    docs = extra.get("documents") or {}
    doc_points = 0.0
    doc_have = []
    for k in ("aadhaar", "pan", "bank_account"):
        if docs.get(k):
            doc_points += 5
            doc_have.append(k)
    factors.append(_component("documentation", doc_points, 15,
                              "Have: " + ", ".join(doc_have) + "." if doc_have else "No KYC documents marked."))

    # Business registration (10)
    reg = extra.get("registrations") or []
    reg_pts = min(10.0, 5.0 * len(reg))
    factors.append(_component("business_registration", reg_pts, 10,
                              "Registered: " + ", ".join(reg) + "." if reg else "No Udyam/GST/FSSAI registration recorded."))

    # Financial records (5)
    fr_pts = 5.0 if (sales > 0 and float(business.monthly_expenses or 0) > 0) else 0.0
    factors.append(_component("financial_records", fr_pts, 5,
                              "Sales and expenses recorded." if fr_pts else "Record sales AND expenses regularly."))

    score = round(sum(f["earned"] for f in factors), 1)
    strong = [f for f in factors if f["earned"] >= f["max"] * 0.8]
    weak = [f for f in factors if f["earned"] < f["max"] * 0.5]

    recommendations = []
    for w in weak:
        if w["component"] == "documentation":
            recommendations.append("Keep Aadhaar, PAN and bank account details ready — needed for every scheme application.")
        elif w["component"] == "business_registration":
            recommendations.append("Register on Udyam portal (free) — it unlocks many government schemes and loan trusts.")
        elif w["component"] == "financial_records":
            recommendations.append("Record daily sales and expenses for 30 days — banks ask for 6-12 months of records.")
        elif w["component"] == "promoter_contribution":
            recommendations.append("Save towards 10-25% promoter contribution — it greatly improves loan approval chances.")
        elif w["component"] == "cash_flow":
            recommendations.append("Fix the months where cash goes negative before applying for a loan.")
        elif w["component"] == "profitability":
            recommendations.append("Improve profit margin to at least 10-15% before applying for credit.")
        elif w["component"] == "revenue_consistency":
            recommendations.append("Build 6 months of consistent sales history before applying.")

    return {
        "score": score,
        "factors": factors,
        "strong_areas": [f["component"] for f in strong],
        "weak_areas": [f["component"] for f in weak],
        "missing_requirements": [f["component"] for f in factors if f["earned"] == 0],
        "recommendations": recommendations,
        "disclaimer": "This is an advisory score only. It is NOT a guarantee of loan approval. Final decision rests with the lender.",
        "rules": SCORING_RULES["loan_readiness"],
    }
