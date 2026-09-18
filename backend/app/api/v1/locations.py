"""Location opportunity API — candidates, scoring, per-location prices, comparison.

Every score is computed from user-recorded data only. Factors without data are
labelled DATA UNAVAILABLE, never filled with invented numbers.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_user_business
from app.core.database import get_db
from app.models import LocationAnalysis, LocationCandidate, LocationMaterialPrice, RawMaterial
from app.schemas.location import LocationCandidateIn, LocationCandidateOut, LocationMaterialPriceIn
from app.services.location_opportunity import compare_locations, score_location
from app.services.raw_materials import apply_template, template_for

router = APIRouter(prefix="/business/{business_id}/locations", tags=["locations"])


@router.get("")
def list_locations(business=Depends(get_user_business), db: Session = Depends(get_db)):
    locs = (
        db.query(LocationCandidate)
        .filter(LocationCandidate.business_id == business.id)
        .order_by(LocationCandidate.id)
        .all()
    )
    results = [score_location(db, business, l) for l in locs]
    return {
        "locations": [LocationCandidateOut.model_validate(l).model_dump(mode="json") for l in locs],
        "analyses": results,
        "category_name": business.category.name if business.category else None,
    }


@router.post("")
def add_location(payload: LocationCandidateIn, business=Depends(get_user_business),
                 db: Session = Depends(get_db)):
    loc = LocationCandidate(business_id=business.id, **payload.model_dump())
    db.add(loc)
    db.commit()
    db.refresh(loc)
    return LocationCandidateOut.model_validate(loc).model_dump(mode="json")


@router.get("/materials-template")
def location_materials_template(business=Depends(get_user_business)):
    """Materials the user should price per location (from their raw-material list).

    Declared BEFORE the parameterised /{location_id} routes so the literal path
    is not captured as a location_id (which would 422).
    """
    cat = business.category.name if business.category else None
    return {"suggested": template_for(cat, business.products_services)}


@router.get("/{location_id}")
def get_location(location_id: int, business=Depends(get_user_business),
                 db: Session = Depends(get_db)):
    loc = _owned_location(db, business.id, location_id)
    return {
        "location": LocationCandidateOut.model_validate(loc).model_dump(mode="json"),
        "analysis": score_location(db, business, loc),
    }


@router.put("/{location_id}")
def update_location(location_id: int, payload: LocationCandidateIn,
                    business=Depends(get_user_business), db: Session = Depends(get_db)):
    loc = _owned_location(db, business.id, location_id)
    for k, v in payload.model_dump().items():
        setattr(loc, k, v)
    db.commit()
    db.refresh(loc)
    return LocationCandidateOut.model_validate(loc).model_dump(mode="json")


@router.delete("/{location_id}")
def delete_location(location_id: int, business=Depends(get_user_business),
                    db: Session = Depends(get_db)):
    loc = _owned_location(db, business.id, location_id)
    db.delete(loc)
    db.commit()
    return {"ok": True}


@router.get("/{location_id}/analysis")
def location_analysis(location_id: int, business=Depends(get_user_business),
                      db: Session = Depends(get_db)):
    loc = _owned_location(db, business.id, location_id)
    result = score_location(db, business, loc)
    # Persist an audit snapshot (score history).
    db.add(LocationAnalysis(
        business_id=business.id, location_id=loc.id,
        score=result["score"], breakdown={"components": result["breakdown"], "why": result["why"]},
    ))
    db.commit()
    return result


@router.post("/compare")
def compare(payload: dict, business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Compare 2-4 locations: {"location_ids": [..]}."""
    ids = payload.get("location_ids") or []
    if not isinstance(ids, list) or len(ids) < 2 or len(ids) > 4:
        raise HTTPException(status_code=400, detail="Provide 2-4 location_ids to compare")
    locs = []
    for i in ids:
        if not isinstance(i, int):
            raise HTTPException(status_code=400, detail="location_ids must be integers")
        locs.append(_owned_location(db, business.id, i))
    return compare_locations(db, business, locs)


@router.get("/{location_id}/raw-material-prices")
def location_prices(location_id: int, business=Depends(get_user_business),
                    db: Session = Depends(get_db)):
    loc = _owned_location(db, business.id, location_id)
    prices = (
        db.query(LocationMaterialPrice)
        .filter(LocationMaterialPrice.location_id == loc.id)
        .order_by(LocationMaterialPrice.material_name)
        .all()
    )
    return {
        "location_id": loc.id,
        "label": loc.label,
        "prices": [
            {"id": p.id, "material_name": p.material_name, "unit": p.unit,
             "price": p.price, "source_type": p.source_type, "source_name": p.source_name,
             "updated_at": str(p.updated_at)}
            for p in prices
        ],
    }


@router.post("/{location_id}/raw-material-prices")
def upsert_location_price(location_id: int, payload: LocationMaterialPriceIn,
                          business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Record/update the price of one material AT this location (user-entered)."""
    loc = _owned_location(db, business.id, location_id)
    name = payload.material_name.strip()
    row = (
        db.query(LocationMaterialPrice)
        .filter(LocationMaterialPrice.location_id == loc.id,
                LocationMaterialPrice.material_name == name)
        .first()
    )
    if row is None:
        row = LocationMaterialPrice(location_id=loc.id, material_name=name)
        db.add(row)
    row.unit = payload.unit
    row.price = payload.price
    row.source_type = payload.source_type
    row.source_name = payload.source_name
    db.commit()
    db.refresh(row)
    return {"id": row.id, "material_name": row.material_name, "unit": row.unit,
            "price": row.price, "source_type": row.source_type,
            "source_name": row.source_name, "updated_at": str(row.updated_at)}


@router.post("/seed-from-materials")
def seed_from_materials(business=Depends(get_user_business), db: Session = Depends(get_db)):
    """Pre-fill every location's price list with the business's tracked materials
    (price = None = 'price unavailable'), so the user only fills in values."""
    materials = (
        db.query(RawMaterial).filter(RawMaterial.business_id == business.id).all()
    )
    locs = (
        db.query(LocationCandidate).filter(LocationCandidate.business_id == business.id).all()
    )
    created = 0
    for loc in locs:
        existing = {
            p.material_name.strip().lower()
            for p in db.query(LocationMaterialPrice)
            .filter(LocationMaterialPrice.location_id == loc.id).all()
        }
        for m in materials:
            if m.name.strip().lower() in existing:
                continue
            db.add(LocationMaterialPrice(
                location_id=loc.id, material_name=m.name, unit=m.unit,
                price=None, source_type="USER_ENTERED",
            ))
            created += 1
    if not locs:
        # make sure the business itself has a material list to seed from
        apply_template(db, business)
    db.commit()
    return {"ok": True, "rows_created": created}


def _owned_location(db: Session, business_id: int, location_id: int) -> LocationCandidate:
    loc = db.get(LocationCandidate, location_id)
    if loc is None or loc.business_id != business_id:
        raise HTTPException(status_code=404, detail="Location not found")
    return loc
