"""Transparent, rule-based risk engine. No randomness. No LLM.

Every risk carries a data_basis label so users know what it is derived from.
Score = probability (1-5) x impact (1-5). Severity: >=12 HIGH, >=6 MEDIUM, else LOW.
"""
from __future__ import annotations


def severity_of(score: float) -> str:
    if score >= 12:
        return "HIGH"
    if score >= 6:
        return "MEDIUM"
    return "LOW"


def _risk(category, title, probability, impact, explanation, mitigation, basis="AI INFERENCE") -> dict:
    score = round(probability * impact, 1)
    return {
        "category": category,
        "title": title,
        "probability": probability,
        "impact": impact,
        "score": score,
        "severity": severity_of(score),
        "explanation": explanation,
        "mitigation": mitigation,
        "data_basis": basis,
    }


def build_risk_assessment(business, financial_result: dict | None) -> list[dict]:
    """Derive risks from real user inputs + deterministic financial results."""
    risks: list[dict] = []

    stage = (business.stage or "IDEA").upper()
    monthly_sales = float(business.monthly_sales or 0)
    monthly_expenses = float(business.monthly_expenses or 0)
    investment = float(business.investment_available or 0)
    problems = (business.current_problems or "").lower()
    employees = int(business.employees or 0)
    category = business.category.name if business.category else ""

    # --- Financial risk ---
    if financial_result:
        npm = financial_result.get("profit_margin", 0)
        be_reached = financial_result.get("margin_of_safety_pct", 0) > 0
        if npm < 0:
            risks.append(_risk(
                "FINANCIAL", "Business is currently loss-making at entered numbers",
                5, 5,
                f"Your net profit margin is {npm}% — costs exceed revenue every month.",
                "Reduce one major cost or increase volume/price before scaling up.",
                "REAL DATA",
            ))
        elif npm < 10:
            risks.append(_risk(
                "FINANCIAL", "Very thin profit margin",
                4, 4,
                f"Net margin is only {npm}%. A small cost increase can wipe out profit.",
                "Target a 15-20% margin by price testing and supplier negotiation.",
                "REAL DATA",
            ))
        else:
            risks.append(_risk(
                "FINANCIAL", "Margin may shrink with competition",
                2, 3,
                f"Current margin is healthy ({npm}%), but new entrants may pressure prices.",
                "Build customer loyalty now; keep a price buffer of 5-10%.",
                "AI INFERENCE",
            ))
        if not be_reached:
            risks.append(_risk(
                "FINANCIAL", "Sales are below break-even",
                4, 5,
                "You have not yet reached the break-even point based on your numbers.",
                "Increase monthly units sold towards the break-even target before big spending.",
                "REAL DATA",
            ))

    # --- Financial buffers ---
    if investment < 3 * monthly_expenses and monthly_expenses > 0:
        risks.append(_risk(
            "FINANCIAL", "Low cash buffer",
            4, 4,
            f"Available investment (₹{investment:,.0f}) covers less than 3 months of expenses (₹{monthly_expenses:,.0f}/mo).",
            "Keep at least 3 months of expenses aside as an emergency buffer.",
            "REAL DATA",
        ))

    # --- Demand risk ---
    if monthly_sales == 0:
        risks.append(_risk(
            "DEMAND", "No recorded sales yet",
            4, 4,
            "You have not entered any monthly sales, so demand is unproven.",
            "Do a 2-week mini launch and record actual orders before full investment.",
            "REAL DATA",
        ))
    elif monthly_expenses > 0 and monthly_sales < monthly_expenses:
        risks.append(_risk(
            "DEMAND", "Sales do not cover expenses",
            4, 5,
            f"Monthly sales (₹{monthly_sales:,.0f}) are below monthly expenses (₹{monthly_expenses:,.0f}).",
            "Test 2-3 ways to add customers: referrals, discounts for bulk, weekly market stalls.",
            "REAL DATA",
        ))

    # --- Competition risk ---
    if "competition" in problems or "competitor" in problems:
        risks.append(_risk(
            "COMPETITION", "Competition reported as a problem",
            4, 4,
            "You listed competition among your current problems.",
            "Differentiate: better quality, home delivery, or a product others don't sell.",
            "REAL DATA",
        ))
    else:
        risks.append(_risk(
            "COMPETITION", "Local competitors may copy the idea",
            3, 3,
            "Rural markets see fast imitation when a business becomes visibly profitable.",
            "Build relationships with regular customers and keep quality consistent.",
            "AI INFERENCE",
        ))

    # --- Supply chain risk ---
    if "supply" in problems or "raw material" in problems or "material" in problems:
        risks.append(_risk(
            "SUPPLY_CHAIN", "Raw material supply reported as a problem",
            4, 4,
            "You mentioned supply/raw material issues.",
            "Identify 2-3 alternate suppliers and compare prices every quarter.",
            "REAL DATA",
        ))
    else:
        risks.append(_risk(
            "SUPPLY_CHAIN", "Single supplier dependence",
            3, 3,
            "Most small units depend on 1-2 local suppliers; any disruption stops production.",
            "Keep a 2-week material buffer and a backup supplier list.",
            "AI INFERENCE",
        ))

    # --- Operational risk ---
    if employees == 0:
        risks.append(_risk(
            "OPERATIONAL", "Single-person operation",
            3, 4,
            "No employees reported — illness or family duties can stop the business.",
            "Train one family member as backup for daily operations.",
            "REAL DATA",
        ))

    # --- Seasonality risk ---
    seasonal_categories = ("food processing", "agriculture", "dairy", "handicraft", "textile", "tailoring")
    if category and any(s in category.lower() for s in seasonal_categories):
        risks.append(_risk(
            "SEASONALITY", "Seasonal demand swings",
            3, 3,
            f"'{category}' businesses usually see demand change with seasons and festivals.",
            "Plan a secondary product for the off-season; save surplus from peak months.",
            "ESTIMATED",
        ))

    # --- Regulatory risk ---
    risks.append(_risk(
        "REGULATORY", "Licences and registrations may be pending",
        3, 2,
        "FSSAI (food), GST, or Udyam registration is often required and checked during loan processing.",
        "Verify required licences for your category on official portals; keep copies ready.",
        "AI INFERENCE",
    ))

    # --- Market risk (umbrella) ---
    if stage == "IDEA":
        risks.append(_risk(
            "MARKET", "Unvalidated business idea",
            4, 4,
            "The business is at idea stage; real customer demand is not yet tested.",
            "Talk to at least 10 potential customers before spending on equipment.",
            "REAL DATA",
        ))

    # Sort by score descending so the biggest risk shows first
    risks.sort(key=lambda r: r["score"], reverse=True)
    return risks


def overall_risk_level(risks: list[dict]) -> str:
    if not risks:
        return "LOW"
    high = sum(1 for r in risks if r["severity"] == "HIGH")
    medium = sum(1 for r in risks if r["severity"] == "MEDIUM")
    if high >= 2:
        return "HIGH"
    if high == 1:
        return "MEDIUM-HIGH"
    if medium >= 2:
        return "MEDIUM"
    return "LOW"
