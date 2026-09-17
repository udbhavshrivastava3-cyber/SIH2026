from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.user import utcnow


class MarketAnalysis(Base):
    __tablename__ = "market_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)
    opportunity_score: Mapped[float] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RiskItem(Base):
    __tablename__ = "risks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    probability: Mapped[float] = mapped_column(Float, nullable=False)
    impact: Mapped[float] = mapped_column(Float, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=True)
    mitigation: Mapped[str] = mapped_column(Text, nullable=True)
    data_basis: Mapped[str] = mapped_column(String(20), default="AI INFERENCE", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ActionPlanItem(Base):
    __tablename__ = "action_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"), index=True, nullable=False)
    timeframe: Mapped[str] = mapped_column(String(20), nullable=False)  # TODAY | THIS_WEEK | THIS_MONTH | NEXT_3_MONTHS | NEXT_6_MONTHS
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    measurable: Mapped[str] = mapped_column(String(250), nullable=True)
    is_done: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # User-created items survive action-plan regeneration; engine items don't.
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GovernmentScheme(Base):
    __tablename__ = "government_schemes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    authority: Mapped[str] = mapped_column(String(250), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility: Mapped[str] = mapped_column(Text, nullable=False)
    benefits: Mapped[str] = mapped_column(Text, nullable=False)
    funding_type: Mapped[str] = mapped_column(String(120), nullable=False)  # SUBSIDY | LOAN | LOAN_PLUS_SUBSIDY | GRANT | TRAINING | MARKET_LINKAGE
    required_documents: Mapped[dict] = mapped_column(JSON, nullable=True)
    application_process: Mapped[str] = mapped_column(Text, nullable=False)
    official_source: Mapped[str] = mapped_column(String(500), nullable=False)
    applicable_states: Mapped[dict] = mapped_column(JSON, nullable=True)  # null = all India
    applicable_categories: Mapped[dict] = mapped_column(JSON, nullable=True)  # null = any
    applicable_stages: Mapped[dict] = mapped_column(JSON, nullable=True)  # null = any
    min_investment: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_investment: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_verified_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    needs_verification: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SchemeSource(Base):
    __tablename__ = "scheme_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("government_schemes.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), default="OFFICIAL", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
