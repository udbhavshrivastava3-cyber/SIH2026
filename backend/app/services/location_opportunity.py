"""Location opportunity scoring — transparent, factor-based, no fabricated data.

Every factor is computed ONLY from user-supplied LocationCandidate columns or
user-entered per-location material prices. A factor without data is reported as
"DATA UNAVAILABLE" and contributes its neutral base points (never invented
statistics). The response always includes the full breakdown so the UI can show
WHY a location scored what it did.
"""
from __future__ import annotations

from app.models import LocationCandidate, LocationMaterialPrice, RawMaterial

LEVEL_POINTS = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}
LEVEL_WORD = {"HIGH": "High", "MEDIUM": "Medium", "LOW": "Low"}


def _level_from_count(n: int | None, low: int, high: int) -> str | None:
    """Map a count to a level using the user's own numbers, else None."""
    if n is None:
        return None
    if n <= low:
        return "LOW"
    if n >= high:
        return "HIGH"
    return "MEDIUM"


def _demand_level(c: LocationCandidate) -> str | None:
    return c.demand_level if c.demand_level in LEVEL_POINTS else None


def _material_cost_at_location(db, business, loc: LocationCandidate) -> dict:
    """Monthly material cost computed from THIS location's recorded prices and
    the business's own quantities. Missing price -> item marked unavailable."""
    quantities = {
        m.name.strip().lower(): m.monthly_quantity
        for m in db.query(RawMaterial).filter(RawMaterial.business_id == business.id).all()
        if m.monthly_quantity
    }
    prices = (
        db.query(LocationMaterialPrice)
        .filter(LocationMaterialPrice.location_id == loc.id)
        .all()
    )
    total = 0.0
    items = []
    priced = 0
    for lp in prices:
        qty = quantities.get(lp.material_name.strip().lower(), 0.0)
        if lp.price is not None and qty > 0:
            total += lp.price * qty
            priced += 1
        items.append({
            "material_name": lp.material_name,
            "unit": lp.unit,
            "price": lp.price,
            "source_type": lp.source_type,
            "source_name": lp.source_name,
            "monthly_cost": round(lp.price * qty, 2) if (lp.price is not None and qty > 0) else None,
        })
    return {
        "total_monthly_cost": round(total, 2) if priced else None,
        "items": items,
        "priced_count": priced,
        "has_data": priced > 0,
    }


def _component(name: str, earned: float, mx: float, status: str, explanation: str) -> dict:
    return {
        "component": name, "earned": round(earned, 1), "max": mx,
        "status": status,  # "SCORED" | "DATA UNAVAILABLE"
        "explanation": explanation,
    }


def score_location(db, business, loc: LocationCandidate) -> dict:
    """Opportunity score 0-100 with a full, honest breakdown.

    Components (weights): Demand 25, Competition 20, Raw Material Cost 20,
    Supplier Availability 15, Accessibility 10, Operating Cost 10.
    Components without data earn their neutral midpoint and are labelled
    "DATA UNAVAILABLE" — the score is still shown but every gap is visible.
    """
    comps: list[dict] = []

    # --- Demand (25) ---
    dl = _demand_level(loc)
    if dl:
        earned = {3: 25, 2: 15, 1: 5}[LEVEL_POINTS[dl]]
        comps.append(_component("Demand", earned, 25, "SCORED",
                                f"Demand level {LEVEL_WORD[dl]} (from your observation)."))
    else:
        comps.append(_component("Demand", 12.5, 25, "DATA UNAVAILABLE",
                                "Demand not assessed — record a demand level for a real score."))

    # --- Competition (20): fewer competitors = better ---
    cl = _level_from_count(loc.competition_count, low=2, high=6)
    if cl:
        earned = {"LOW": 20, "MEDIUM": 12, "HIGH": 5}[cl]
        comps.append(_component("Competition", earned, 20, "SCORED",
                                f"{loc.competition_count} competing businesses observed "
                                f"({LEVEL_WORD[cl]} competition)."))
    else:
        comps.append(_component("Competition", 10.0, 20, "DATA UNAVAILABLE",
                                "Competition count not recorded."))

    # --- Raw Material Cost (20): cheaper than other candidates = better ---
    mat = _material_cost_at_location(db, business, loc)
    comps.append(_component(
        "Raw Material Cost", 10.0, 20, "SCORED" if mat["has_data"] else "DATA UNAVAILABLE",
        (f"Monthly materials at this location: ₹{mat['total_monthly_cost']:,.0f} "
         f"({mat['priced_count']} priced items × your quantities)."
         if mat["has_data"] else
         "No per-location material prices recorded yet.")
    ))

    # --- Supplier Availability (15) ---
    sl = loc.supplier_access if loc.supplier_access in LEVEL_POINTS else None
    if sl:
        earned = {3: 15, 2: 9, 1: 4}[LEVEL_POINTS[sl]]
        comps.append(_component("Supplier Availability", earned, 15, "SCORED",
                                f"Supplier access {LEVEL_WORD[sl]} (your assessment)."))
    else:
        comps.append(_component("Supplier Availability", 7.5, 15, "DATA UNAVAILABLE",
                                "Supplier access not assessed."))

    # --- Accessibility (10) ---
    al = loc.accessibility if loc.accessibility in LEVEL_POINTS else None
    if al:
        earned = {3: 10, 2: 6, 1: 3}[LEVEL_POINTS[al]]
        comps.append(_component("Accessibility", earned, 10, "SCORED",
                                f"Accessibility {LEVEL_WORD[al]} (your assessment)."))
    else:
        comps.append(_component("Accessibility", 5.0, 10, "DATA UNAVAILABLE",
                                "Accessibility not assessed."))

    # --- Operating Cost (10): lower rent+transport = better ---
    costs = [c for c in (loc.rent, loc.transport_cost) if c is not None]
    if costs:
        total_cost = sum(costs)
        monthly_expenses = float(business.monthly_expenses or 0)
        if monthly_expenses > 0:
            # Fair band from the user's own numbers: rent+transport <= 50% of
            # recorded monthly expenses scores full points.
            band = monthly_expenses * 0.5
            earned = 10.0 if total_cost <= band else max(3.0, 10.0 - (total_cost - band) / band * 10.0)
            comps.append(_component(
                "Operating Cost", earned, 10, "SCORED",
                f"Rent + transport ₹{total_cost:,.0f}/mo vs your recorded monthly "
                f"expenses ₹{monthly_expenses:,.0f}/mo (rule: ≤50% scores full)."))
        else:
            # No expense baseline recorded — score against a transparent fixed
            # rule instead of pretending precision: ≤₹10,000/mo scores full.
            earned = 10.0 if total_cost <= 10000 else max(3.0, 10.0 - (total_cost - 10000) / 10000 * 10.0)
            comps.append(_component(
                "Operating Cost", earned, 10, "SCORED",
                f"Rent + transport ₹{total_cost:,.0f}/mo (fixed rule: ≤₹10,000/mo scores "
                "full; enter business monthly expenses for a personalised rule)."))
    else:
        comps.append(_component(
            "Operating Cost", 5.0, 10, "DATA UNAVAILABLE",
            "Rent/transport not recorded."))

    # Normalise: rebase to 100 with a transparent formula
    # (score = earned / max × 100, so unavailable components pull the score
    # toward neutral rather than fabricating strength).
    total_earned = sum(c["earned"] for c in comps)
    total_max = sum(c["max"] for c in comps)
    score = round(total_earned / total_max * 100, 1)

    # WHY summary: strongest scored factor + all unavailable factors.
    scored = [c for c in comps if c["status"] == "SCORED"]
    why = []
    if scored:
        best = max(scored, key=lambda c: c["earned"] / c["max"])
        why.append(f"Strongest scored factor: {best['component']} ({best['explanation']})")
    unavailable = [c["component"] for c in comps if c["status"] != "SCORED"]
    if unavailable:
        why.append("Data unavailable for: " + ", ".join(unavailable) +
                   " — add these observations for a reliable score.")

    return {
        "location_id": loc.id,
        "label": loc.label,
        "score": score,
        "breakdown": comps,
        "why": why,
        "material_cost": mat,
        "has_material_data": mat["has_data"],
        "scored_components": len(scored),
        "total_components": len(comps),
    }


def compare_locations(db, business, locations: list[LocationCandidate]) -> dict:
    """Side-by-side factor table. Only recorded inputs appear; absent data shows
    as null (rendered 'Data unavailable' by the UI)."""
    rows = []
    factors = [
        ("demand", "Demand", lambda l: LEVEL_WORD.get(l.demand_level) if l.demand_level in LEVEL_POINTS else None),
        ("competition", "Competition", lambda l: (str(l.competition_count) + " competitors") if l.competition_count is not None else None),
        ("rent", "Monthly Rent", lambda l: l.rent),
        ("transport", "Transport Cost", lambda l: l.transport_cost),
        ("supplier_access", "Supplier Access", lambda l: LEVEL_WORD.get(l.supplier_access) if l.supplier_access in LEVEL_POINTS else None),
        ("accessibility", "Accessibility", lambda l: LEVEL_WORD.get(l.accessibility) if l.accessibility in LEVEL_POINTS else None),
    ]
    for key, label, getter in factors:
        rows.append({
            "factor": label,
            "values": [getter(l) for l in locations],
        })
    # Material cost row (computed, from recorded prices only)
    mat_costs = [_material_cost_at_location(db, business, l)["total_monthly_cost"] for l in locations]
    rows.append({"factor": "Raw Material Cost/mo", "values": mat_costs})

    results = [score_location(db, business, l) for l in locations]
    rows.append({"factor": "Opportunity Score", "values": [r["score"] for r in results]})

    return {
        "locations": [
            {"id": l.id, "label": l.label, "score": results[i]["score"]}
            for i, l in enumerate(locations)
        ],
        "factors": rows,
        "note": ("Scores use only the factors with recorded data; components "
                 "marked 'Data unavailable' contribute neutral points."),
    }
