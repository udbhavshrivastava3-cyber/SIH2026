"""Raw-materials API — all routes business-scoped and ownership-guarded.

Prices are NEVER generated. A material without a recorded price reports
UNAVAILABLE and is excluded from totals until the user enters one.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_user_business
from app.core.database import get_db
from app.models import Business, RawMaterial, RawMaterialPrice, Supplier
from app.schemas.raw_material import PriceIn, RawMaterialIn, SupplierIn, SupplierOut
from app.services.raw_materials import (
    apply_template, material_row, materials_summary, template_for,
)
from app.financial.engine import compute_financials

router = APIRouter(prefix="/business/{business_id}/raw-materials", tags=["raw-materials"])

# Same columns the financials router persists — one source of truth.
INPUT_COLS = ("initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
              "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold")


@router.get("/template")
def get_template(business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Suggested materials for this business's category (names/units only)."""
    cat = business.category.name if business.category else None
    return {
        "category_name": cat,
        "suggested": template_for(cat, business.products_services),
        "existing_names": [
            m.name for m in db.query(RawMaterial)
            .filter(RawMaterial.business_id == business.id).all()
        ],
    }


@router.post("/apply-template")
def apply_template_route(business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Add missing template materials for the selected business. Existing rows untouched."""
    created = apply_template(db, business)
    return {"created": [{"id": m.id, "name": m.name, "unit": m.unit} for m in created],
            "created_count": len(created)}


@router.get("")
def list_raw_materials(business=Depends(get_user_business), db: Session = Depends(get_db)):
    return materials_summary(db, business)


@router.post("")
def add_raw_material(payload: RawMaterialIn, business=Depends(get_user_business),
                     db: Session = Depends(get_db)):
    m = RawMaterial(business_id=business.id, is_custom=True,
                    current_price_source="UNAVAILABLE", **payload.model_dump())
    db.add(m)
    db.commit()
    db.refresh(m)
    return material_row(m)


@router.get("/live-prices/suggestions")
def live_price_suggestions(business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Live mandi prices (Agmarknet via data.gov.in) for mapped, kg-convertible
    materials. Unmapped/unavailable items come back honestly labelled.

    Declared before the /{material_id} routes so the literal paths always win
    the match against the parameterised ones (route-order hygiene).
    """
    from app.services.price_feed import live_suggestions
    return live_suggestions(db, business)


@router.post("/live-prices/apply")
def live_price_apply(payload: dict, business=Depends(get_user_business),
                     db: Session = Depends(get_db)):
    """Record selected live prices as LIVE_API price history.
    Body: {"material_ids": [..]}"""
    from app.services.price_feed import apply_live_prices
    ids = payload.get("material_ids") or []
    if not isinstance(ids, list) or not ids or not all(isinstance(i, int) for i in ids):
        raise HTTPException(status_code=400, detail="Provide a non-empty material_ids list of integers")
    return apply_live_prices(db, business, set(ids))


@router.put("/{material_id}")
def update_raw_material(material_id: int, payload: RawMaterialIn,
                        business=Depends(get_user_business), db: Session = Depends(get_db)):
    m = db.get(RawMaterial, material_id)
    if m is None or m.business_id != business.id:
        raise HTTPException(status_code=404, detail="Raw material not found")
    for k, v in payload.model_dump().items():
        setattr(m, k, v)
    db.commit()
    db.refresh(m)
    return material_row(m)


@router.delete("/{material_id}")
def delete_raw_material(material_id: int, business=Depends(get_user_business),
                        db: Session = Depends(get_db)):
    m = db.get(RawMaterial, material_id)
    if m is None or m.business_id != business.id:
        raise HTTPException(status_code=404, detail="Raw material not found")
    db.delete(m)
    db.commit()
    return {"ok": True}


@router.post("/{material_id}/price")
def record_price(material_id: int, payload: PriceIn, business=Depends(get_user_business),
                 db: Session = Depends(get_db)):
    """Record a real price observation. History only ever grows from entries."""
    m = db.get(RawMaterial, material_id)
    if m is None or m.business_id != business.id:
        raise HTTPException(status_code=404, detail="Raw material not found")
    entry = RawMaterialPrice(
        material_id=m.id, price=payload.price, unit=m.unit,
        source_type=payload.source_type, source_name=payload.source_name,
    )
    db.add(entry)
    # Keep the denormalised mirror in sync (used by AI context and PDFs).
    m.current_price = payload.price
    m.current_price_source = payload.source_type
    m.current_price_updated_at = entry.recorded_at
    db.commit()
    db.refresh(m)
    return material_row(m)


@router.get("/{material_id}/price-history")
def price_history(material_id: int, business=Depends(get_user_business),
                  db: Session = Depends(get_db)):
    m = db.get(RawMaterial, material_id)
    if m is None or m.business_id != business.id:
        raise HTTPException(status_code=404, detail="Raw material not found")
    history = sorted(m.prices, key=lambda p: p.recorded_at)
    pts = [{"price": p.price, "source_type": p.source_type, "source_name": p.source_name,
            "recorded_at": str(p.recorded_at)} for p in history]
    change = None
    if len(pts) >= 2 and history[-2].price:
        change = round((history[-1].price - history[-2].price) / history[-2].price * 100, 2)
    return {"material_id": m.id, "name": m.name, "unit": m.unit,
            "points": pts, "change_pct": change,
            "has_history": len(pts) >= 2}


@router.get("/sync-financials")
def sync_financials_preview(business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Preview what the raw-material total would contribute to Financials.

    Read-only: shows the delta so the user can apply it deliberately from the
    Materials page. The write happens in POST /sync-financials/apply.
    """
    summary = materials_summary(db, business)
    fi = _latest_financial_input(db, business)
    current = float(fi.raw_materials) if fi else 0.0
    new_total = summary["total_monthly_cost"]
    return {
        "current_raw_materials_in_financials": current,
        "calculated_from_materials": new_total,
        "difference": round(new_total - current, 2),
        "priced_count": summary["priced_count"],
        "unpriced_count": summary["unpriced_count"],
        "data_note": summary["data_note"],
        "recomputed_projection": _recompute_with_raw(db, business, new_total),
    }


@router.post("/sync-financials/apply")
def sync_financials_apply(business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Write the calculated raw-material total into the business's Financials
    input row (raw_materials column) and recompute through the SAME
    deterministic engine used by the Financials page — no duplicate math."""
    summary = materials_summary(db, business)
    total = summary["total_monthly_cost"]
    if summary["unpriced_count"] and summary["priced_count"] == 0:
        raise HTTPException(status_code=400,
                            detail="No priced raw materials yet — enter prices first")

    fi = _latest_financial_input(db, business)
    if fi is None:
        raise HTTPException(status_code=400,
                            detail="Enter your financial numbers first (Financials page)")
    fi.raw_materials = total
    db.commit()

    data = {c: getattr(fi, c) for c in INPUT_COLS}
    return {
        "raw_materials_monthly": total,
        "recomputed_projection": _recompute_with_raw(db, business, total),
    }


def _latest_financial_input(db: Session, business: Business):
    from app.models import FinancialInput
    return (
        db.query(FinancialInput)
        .filter(FinancialInput.business_id == business.id)
        .first()
    )


def _recompute_with_raw(db: Session, business: Business, raw_total: float) -> dict | None:
    """Recompute the deterministic projection with the given raw-material total.

    Does NOT persist — Financials remains the source of truth for stored rows.
    """
    from app.models import FinancialInput
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        return None
    data = {c: getattr(fi, c) for c in INPUT_COLS}
    data["raw_materials"] = raw_total
    return compute_financials(data).to_dict()


# ---------------- Suppliers ----------------

@router.get("/suppliers/list")
def list_suppliers(business=Depends(get_user_business), db: Session = Depends(get_db)):
    return db.query(Supplier).filter(Supplier.business_id == business.id)\
        .order_by(Supplier.id).all()


@router.post("/suppliers")
def add_supplier(payload: SupplierIn, business=Depends(get_user_business),
                 db: Session = Depends(get_db)) -> SupplierOut:
    s = Supplier(business_id=business.id, **payload.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.put("/suppliers/{supplier_id}", response_model=SupplierOut)
def update_supplier(supplier_id: int, payload: SupplierIn,
                    business=Depends(get_user_business), db: Session = Depends(get_db)):
    s = db.get(Supplier, supplier_id)
    if s is None or s.business_id != business.id:
        raise HTTPException(status_code=404, detail="Supplier not found")
    for k, v in payload.model_dump().items():
        setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return s


@router.delete("/suppliers/{supplier_id}")
def delete_supplier(supplier_id: int, business=Depends(get_user_business),
                    db: Session = Depends(get_db)):
    s = db.get(Supplier, supplier_id)
    if s is None or s.business_id != business.id:
        raise HTTPException(status_code=404, detail="Supplier not found")
    db.delete(s)
    db.commit()
    return {"ok": True}
