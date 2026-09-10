from pydantic import BaseModel, Field


class FinancialInputIn(BaseModel):
    initial_investment: float = Field(default=0, ge=0, le=1e11)
    equipment: float = Field(default=0, ge=0, le=1e11)
    rent: float = Field(default=0, ge=0, le=1e11)
    raw_materials: float = Field(default=0, ge=0, le=1e11)
    labor: float = Field(default=0, ge=0, le=1e11)
    transportation: float = Field(default=0, ge=0, le=1e11)
    utilities: float = Field(default=0, ge=0, le=1e11)
    packaging: float = Field(default=0, ge=0, le=1e11)
    marketing: float = Field(default=0, ge=0, le=1e11)
    other_expenses: float = Field(default=0, ge=0, le=1e11)
    selling_price: float = Field(default=0, ge=0, le=1e11)
    units_sold: float = Field(default=0, ge=0, le=1e9)


class CashFlowIn(BaseModel):
    months: int = Field(ge=3, le=12)
    opening_cash: float | None = Field(default=None, ge=0)


class ScenarioIn(BaseModel):
    overrides: dict | None = None  # selling_price, units_sold, raw_materials, operating expenses pct
