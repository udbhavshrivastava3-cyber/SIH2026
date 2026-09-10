from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.user import utcnow


class FinancialInput(Base):
    __tablename__ = "financial_inputs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    initial_investment: Mapped[float] = mapped_column(Float, default=0.0)
    equipment: Mapped[float] = mapped_column(Float, default=0.0)
    rent: Mapped[float] = mapped_column(Float, default=0.0)
    raw_materials: Mapped[float] = mapped_column(Float, default=0.0)
    labor: Mapped[float] = mapped_column(Float, default=0.0)
    transportation: Mapped[float] = mapped_column(Float, default=0.0)
    utilities: Mapped[float] = mapped_column(Float, default=0.0)
    packaging: Mapped[float] = mapped_column(Float, default=0.0)
    marketing: Mapped[float] = mapped_column(Float, default=0.0)
    other_expenses: Mapped[float] = mapped_column(Float, default=0.0)
    selling_price: Mapped[float] = mapped_column(Float, default=0.0)
    units_sold: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FinancialProjection(Base):
    __tablename__ = "financial_projections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    input_id: Mapped[int | None] = mapped_column(ForeignKey("financial_inputs.id", ondelete="SET NULL"), nullable=True)
    result: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FinancialScenario(Base):
    __tablename__ = "financial_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(20), nullable=False)  # CONSERVATIVE | BASE | OPTIMISTIC
    assumptions: Mapped[dict] = mapped_column(JSON, nullable=False)
    result: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CashFlow(Base):
    __tablename__ = "cash_flows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    months: Mapped[int] = mapped_column(Integer, nullable=False)  # 3 | 6 | 12
    data: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FundingPlan(Base):
    __tablename__ = "funding_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    promoter_contribution: Mapped[float] = mapped_column(Float, default=0.0)
    debt_requirement: Mapped[float] = mapped_column(Float, default=0.0)
    working_capital: Mapped[float] = mapped_column(Float, default=0.0)
    emergency_buffer: Mapped[float] = mapped_column(Float, default=0.0)
    total_requirement: Mapped[float] = mapped_column(Float, default=0.0)
    funding_gap: Mapped[float] = mapped_column(Float, default=0.0)
    rationale: Mapped[dict] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LoanReadiness(Base):
    __tablename__ = "loan_readiness"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    factors: Mapped[dict] = mapped_column(JSON, nullable=False)
    strong_areas: Mapped[dict] = mapped_column(JSON, nullable=True)
    weak_areas: Mapped[dict] = mapped_column(JSON, nullable=True)
    missing_requirements: Mapped[dict] = mapped_column(JSON, nullable=True)
    recommendations: Mapped[dict] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
