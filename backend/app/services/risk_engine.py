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


def build_risk_assessment(business, financial_result: dict | None,
                          materials_summary: dict | None = None,
                          location_analyses: list[dict] | None = None) -> list[dict]:
    """Derive risks from real user inputs + deterministic financial results.

    materials_summary / location_analyses are optional outputs from the
    raw-materials and location services; when present they enable
    RAW_MATERIAL and LOCATION risk categories — always from recorded data.
    """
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

    # --- Raw material price risk (only from recorded prices/history) ---
    if materials_summary and materials_summary.get("has_priced_data"):
        top = materials_summary.get("top_cost_material")
        if top and top.get("share_pct") is not None and top["share_pct"] >= 40:
            risks.append(_risk(
                "RAW_MATERIAL", f"Heavy dependence on one material: {top['name']}",
                4, 4,
                f"{top['name']} is {top['share_pct']}% of your monthly material cost "
                f"(₹{top['monthly_cost']:,.0f}). A price spike there hits the whole business.",
                "Compare 3 suppliers for this material and agree a fixed monthly rate if possible.",
                "REAL DATA",
            ))
        # Historical volatility: any material that rose >10% between its last two
        # recorded prices is a real, observed increase — not an estimate.
        risers = []
        for row in materials_summary.get("materials", []):
            chg = row.get("price_change_pct")
            if chg is not None and chg > 10:
                risers.append(f"{row['name']} (+{chg}%)")
        if risers:
            risks.append(_risk(
                "RAW_MATERIAL", "Raw material prices rising (recorded history)",
                4, 3,
                "Your own price records show increases: " + ", ".join(risers[:3]) + ".",
                "Buy non-perishables in bulk before further increases; renegotiate with suppliers.",
                "REAL DATA",
            ))
        unpriced = materials_summary.get("unpriced_count", 0)
        if unpriced:
            risks.append(_risk(
                "RAW_MATERIAL", f"{unpriced} raw material(s) without price data",
                3, 2,
                f"{unpriced} tracked material(s) have no recorded price, so your real "
                "material cost may be higher than calculated.",
                "Enter local prices for all materials on the Materials page for accurate financials.",
                "REAL DATA",
            ))

    # --- Location risk (only from recorded candidate data) ---
    if location_analyses:
        scored = [a for a in location_analyses if a.get("score") is not None]
        if scored:
            worst = min(scored, key=lambda a: a["score"])
            if worst["score"] < 50:
                risks.append(_risk(
                    "LOCATION", f"Weak opportunity at {worst['label']}",
                    3, 3,
                    f"{worst['label']} scores {worst['score']}/100 on the factors you recorded "
                    "(demand, competition, costs).",
                    "Compare candidate locations and favour the higher-scoring factors you can verify.",
                    "REAL DATA",
                ))
            # Missing-data risk: candidate list exists but factors are gaps
            thin = [a for a in scored if a.get("scored_components", 0) < a.get("total_components", 6) * 0.5]
            if thin:
                risks.append(_risk(
                    "LOCATION", "Location analysis has many data gaps",
                    3, 2,
                    f"{len(thin)} candidate location(s) are missing observations for more than "
                    "half the scoring factors — scores rest on little evidence.",
                    "Visit each location and record demand, competition, rent and supplier access.",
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
