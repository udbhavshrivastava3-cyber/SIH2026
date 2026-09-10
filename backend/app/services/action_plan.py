"""Action plan generation: practical, measurable steps across five timeframes."""
from __future__ import annotations


def generate_action_plan(business, financial_result: dict | None, risks: list[dict], loan: dict | None) -> list[dict]:
    items: list[dict] = []

    stage = (business.stage or "IDEA").upper()

    def add(timeframe, title, description, measurable):
        items.append({"timeframe": timeframe, "title": title, "description": description, "measurable": measurable})

    # --- TODAY ---
    if stage == "IDEA":
        add("TODAY", "Talk to 10 potential customers",
            "Visit 10 households or shops in your village and ask: would you buy this product? At what price?",
            "10 conversations completed")
        add("TODAY", "List what you need to start",
            "Write down every equipment item and its price from 2 sources.",
            "Equipment list with 2 price quotes each")
    else:
        add("TODAY", "Record today's sales and expenses",
            "Write every sale and every expense in a notebook or phone today.",
            "Today's entries done")

    # --- THIS WEEK ---
    add("THIS WEEK", "Compare prices from 3 suppliers",
        "For your main raw material, get prices from 3 different suppliers.",
        "3 quotes recorded")
    if financial_result and financial_result.get("break_even_units", 0) > 0:
        be = financial_result["break_even_units"]
        add("THIS WEEK", f"Plan to reach {int(be)} units/month (break-even)",
            f"Your break-even is {int(be)} units per month. Count how many you sell daily and find the gap.",
            f"Daily sales count vs break-even {int(be)}/month")

    # --- THIS MONTH ---
    add("THIS MONTH", "Record sales for 30 days",
        "Track every sale and expense for 30 days without gap.",
        "30 days of records")
    if loan and loan.get("weak_areas"):
        wa = loan["weak_areas"]
        if "business_registration" in wa:
            add("THIS MONTH", "Register on the Udyam portal (free)",
                "Udyam registration is free online and needed for most government schemes and loans.",
                "Udyam certificate downloaded")
        if "documentation" in wa:
            add("THIS MONTH", "Prepare document folder",
                "Keep Aadhaar, PAN, bank passbook, and photos ready in one folder.",
                "Document folder ready")
    top_risk = risks[0] if risks else None
    if top_risk:
        add("THIS MONTH", f"Reduce top risk: {top_risk['title']}",
            top_risk["mitigation"],
            "Mitigation step started")

    # --- NEXT 3 MONTHS ---
    if stage in ("IDEA", "STARTING"):
        add("NEXT 3 MONTHS", "Do a 2-week pilot sale",
            "Produce a small batch and sell at the weekly market or to neighbours. Record price and feedback.",
            "Pilot completed with sales record")
    add("NEXT 3 MONTHS", "Build 3 months of financial records",
        "Banks and schemes ask for records. Keep daily records for 3 months.",
        "3 months of records")
    if business.funding_requirement and business.funding_requirement > 0:
        add("NEXT 3 MONTHS", "Apply to 1-2 matching government schemes",
            "Shortlist schemes from the Schemes page whose eligibility you meet. Verify on official portals.",
            "1-2 applications submitted")

    # --- NEXT 6 MONTHS ---
    add("NEXT 6 MONTHS", "Reach stable monthly profit",
        f"Target consistent profit of ₹{max(3000, int((financial_result or {}).get('net_profit', 0) * 1.25)):,}/month.",
        "Profit target met for 2 consecutive months")
    add("NEXT 6 MONTHS", "Re-assess business health",
        "Update your numbers in this app and check the improved Health Score.",
        "Health score improved vs today")

    return items
