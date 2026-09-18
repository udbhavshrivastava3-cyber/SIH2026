"""Raw-material, supplier and location-opportunity models.

DATA PROVENANCE RULES (project-wide):
- No price, population or statistic is ever generated here. Every stored price
  is user-entered (source label stored alongside) or, in future, ingested from
  a live API that also records its source. Absence of data is modelled
  explicitly with data_source = "UNAVAILABLE" / NULL columns.
- All rows hang off business_id so multi-business data stays fully isolated.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.user import utcnow


class RawMaterial(Base):
    """One raw material tracked for a business.

    name/unit and monthly_quantity come from the user (or a category template —
    quantity stays 0/None until the user confirms it). Price itself lives in
    RawMaterialPrice history rows; `current_price` is a denormalised convenience
    mirror of the latest entry (None when never priced).
    """
    __tablename__ = "raw_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), default="kg", nullable=False)
    monthly_quantity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    supplier_name: Mapped[str] = mapped_column(String(200), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # user-created (survives template re-apply)
    current_price: Mapped[float | None] = mapped_column(Float, nullable=True)  # mirror of latest price entry
    current_price_source: Mapped[str] = mapped_column(String(30), nullable=True)  # USER_ENTERED | ESTIMATED | UNAVAILABLE
    current_price_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    prices = relationship(
        "RawMaterialPrice", back_populates="material", cascade="all, delete-orphan",
        lazy="selectin", order_by="RawMaterialPrice.recorded_at",
    )


class RawMaterialPrice(Base):
    """A single recorded price point. NEVER auto-generated.

    source_type is one of: USER_ENTERED | LIVE_API | ESTIMATED | UNAVAILABLE.
    Percentage changes are computed only between two stored rows (real history).
    """
    __tablename__ = "raw_material_prices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("raw_materials.id", ondelete="CASCADE"), index=True, nullable=False)
    material = relationship("RawMaterial", back_populates="prices")
    price: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=True)  # snapshot of unit at record time
    source_type: Mapped[str] = mapped_column(String(30), default="USER_ENTERED", nullable=False)
    source_name: Mapped[str] = mapped_column(String(200), nullable=True)  # e.g. "Kukshi weekly haat"
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Supplier(Base):
    """User-recorded supplier for a business (no fabricated supplier data)."""
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    materials_supplied: Mapped[str] = mapped_column(String(500), nullable=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=True)
    location: Mapped[str] = mapped_column(String(200), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LocationCandidate(Base):
    """A candidate business location the user is evaluating.

    All factor values are user-supplied or explicitly NULL (unknown). The
    scoring service reads ONLY these columns — absent data scores as
    "unavailable", never as a made-up number.
    """
    __tablename__ = "location_candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    # User-observed factors (all optional — None means "data unavailable"):
    population: Mapped[int | None] = mapped_column(Integer, nullable=True)
    demand_note: Mapped[str] = mapped_column(String(300), nullable=True)
    demand_level: Mapped[str | None] = mapped_column(String(10), nullable=True)  # LOW | MEDIUM | HIGH
    competition_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rent: Mapped[float | None] = mapped_column(Float, nullable=True)             # monthly, user-known
    transport_cost: Mapped[float | None] = mapped_column(Float, nullable=True)   # monthly, user-known
    supplier_access: Mapped[str | None] = mapped_column(String(10), nullable=True)  # LOW | MEDIUM | HIGH
    accessibility: Mapped[str | None] = mapped_column(String(10), nullable=True)    # LOW | MEDIUM | HIGH
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    material_prices = relationship(
        "LocationMaterialPrice", back_populates="location", cascade="all, delete-orphan",
        lazy="selectin",
    )


class LocationMaterialPrice(Base):
    """Raw-material price observed at a location (user-entered or live-API).

    This is what makes "raw material cost differs by market" computable without
    inventing numbers: the user records what flour costs at the mandi vs the haat.
    """
    __tablename__ = "location_material_prices"
    __table_args__ = (
        UniqueConstraint("location_id", "material_name", name="uq_loc_material"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("location_candidates.id", ondelete="CASCADE"), index=True, nullable=False)
    location = relationship("LocationCandidate", back_populates="material_prices")
    material_name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), default="kg", nullable=False)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)  # None => UNAVAILABLE
    source_type: Mapped[str] = mapped_column(String(30), default="USER_ENTERED", nullable=False)
    source_name: Mapped[str] = mapped_column(String(200), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class LocationAnalysis(Base):
    """Stored snapshot of a computed opportunity score for an audit trail."""
    __tablename__ = "location_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    location_id: Mapped[int] = mapped_column(ForeignKey("location_candidates.id", ondelete="CASCADE"), index=True, nullable=False)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)  # None when no scoreable data
    breakdown: Mapped[dict] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
