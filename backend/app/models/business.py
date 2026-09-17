from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.user import utcnow


class BusinessCategory(Base):
    __tablename__ = "business_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    seasonality_note: Mapped[str] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    stage: Mapped[str] = mapped_column(String(20), default="IDEA", nullable=False)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("business_categories.id"), nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=True)
    district: Mapped[str] = mapped_column(String(100), nullable=True)
    block: Mapped[str] = mapped_column(String(120), nullable=True)
    village: Mapped[str] = mapped_column(String(150), nullable=True)
    products_services: Mapped[str] = mapped_column(Text, nullable=True)
    investment_available: Mapped[float] = mapped_column(Float, default=0.0)
    monthly_sales: Mapped[float] = mapped_column(Float, default=0.0)
    monthly_expenses: Mapped[float] = mapped_column(Float, default=0.0)
    customers_per_month: Mapped[int] = mapped_column(Integer, default=0)
    employees: Mapped[int] = mapped_column(Integer, default=0)
    current_problems: Mapped[str] = mapped_column(Text, nullable=True)
    goals: Mapped[str] = mapped_column(Text, nullable=True)
    funding_requirement: Mapped[float] = mapped_column(Float, default=0.0)
    # Map coordinates (optional): set from the Market/Onboarding map picker.
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    extra: Mapped[dict] = mapped_column(JSON, nullable=True, default=dict)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    category = relationship("BusinessCategory", lazy="joined")
    competitors = relationship(
        "Competitor", back_populates="business", cascade="all, delete-orphan",
        lazy="selectin", order_by="Competitor.id",
    )
    products = relationship(
        "Product", back_populates="business", cascade="all, delete-orphan",
        lazy="selectin", order_by="Product.id",
    )


class Competitor(Base):
    __tablename__ = "competitors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    business = relationship("Business", back_populates="competitors")
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    product: Mapped[str] = mapped_column(String(200), nullable=True)
    price: Mapped[float] = mapped_column(Float, nullable=True)
    location: Mapped[str] = mapped_column(String(200), nullable=True)
    # Resolved coordinates so the competitor actually appears on the market map.
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    strength: Mapped[str] = mapped_column(Text, nullable=True)
    weakness: Mapped[str] = mapped_column(Text, nullable=True)
    differentiator: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Product(Base):
    """User-recorded product with purchase/selling price for price-of-goods tracking.

    All money values are user-entered (REAL DATA) — nothing is invented here.
    """
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    business = relationship("Business", back_populates="products")
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=True)
    unit: Mapped[str] = mapped_column(String(30), nullable=True)          # kg, piece, pack, litre…
    purchase_price: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    selling_price: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=True)          # sold per month (optional)
    stock: Mapped[float] = mapped_column(Float, nullable=True)             # current stock (optional)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
