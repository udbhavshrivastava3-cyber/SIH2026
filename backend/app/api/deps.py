from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Business


def get_user_business(business_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)) -> Business:
    """Ownership guard: a user may only touch their own business."""
    business = db.get(Business, business_id)
    if business is None or business.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Business not found")
    return business
