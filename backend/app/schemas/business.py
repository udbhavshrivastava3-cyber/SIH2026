from pydantic import BaseModel, ConfigDict, Field

STAGES = ("IDEA", "STARTING", "EXISTING", "EXPANSION", "STRUGGLING")


class OnboardingIn(BaseModel):
    # Multi-business support. Field presence matters:
    # - omitted  -> legacy behaviour (update the user's first business)
    # - N -> update that owned business
    # - null -> force CREATE a new business ("Add New Business" flow)
    business_id: int | None = None
    business_id_provided: bool = False
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    stage: str = Field(pattern="^(IDEA|STARTING|EXISTING|EXPANSION|STRUGGLING)$")
    category_id: int | None = None
    state: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    block: str | None = Field(default=None, max_length=120)
    village: str | None = Field(default=None, max_length=150)
    products_services: str | None = Field(default=None, max_length=2000)
    investment_available: float = Field(default=0, ge=0, le=1e11)
    monthly_sales: float = Field(default=0, ge=0, le=1e11)
    monthly_expenses: float = Field(default=0, ge=0, le=1e11)
    customers_per_month: int = Field(default=0, ge=0, le=1e7)
    employees: int = Field(default=0, ge=0, le=1000)
    current_problems: str | None = Field(default=None, max_length=2000)
    goals: str | None = Field(default=None, max_length=2000)
    funding_requirement: float = Field(default=0, ge=0, le=1e11)
    # Map coordinates (optional, from the map picker).
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    # extra fields stored as JSON (documents, registrations, existing_debt)
    documents: dict | None = None
    registrations: list[str] | None = None
    existing_debt: bool | None = None


class BusinessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    stage: str
    category_id: int | None
    state: str | None
    district: str | None
    block: str | None
    village: str | None
    products_services: str | None
    investment_available: float
    monthly_sales: float
    monthly_expenses: float
    customers_per_month: int
    employees: int
    current_problems: str | None
    goals: str | None
    funding_requirement: float
    latitude: float | None = None
    longitude: float | None = None
    extra: dict | None
    is_demo: bool
    category_name: str | None = None


class CompetitorIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    product: str | None = Field(default=None, max_length=200)
    price: float | None = Field(default=None, ge=0)
    location: str | None = Field(default=None, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    strength: str | None = None
    weakness: str | None = None
    differentiator: str | None = None


class CompetitorOut(CompetitorIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=120)
    unit: str | None = Field(default=None, max_length=30)
    purchase_price: float = Field(default=0, ge=0, le=1e11)
    selling_price: float = Field(default=0, ge=0, le=1e11)
    quantity: float | None = Field(default=None, ge=0, le=1e9)
    stock: float | None = Field(default=None, ge=0, le=1e9)
    notes: str | None = Field(default=None, max_length=1000)


class ProductOut(ProductIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    profit_per_unit: float = 0
    margin_pct: float = 0
