from datetime import datetime

from pydantic import BaseModel, Field


class LocationCandidateIn(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    population: int | None = Field(default=None, ge=0, le=1e8)
    demand_note: str | None = Field(default=None, max_length=300)
    demand_level: str | None = Field(default=None, pattern="^(LOW|MEDIUM|HIGH)$")
    competition_count: int | None = Field(default=None, ge=0, le=1e4)
    rent: float | None = Field(default=None, ge=0, le=1e11)
    transport_cost: float | None = Field(default=None, ge=0, le=1e11)
    supplier_access: str | None = Field(default=None, pattern="^(LOW|MEDIUM|HIGH)$")
    accessibility: str | None = Field(default=None, pattern="^(LOW|MEDIUM|HIGH)$")


class LocationCandidateOut(LocationCandidateIn):
    model_config = {"from_attributes": True}

    id: int
    created_at: datetime


class LocationMaterialPriceIn(BaseModel):
    material_name: str = Field(min_length=1, max_length=200)
    unit: str = Field(default="kg", max_length=30)
    price: float | None = Field(default=None, ge=0, le=1e11)  # None => unavailable
    source_type: str = Field(default="USER_ENTERED", pattern="^(USER_ENTERED|LIVE_API|ESTIMATED)$")
    source_name: str | None = Field(default=None, max_length=200)
