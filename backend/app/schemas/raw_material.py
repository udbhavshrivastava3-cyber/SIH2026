from datetime import datetime

from pydantic import BaseModel, Field


class RawMaterialIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    unit: str = Field(default="kg", max_length=30)
    monthly_quantity: float = Field(default=0, ge=0, le=1e9)
    supplier_name: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=1000)


class RawMaterialOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    name: str
    unit: str
    monthly_quantity: float
    supplier_name: str | None
    notes: str | None
    is_custom: bool
    current_price: float | None
    current_price_source: str | None
    current_price_updated_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PriceIn(BaseModel):
    """A recorded price point. source_type must be an honest label."""
    price: float = Field(ge=0, le=1e11)
    source_type: str = Field(default="USER_ENTERED", pattern="^(USER_ENTERED|LIVE_API|ESTIMATED)$")
    source_name: str | None = Field(default=None, max_length=200)


class SupplierIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    materials_supplied: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=30)
    location: str | None = Field(default=None, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    notes: str | None = Field(default=None, max_length=1000)


class SupplierOut(SupplierIn):
    model_config = {"from_attributes": True}

    id: int
