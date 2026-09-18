"""Business → raw-material template mapping and material cost summary.

SCALABILITY: templates are keyed by category-name keywords, so any new category
automatically falls back to a sensible generic template and can be extended by
just adding one entry below. Templates contain NAMES and UNITS only — never
prices. The user (or a future live price API) supplies every rupee value.

Product-awareness: for food-service style businesses the template is extended
by keyword-matching the user's own products text, so a "Food Stall" selling tea
suggests tea-related inputs while one selling pakoras suggests besan/oil.
"""
from __future__ import annotations

from app.models import RawMaterial, RawMaterialPrice

# ---------------------------------------------------------------------------
# Category templates: keyword in category name -> material suggestions.
# (name, unit, default_monthly_quantity) — quantity is a NEUTRAL 0 until the
# user enters it; the included non-zero numbers are only placeholders shown as
# "example" hints and never enter cost math.
# ---------------------------------------------------------------------------
CATEGORY_TEMPLATES: dict[str, list[tuple[str, str]]] = {
    "bakery": [
        ("Wheat flour (maida)", "kg"), ("Sugar", "kg"), ("Milk", "litre"),
        ("Butter / ghee", "kg"), ("Eggs", "dozen"), ("Yeast", "g"),
        ("Baking powder", "g"), ("Cooking oil", "litre"), ("Packaging material", "unit"),
    ],
    "kirana": [
        ("Rice", "kg"), ("Wheat", "kg"), ("Pulses (dal)", "kg"), ("Cooking oil", "litre"),
        ("Sugar", "kg"), ("Salt", "kg"), ("Spices", "kg"), ("Packaging material", "unit"),
    ],
    "retail": [
        ("Stock goods (wholesale)", "unit"), ("Packaging material", "unit"),
        ("Carry bags", "unit"),
    ],
    "dairy": [
        ("Milk procurement", "litre"), ("Cattle feed", "kg"),
        ("Packaging (pouches/cups)", "unit"), ("Transportation", "trip"),
    ],
    "poultry": [
        ("Chick feed", "kg"), ("Vaccines & medicine", "dose"),
        ("Bedding material", "kg"), ("Packaging (trays/crates)", "unit"),
    ],
    "tailor": [
        ("Fabric", "metre"), ("Thread", "spool"), ("Buttons", "unit"),
        ("Zippers", "unit"), ("Lining material", "metre"), ("Packaging material", "unit"),
    ],
    "textile": [
        ("Fabric", "metre"), ("Thread", "spool"), ("Dye / colour", "kg"),
        ("Buttons & trimmings", "unit"), ("Packaging material", "unit"),
    ],
    "handicraft": [
        ("Bamboo / cane", "kg"), ("Jute", "kg"), ("Clay", "kg"),
        ("Paint & varnish", "litre"), ("Packaging material", "unit"),
    ],
    "food processing": [
        ("Potato", "kg"), ("Besan (gram flour)", "kg"), ("Cooking oil", "litre"),
        ("Spices", "kg"), ("Salt", "kg"), ("Packaging material", "unit"),
    ],
    "restaurant": [
        ("Rice", "kg"), ("Wheat flour (atta)", "kg"), ("Pulses", "kg"),
        ("Vegetables", "kg"), ("Cooking oil", "litre"), ("Spices", "kg"),
        ("Cooking gas (LPG)", "cylinder"), ("Packaging material", "unit"),
    ],
    "food stall": [
        ("Rice", "kg"), ("Wheat flour (atta)", "kg"), ("Vegetables", "kg"),
        ("Cooking oil", "litre"), ("Spices", "kg"), ("Cooking gas (LPG)", "cylinder"),
        ("Disposable plates", "unit"),
    ],
    "street vendor": [
        ("Vegetables", "kg"), ("Cooking oil", "litre"), ("Spices", "kg"),
        ("Charcoal / gas", "kg"), ("Disposable plates", "unit"),
    ],
    "salon": [
        ("Shampoo & soap", "litre"), ("Hair oil", "litre"), ("Cosmetics", "unit"),
        ("Towels & disposables", "unit"),
    ],
    "repair": [
        ("Spare parts", "unit"), ("Lubricants", "litre"),
        ("Solder / consumables", "unit"),
    ],
    "manufactur": [
        ("Primary raw material", "kg"), ("Consumables", "unit"),
        ("Packaging material", "unit"),
    ],
    "agricultur": [
        ("Seeds", "kg"), ("Fertilizer", "kg"), ("Pesticide", "litre"),
        ("Diesel", "litre"),
    ],
    "wholesale": [
        ("Stock goods (bulk)", "unit"), ("Packaging material", "unit"),
    ],
    "e-commerce": [
        ("Stock goods", "unit"), ("Packaging boxes", "unit"),
        ("Courier / shipping", "shipment"),
    ],
    "service": [
        ("Consumables", "unit"),
    ],
}

# Product-keyword driven extras for food-service businesses.
_PRODUCT_EXTRAS: dict[str, list[tuple[str, str]]] = {
    "tea": [("Tea leaves", "kg"), ("Sugar", "kg"), ("Milk", "litre"), ("Disposable cups", "unit")],
    "coffee": [("Coffee powder", "kg"), ("Milk", "litre"), ("Disposable cups", "unit")],
    "snack": [("Besan (gram flour)", "kg"), ("Cooking oil", "litre"), ("Spices", "kg")],
    "pakora": [("Besan (gram flour)", "kg"), ("Cooking oil", "litre")],
    "juice": [("Fruits", "kg"), ("Sugar", "kg"), ("Disposable cups", "unit")],
    "sweet": [("Milk", "litre"), ("Sugar", "kg"), ("Ghee", "kg"), ("Packaging boxes", "unit")],
    "tiffin": [("Rice", "kg"), ("Pulses", "kg"), ("Vegetables", "kg"), ("Meal boxes", "unit")],
    "chapati": [("Wheat flour (atta)", "kg")],
    "egg": [("Eggs", "dozen")],
    "fish": [("Fish", "kg")],
    "chicken": [("Chicken", "kg")],
    "bread": [("Wheat flour (maida)", "kg"), ("Yeast", "g"), ("Butter / ghee", "kg")],
    "cake": [("Wheat flour (maida)", "kg"), ("Sugar", "kg"), ("Eggs", "dozen"), ("Butter / ghee", "kg"), ("Baking powder", "g")],
    "biscuit": [("Wheat flour (maida)", "kg"), ("Sugar", "kg"), ("Butter / ghee", "kg")],
    "papad": [("Urad dal", "kg"), ("Spices", "kg")],
    "pickle": [("Vegetables", "kg"), ("Mustard oil", "litre"), ("Spices", "kg"), ("Glass jars", "unit")],
    "chips": [("Potato", "kg"), ("Cooking oil", "litre"), ("Salt & spices", "kg")],
    "namkeen": [("Besan (gram flour)", "kg"), ("Cooking oil", "litre"), ("Spices", "kg")],
}

# Category keyword -> which template key to use (many-to-one).
_CATEGORY_TEMPLATE_KEYS: list[tuple[str, str]] = [
    ("bakery", "bakery"),
    ("kirana", "kirana"),
    ("retail", "retail"),
    ("dairy", "dairy"),
    ("poultry", "poultry"),
    ("livestock", "poultry"),
    ("tailor", "tailor"),
    ("textile", "textile"),
    ("handicraft", "handicraft"),
    ("food processing", "food processing"),
    ("restaurant", "restaurant"),
    ("food stall", "food stall"),
    ("street vendor", "street vendor"),
    ("salon", "salon"),
    ("beauty", "salon"),
    ("repair", "repair"),
    ("manufactur", "manufactur"),
    ("agricultur", "agricultur"),
    ("farming", "agricultur"),
    ("wholesale", "wholesale"),
    ("e-commerce", "e-commerce"),
    ("service", "service"),
]

FALLBACK_TEMPLATE: list[tuple[str, str]] = [
    ("Primary raw material", "kg"), ("Packaging material", "unit"),
]


def template_for(category_name: str | None, products_text: str | None = None) -> list[dict]:
    """Suggested materials for a business. Names/units only — NEVER prices."""
    cat = (category_name or "").lower()
    key = next((k for needle, k in _CATEGORY_TEMPLATE_KEYS if needle in cat), None)
    materials = list(CATEGORY_TEMPLATES.get(key, FALLBACK_TEMPLATE))

    # Product-aware extras (dedup by lowercase name).
    prod = (products_text or "").lower()
    for kw, extras in _PRODUCT_EXTRAS.items():
        if kw in prod:
            materials.extend(extras)

    seen: set[str] = set()
    out: list[dict] = []
    for name, unit in materials:
        if name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append({"name": name, "unit": unit})
    return out


def apply_template(db, business) -> list[RawMaterial]:
    """Add template materials the business doesn't track yet.

    - Existing materials (user-edited) are never duplicated or overwritten.
    - Custom (user-created) materials always survive.
    - Re-applying after switching categories adds the new category's items.
    """
    existing = (
        db.query(RawMaterial)
        .filter(RawMaterial.business_id == business.id)
        .all()
    )
    existing_names = {m.name.strip().lower() for m in existing}

    category_name = business.category.name if business.category else None
    created: list[RawMaterial] = []
    for sug in template_for(category_name, business.products_services):
        if sug["name"].strip().lower() in existing_names:
            continue
        m = RawMaterial(
            business_id=business.id, name=sug["name"], unit=sug["unit"],
            monthly_quantity=0.0, is_custom=False,
            current_price=None, current_price_source="UNAVAILABLE",
        )
        db.add(m)
        created.append(m)
        existing_names.add(sug["name"].strip().lower())
    if created:
        db.commit()
        for m in created:
            db.refresh(m)
    return created


def _price_change_pct(history: list[RawMaterialPrice]) -> float | None:
    """Percentage change from REAL recorded history only (two points minimum)."""
    if len(history) < 2:
        return None
    prev, last = history[-2].price, history[-1].price
    if prev == 0:
        return None
    return round((last - prev) / prev * 100, 2)


def material_row(m: RawMaterial) -> dict:
    """One material summary row with explicit data-provenance labels."""
    history = list(m.prices or [])
    current = history[-1] if history else None
    price_value = current.price if current else None
    monthly_cost = (
        round(price_value * m.monthly_quantity, 2)
        if (price_value is not None and m.monthly_quantity)
        else None
    )
    return {
        "id": m.id,
        "name": m.name,
        "unit": m.unit,
        "monthly_quantity": m.monthly_quantity,
        "supplier_name": m.supplier_name,
        "notes": m.notes,
        "is_custom": m.is_custom,
        "price": price_value,
        "price_unit": current.unit if current else m.unit,
        "price_source": current.source_type if current else "UNAVAILABLE",
        "price_source_name": current.source_name if current else None,
        "price_updated_at": str(current.recorded_at) if current else None,
        "price_change_pct": _price_change_pct(history),
        "previous_price": history[-2].price if len(history) >= 2 else None,
        "monthly_cost": monthly_cost,
        "history": [
            {"price": p.price, "unit": p.unit, "source_type": p.source_type,
             "source_name": p.source_name, "recorded_at": str(p.recorded_at)}
            for p in history
        ],
        "data_label": "USER ENTERED" if (current and current.source_type == "USER_ENTERED")
                      else ("LIVE" if (current and current.source_type == "LIVE_API")
                            else ("ESTIMATED" if (current and current.source_type == "ESTIMATED")
                                  else "UNAVAILABLE")),
    }


def materials_summary(db, business) -> dict:
    """Full raw-material overview: rows, totals, per-business isolation."""
    materials = (
        db.query(RawMaterial)
        .filter(RawMaterial.business_id == business.id)
        .order_by(RawMaterial.id)
        .all()
    )
    rows = [material_row(m) for m in materials]

    total = round(sum(r["monthly_cost"] for r in rows if r["monthly_cost"] is not None), 2)
    priced = [r for r in rows if r["monthly_cost"] is not None]
    unpriced = [r for r in rows if r["monthly_cost"] is None]
    top = max(priced, key=lambda r: r["monthly_cost"]) if priced else None

    # Explicit honesty flags for the UI. The note must match the actual mix
    # of recorded sources (USER_ENTERED / LIVE_API / ESTIMATED).
    live_count = sum(1 for r in rows if r["price_source"] == "LIVE_API")
    source_note = (
        f"All prices are user-entered."
        if live_count == 0
        else (f"{live_count} price(s) from the live Agmarknet feed; the rest user-entered.")
             if live_count < len(priced)
             else "All prices from the live Agmarknet feed."
    )
    missing_note = (
        " Enter local prices to activate cost totals." if unpriced else ""
    )
    return {
        "materials": rows,
        "total_monthly_cost": total,
        "materials_count": len(rows),
        "priced_count": len(priced),
        "unpriced_count": len(unpriced),
        "top_cost_material": (
            {"name": top["name"], "monthly_cost": top["monthly_cost"],
             "share_pct": round(top["monthly_cost"] * 100 / total, 1) if total else None}
            if top and total else None
        ),
        # Explicit honesty flags for the UI:
        "has_priced_data": len(priced) > 0,
        "data_note": (source_note + missing_note) if rows else "No raw materials tracked yet.",
    }
