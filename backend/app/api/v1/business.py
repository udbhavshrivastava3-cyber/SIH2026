from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_user_business
from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Business, BusinessCategory, Competitor, Product, User, UserProfile
from app.schemas.business import BusinessOut, CompetitorIn, CompetitorOut, OnboardingIn, ProductIn, ProductOut

router = APIRouter(prefix="/business", tags=["business"])


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    cats = db.query(BusinessCategory).order_by(BusinessCategory.name).all()
    return [{"id": c.id, "name": c.name, "description": c.description} for c in cats]


@router.get("/list")
def list_businesses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """All businesses owned by the user (for the business switcher)."""
    businesses = (
        db.query(Business)
        .filter(Business.owner_id == user.id)
        .order_by(Business.created_at)
        .all()
    )
    return [
        {
            "id": b.id,
            "name": b.name,
            "stage": b.stage,
            "category_name": b.category.name if b.category else None,
            "state": b.state,
            "district": b.district,
            "village": b.village,
            "is_demo": b.is_demo,
        }
        for b in businesses
    ]


@router.post("/onboarding", response_model=BusinessOut)
def create_or_update_business(payload: OnboardingIn, user: User = Depends(get_current_user),
                              db: Session = Depends(get_db)):
    """Upsert the user's business from the onboarding wizard.

    business_id semantics (see OnboardingIn): omitted = legacy first-business
    update; explicit id = update that owned business; explicit null = CREATE.
    """
    business = None
    if payload.business_id_provided and payload.business_id is None:
        pass  # "Add new business" — skip the fallback so a new row is created
    elif payload.business_id:
        candidate = db.get(Business, payload.business_id)
        if candidate is not None and candidate.owner_id == user.id:
            business = candidate
    if business is None and not payload.business_id_provided:
        business = db.query(Business).filter(Business.owner_id == user.id).first()

    extra = payload.model_dump(exclude={"business_id", "business_id_provided", "documents", "registrations", "existing_debt"})
    extra_json = {
        "documents": payload.documents or {},
        "registrations": payload.registrations or [],
        "existing_debt": bool(payload.existing_debt),
    }

    if business is None:
        business = Business(owner_id=user.id, is_demo=False, **extra)
        business.extra = extra_json
        db.add(business)
    else:
        for k, v in extra.items():
            setattr(business, k, v)
        business.extra = extra_json

    # also update user profile location
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if profile is None:
        profile = UserProfile(user_id=user.id, state=payload.state, district=payload.district,
                              block=payload.block, village=payload.village)
        db.add(profile)
    else:
        profile.state, profile.district = payload.state, payload.district
        profile.block, profile.village = payload.block, payload.village

    db.commit()
    db.refresh(business)
    return _business_out(business)


@router.get("/me")
def my_business(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    business = db.query(Business).filter(Business.owner_id == user.id).first()
    if business is None:
        return {"exists": False, "id": 0}
    return {"exists": True, **_business_out(business)}


@router.get("/{business_id}", response_model=BusinessOut)
def get_business(business=Depends(get_user_business)):
    return _business_out(business)


# ---------------- Products (Price of Goods) ----------------

def _product_out(p: Product) -> dict:
    from app.schemas.business import ProductOut
    out = ProductOut.model_validate(p).model_dump()
    profit = (p.selling_price or 0) - (p.purchase_price or 0)
    out["profit_per_unit"] = round(profit, 2)
    out["margin_pct"] = round((profit / p.selling_price * 100) if p.selling_price else 0.0, 1)
    return out


@router.get("/{business_id}/products", response_model=list[ProductOut])
def list_products(business=Depends(get_user_business)):
    return [_product_out(p) for p in business.products]


@router.post("/{business_id}/products", response_model=ProductOut)
def add_product(payload: ProductIn, business=Depends(get_user_business), db: Session = Depends(get_db)):
    product = Product(business_id=business.id, **payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return _product_out(product)


@router.put("/{business_id}/products/{product_id}", response_model=ProductOut)
def update_product(product_id: int, payload: ProductIn, business=Depends(get_user_business),
                   db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None or product.business_id != business.id:
        raise HTTPException(status_code=404, detail="Product not found")
    for k, v in payload.model_dump().items():
        setattr(product, k, v)
    db.commit()
    db.refresh(product)
    return _product_out(product)


@router.delete("/{business_id}/products/{product_id}")
def delete_product(product_id: int, business=Depends(get_user_business), db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None or product.business_id != business.id:
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(product)
    db.commit()
    return {"ok": True}


@router.get("/{business_id}/competitors", response_model=list[CompetitorOut])
def list_competitors(business=Depends(get_user_business), db: Session = Depends(get_db)):
    return db.query(Competitor).filter(Competitor.business_id == business.id).order_by(Competitor.id).all()


@router.post("/{business_id}/competitors", response_model=CompetitorOut)
def add_competitor(payload: CompetitorIn, business=Depends(get_user_business), db: Session = Depends(get_db)):
    comp = Competitor(business_id=business.id, **payload.model_dump())
    db.add(comp)
    db.commit()
    db.refresh(comp)
    return comp


@router.delete("/{business_id}/competitors/{competitor_id}")
def delete_competitor(competitor_id: int, business=Depends(get_user_business), db: Session = Depends(get_db)):
    comp = db.get(Competitor, competitor_id)
    if comp is None or comp.business_id != business.id:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Competitor not found")
    db.delete(comp)
    db.commit()
    return {"ok": True}


def _business_out(b: Business) -> dict:
    data = BusinessOut.model_validate(b).model_dump()
    data["category_name"] = b.category.name if b.category else None
    return data
