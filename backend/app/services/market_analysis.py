"""Market analysis: transparent component scoring, hyper-local framing.

Data provenance labels:
- REAL DATA: from user's own inputs
- ESTIMATED: derived from user data with stated assumptions
- AI INFERENCE: model-generated reasoning, must be verified on the ground
- NO DATA: we cannot say anything reliable
"""
from __future__ import annotations


def compute_market_opportunity(analysis: dict) -> dict:
    """Score 0-100 from six components. Each has earned/max and explanation."""
    demand = analysis.get("demand_indicators") or []
    competitors = analysis.get("competitors_mentioned") or []
    segments = analysis.get("customer_segments") or []
    seasonality = analysis.get("seasonality") or {}
    pricing = analysis.get("pricing") or {}

    comps = []

    # Demand (30): more positive demand indicators = higher
    n_demand = len([d for d in demand if isinstance(d, dict) and d.get("indicator")])
    d_earned = min(30.0, n_demand * 7.5)
    comps.append({
        "component": "Demand", "earned": d_earned, "max": 30,
        "explanation": f"{n_demand} demand indicator(s) identified" + ("" if n_demand else " — none yet; validate locally."),
    })

    # Competition (20): fewer competitors = better (we know about)
    n_comp = len(competitors)
    if n_comp == 0:
        c_earned, c_expl = 12.0, "No competitors recorded — unknown, not necessarily good. Add local competitors for a real score."
    elif n_comp <= 2:
        c_earned, c_expl = 20.0, f"Only {n_comp} competitor(s) recorded — room to enter."
    elif n_comp <= 4:
        c_earned, c_expl = 12.0, f"{n_comp} competitors recorded — moderately contested."
    else:
        c_earned, c_expl = 6.0, f"{n_comp} competitors recorded — crowded market."
    comps.append({"component": "Competition", "earned": c_earned, "max": 20, "explanation": c_expl})

    # Pricing (20): healthy price vs cost structure. Real user-recorded price
    # beats the average of recorded competitor prices beats nothing recorded.
    price = pricing.get("typical_price") if isinstance(pricing, dict) else None
    avg_price = pricing.get("competitor_avg_price") if isinstance(pricing, dict) else None
    if price:
        p_earned, p_expl = 15.0, f"Typical local price ₹{price} recorded — pricing context exists."
    elif avg_price:
        p_earned, p_expl = 12.0, f"Competitor prices you record average ₹{avg_price} — decent benchmark."
    else:
        p_earned, p_expl = 8.0, "No local price benchmarks yet — survey 3-5 sellers."
    comps.append({"component": "Pricing", "earned": p_earned, "max": 20, "explanation": p_expl})

    # Accessibility (10): how reachable the village market is (from transport notes)
    transport = analysis.get("transportation") or {}
    if isinstance(transport, dict) and transport.get("connected"):
        a_earned, a_expl = 10.0, str(transport.get("notes") or "Location connected to markets.")
    else:
        a_earned, a_expl = 5.0, "Transport connectivity not assessed."
    comps.append({"component": "Accessibility", "earned": a_earned, "max": 10, "explanation": a_expl})

    # Seasonality (10): stable demand scores higher
    season_note = seasonality.get("notes") if isinstance(seasonality, dict) else None
    if season_note and "high" in str(season_note).lower():
        s_earned, s_expl = 10.0, "Peak season demand expected."
    elif season_note:
        s_earned, s_expl = 6.0, "Seasonal variation expected — plan off-season products."
    else:
        s_earned, s_expl = 5.0, "Seasonality not assessed."
    comps.append({"component": "Seasonality", "earned": s_earned, "max": 10, "explanation": s_expl})

    # Growth potential (10): stage-based
    stage = (analysis.get("stage") or "IDEA").upper()
    g_earned = {"IDEA": 5, "STARTING": 6, "EXISTING": 8, "EXPANSION": 10, "STRUGGLING": 4}.get(stage, 5)
    comps.append({"component": "Growth Potential", "earned": g_earned, "max": 10,
                  "explanation": f"Business stage {stage}."})

    score = round(sum(c["earned"] for c in comps), 1)
    return {"score": score, "components": comps}


def build_swot(business, financial_result: dict | None, risks: list[dict]) -> dict:
    stage = (business.stage or "IDEA").upper()
    strengths = []
    weaknesses = []
    opportunities = []
    threats = []

    if business.products_services:
        strengths.append(f"Products/services already defined: {business.products_services[:80]}")
    if business.category:
        strengths.append(f"Established category knowledge: {business.category.name}")
    if business.state and business.village:
        strengths.append(f"Local presence in {business.village}, {business.district}, {business.state}")

    if financial_result:
        npm = financial_result.get("profit_margin", 0)
        if npm > 0:
            strengths.append(f"Positive margin ({npm}%) at current volumes")
        else:
            weaknesses.append("Currently loss-making at entered numbers")
        if financial_result.get("margin_of_safety_pct", 0) <= 0:
            weaknesses.append("Sales below break-even")
    else:
        weaknesses.append("Financial numbers not yet entered")

    if business.goals:
        opportunities.append(f"Stated goals: {business.goals[:80]}")
    opportunities.append("Government schemes may subsidise equipment or training")

    for r in risks[:3]:
        threats.append(r["title"])

    return {"strengths": strengths, "weaknesses": weaknesses, "opportunities": opportunities, "threats": threats}


def build_market_context(business) -> dict:
    """Hyper-local context. We only label what we can honestly know."""
    return {
        "location": {
            "state": business.state,
            "district": business.district,
            "block": business.block,
            "village": business.village,
        },
        "data_availability": {
            "census_population": "NO DATA — connect an official district data source for population and income figures",
            "local_prices": "NO DATA — record prices by surveying 3-5 local sellers",
            "competitor_count": "NO DATA — user must enter known competitors",
        },
        "honesty_note": (
            "Gramin Udyam Mitra never invents local statistics. "
            "Figures shown as ESTIMATED come only from your own inputs; "
            "items marked AI INFERENCE are suggestions to verify on the ground."
        ),
    }
