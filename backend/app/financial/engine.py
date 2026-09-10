"""Deterministic financial engine. NO LLM involvement in calculations.

All monetary values are INR. Uses Decimal internally, floats at the API boundary.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MAX_AMOUNT = Decimal("100000000000")  # 1e11 INR cap


def to_decimal(value, default: Decimal = Decimal("0")) -> Decimal:
    """Convert arbitrary input to a bounded, non-negative-capable Decimal.

    Handles None, NaN-ish strings, huge values, negatives (allowed where legal),
    and division-safe defaults. Raises nothing.
    """
    if value is None:
        return default
    try:
        s = str(value).strip().replace(",", "")
        if s == "" or s.lower() in {"nan", "inf", "-inf", "infinity", "-infinity"}:
            return default
        d = Decimal(s)
    except Exception:  # noqa: BLE001 — to_decimal must never raise
        return default
    if d.is_nan() or d.is_infinite():
        return default
    if d > MAX_AMOUNT:
        d = MAX_AMOUNT
    elif d < -MAX_AMOUNT:
        d = -MAX_AMOUNT
    return d


def _safe_div(numerator: Decimal, denominator: Decimal, fallback: Decimal = Decimal("0")) -> Decimal:
    if denominator == 0:
        return fallback
    return numerator / denominator


def money(d: Decimal) -> float:
    q = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(q)


def inr_format(x) -> str:
    """Format a number as Indian-style currency: 150000 -> \u20b91,50,000.

    Single source of truth for money display (PDF reports, tool summaries).
    Groups the last 3 digits, then pairs: 1,50,000 / 12,34,56,789.
    """
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "\u20b90"
    neg = v < 0
    s = str(int(round(abs(v))))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("\u20b9-" if neg else "\u20b9") + s


@dataclass
class FinancialInputs:
    initial_investment: Decimal
    equipment: Decimal
    rent: Decimal                 # fixed monthly
    raw_materials: Decimal        # total monthly at current volume (variable)
    labor: Decimal                # total monthly; treated variable by default
    transportation: Decimal      # variable
    utilities: Decimal            # fixed
    packaging: Decimal            # variable
    marketing: Decimal            # fixed
    other_expenses: Decimal       # fixed
    selling_price: Decimal        # per unit
    units_sold: Decimal           # units per month

    @classmethod
    def from_dict(cls, data: dict) -> "FinancialInputs":
        g = lambda k: to_decimal(data.get(k))
        return cls(
            initial_investment=g("initial_investment"),
            equipment=g("equipment"),
            rent=g("rent"),
            raw_materials=g("raw_materials"),
            labor=g("labor"),
            transportation=g("transportation"),
            utilities=g("utilities"),
            packaging=g("packaging"),
            marketing=g("marketing"),
            other_expenses=g("other_expenses"),
            selling_price=g("selling_price"),
            units_sold=g("units_sold"),
        )


@dataclass
class FinancialResult:
    # Inputs echoed back
    initial_investment: float
    selling_price: float
    units_sold: float

    # Core monthly figures
    monthly_revenue: float
    fixed_costs: float
    variable_costs: float
    total_costs: float
    gross_profit: float
    operating_profit: float
    net_profit: float

    # Ratios
    profit_margin: float            # %
    contribution_margin: float      # %
    contribution_per_unit: float
    variable_cost_per_unit: float

    # Break-even
    break_even_units: float
    break_even_revenue: float
    margin_of_safety_pct: float     # %

    # Investment metrics
    annual_net_profit: float
    roi_pct: float                  # %
    payback_months: float           # inf-ish sentinel if never
    payback_never: bool

    # Capital
    working_capital_months: int
    working_capital_requirement: float
    funding_gap: float

    warnings: list
    assumptions: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


VARIABLE_KEYS = ("raw_materials", "labor", "transportation", "packaging")
FIXED_KEYS = ("rent", "utilities", "marketing", "other_expenses")

WORKING_CAPITAL_MONTHS = 3


def compute_financials(data: dict, initial_investment_override=None) -> FinancialResult:
    fi = FinancialInputs.from_dict(data)
    if initial_investment_override is not None:
        fi.initial_investment = to_decimal(initial_investment_override)

    warnings: list[str] = []

    # Physical quantities: negative price/volume is meaningless — clamp to 0.
    # (Cost fields may legitimately be negative, e.g. adjustments/credits.)
    if fi.selling_price < 0:
        fi.selling_price = Decimal("0")
        warnings.append("Selling price cannot be negative; treated as 0.")
    if fi.units_sold < 0:
        fi.units_sold = Decimal("0")
        warnings.append("Units sold cannot be negative; treated as 0.")

    revenue = fi.selling_price * fi.units_sold
    if revenue <= 0:
        warnings.append("Revenue is zero: check selling price and units sold.")
    if fi.selling_price == 0 and fi.units_sold > 0:
        warnings.append("Selling price is zero while units are set.")
    if fi.units_sold == 0 and fi.selling_price > 0:
        warnings.append("Units sold is zero: break-even cannot be reached at current volume.")

    fixed = sum((getattr(fi, k) for k in FIXED_KEYS), Decimal("0"))
    variable = sum((getattr(fi, k) for k in VARIABLE_KEYS), Decimal("0"))

    if fi.units_sold > 0:
        variable_per_unit = variable / fi.units_sold
    else:
        variable_per_unit = Decimal("0")
        if variable > 0:
            warnings.append("Variable costs exist but no units sold; per-unit cost cannot be computed.")

    contribution_per_unit = fi.selling_price - variable_per_unit
    contribution = revenue - variable
    contribution_margin_pct = _safe_div(contribution * 100, revenue)

    gross_profit = revenue - variable  # gross = revenue - direct variable costs
    total_costs = fixed + variable
    operating_profit = revenue - total_costs
    net_profit = operating_profit  # no tax modeling for micro-enterprise estimate
    profit_margin_pct = _safe_div(net_profit * 100, revenue)

    if contribution_per_unit > 0 and fixed > 0:
        be_units = _safe_div(fixed, contribution_per_unit)
        # round up to whole units — you can't sell half a samosa
        be_units_whole = (be_units.to_integral_value(rounding="ROUND_CEILING"))
        be_revenue = be_units_whole * fi.selling_price
    elif fixed <= 0:
        # No net fixed costs to recover: break-even is reached at zero volume.
        be_units_whole = Decimal("0")
        be_revenue = Decimal("0")
    else:
        be_units_whole = Decimal("0")
        be_revenue = Decimal("0")
        warnings.append("Break-even not reachable: contribution per unit is zero or negative.")

    margin_of_safety = Decimal("0")
    if revenue > 0 and be_revenue > 0:
        mos = _safe_div((revenue - be_revenue) * 100, revenue)
        margin_of_safety = mos if mos > 0 else Decimal("0")
        if mos <= 0:
            warnings.append("Current sales are below break-even.")
    elif revenue > 0 and be_revenue == 0 and fixed <= 0:
        # All sales are above break-even when there are no net fixed costs.
        margin_of_safety = Decimal("100")

    annual_profit = net_profit * 12
    roi_pct = _safe_div(annual_profit * 100, fi.initial_investment) if fi.initial_investment > 0 else Decimal("0")
    if fi.initial_investment <= 0:
        warnings.append("Initial investment is zero: ROI and payback are not meaningful.")

    payback_never = False
    if fi.initial_investment > 0 and net_profit > 0:
        payback_months = _safe_div(fi.initial_investment, net_profit)
    elif fi.initial_investment > 0 and net_profit <= 0:
        payback_months = Decimal("999")
        payback_never = True
        warnings.append("Business is not profitable at current inputs: payback not achievable.")
    else:
        payback_months = Decimal("0")

    monthly_cash_burn = max(Decimal("0"), -net_profit)
    working_capital = monthly_cash_burn * WORKING_CAPITAL_MONTHS
    if working_capital == 0 and revenue > 0:
        # Working capital also covers inventory/receivables lag; use 1 month of opex as floor
        working_capital = total_costs * Decimal("1")

    # Funding gap = capital needed beyond the initial investment already
    # accounted for — i.e. the working-capital injection still required.
    total_capital_needed = fi.initial_investment + working_capital
    funding_gap = max(Decimal("0"), total_capital_needed - fi.initial_investment)

    result = FinancialResult(
        initial_investment=money(fi.initial_investment),
        selling_price=money(fi.selling_price),
        units_sold=float(fi.units_sold),
        monthly_revenue=money(revenue),
        fixed_costs=money(fixed),
        variable_costs=money(variable),
        total_costs=money(total_costs),
        gross_profit=money(gross_profit),
        operating_profit=money(operating_profit),
        net_profit=money(net_profit),
        profit_margin=float(profit_margin_pct.quantize(Decimal("0.1"))),
        contribution_margin=float(contribution_margin_pct.quantize(Decimal("0.1"))),
        contribution_per_unit=money(contribution_per_unit),
        variable_cost_per_unit=money(variable_per_unit),
        break_even_units=float(be_units_whole),
        break_even_revenue=money(be_revenue),
        margin_of_safety_pct=float(margin_of_safety.quantize(Decimal("0.1"))),
        annual_net_profit=money(annual_profit),
        roi_pct=float(roi_pct.quantize(Decimal("0.1"))),
        payback_months=float(payback_months.quantize(Decimal("0.1"))),
        payback_never=payback_never,
        working_capital_months=WORKING_CAPITAL_MONTHS,
        working_capital_requirement=money(working_capital),
        funding_gap=money(funding_gap),
        warnings=warnings,
    )
    return result


def compute_scenarios(data: dict) -> dict:
    """CONSERVATIVE / BASE / OPTIMISTIC scenario set.

    CONSERVATIVE: -20% price, -20% volume, +10% variable, +10% fixed
    OPTIMISTIC:   +10% price, +20% volume, -5% variable, same fixed
    """
    def scale(d: dict, price=1.0, volume=1.0, var=1.0, fixed=1.0) -> dict:
        out = dict(d)
        out["selling_price"] = float(to_decimal(d.get("selling_price")) * Decimal(str(price)))
        out["units_sold"] = float(to_decimal(d.get("units_sold")) * Decimal(str(volume)))
        for k in VARIABLE_KEYS:
            out[k] = float(to_decimal(d.get(k)) * Decimal(str(var)))
        for k in FIXED_KEYS:
            out[k] = float(to_decimal(d.get(k)) * Decimal(str(fixed)))
        return out

    conservative = compute_financials(scale(data, 0.8, 0.8, 1.1, 1.1))
    base = compute_financials(data)
    optimistic = compute_financials(scale(data, 1.1, 1.2, 0.95, 1.0))

    conservative.assumptions = {
        "selling_price": "-20%", "units_sold": "-20%",
        "variable_costs": "+10%", "fixed_costs": "+10%",
    }
    base.assumptions = {
        "selling_price": "as entered", "units_sold": "as entered",
        "variable_costs": "as entered", "fixed_costs": "as entered",
    }
    optimistic.assumptions = {
        "selling_price": "+10%", "units_sold": "+20%",
        "variable_costs": "-5%", "fixed_costs": "same",
    }

    return {
        "CONSERVATIVE": conservative.to_dict(),
        "BASE": base.to_dict(),
        "OPTIMISTIC": optimistic.to_dict(),
    }


def compute_cashflow(data: dict, months: int, opening_cash: float | None = None) -> dict:
    """Monthly cash-flow forecast.

    Volume grows 5%/month (compounding). Monsoon dip: -10% revenue in
    months 7-8 (July/August). If opening_cash is not given, the business is
    assumed to start with its full initial investment as cash, and equipment
    is purchased as a month-1 outflow from that cash.
    """
    if months not in (3, 6, 12):
        months = 6

    fi = FinancialInputs.from_dict(data)
    cash = to_decimal(opening_cash) if opening_cash is not None else fi.initial_investment
    rows = []

    growth = Decimal("0.05")
    for m in range(1, months + 1):
        volume_factor = (Decimal("1") + growth) ** (m - 1)
        seasonality = Decimal("0.90") if m % 12 in (7, 8) else Decimal("1")  # rough monsoon dip
        revenue = fi.selling_price * fi.units_sold * volume_factor * seasonality

        variable = sum((getattr(fi, k) for k in VARIABLE_KEYS), Decimal("0")) * volume_factor
        fixed = sum((getattr(fi, k) for k in FIXED_KEYS), Decimal("0"))
        capex = Decimal("0")
        if m == 1:
            capex = fi.equipment

        outflow = variable + fixed + capex
        net = revenue - outflow
        opening = cash
        cash = cash + net

        rows.append({
            "month": m,
            "opening_cash": money(opening),
            "cash_inflow": money(revenue),
            "cash_outflow": money(outflow),
            "net_cash_flow": money(net),
            "closing_cash": money(cash),
            "negative": cash < 0,
        })

    min_closing = min(r["closing_cash"] for r in rows) if rows else 0.0
    negative_months = [r["month"] for r in rows if r["negative"]]

    return {
        "months": months,
        "rows": rows,
        "min_closing_cash": min_closing,
        "negative_months": negative_months,
        "warning": (
            f"Cash is projected to run negative in month(s) {negative_months}. "
            "Plan extra working capital or reduce costs." if negative_months else None
        ),
    }
