"""Unit tests for the deterministic financial engine."""
import pytest

from app.financial.engine import compute_financials, compute_scenarios, compute_cashflow, to_decimal


def base_inputs(**overrides):
    data = {
        "initial_investment": 200000,
        "equipment": 80000,
        "rent": 3000,
        "raw_materials": 22000,
        "labor": 9000,
        "transportation": 3000,
        "utilities": 2500,
        "packaging": 6000,
        "marketing": 2000,
        "other_expenses": 1500,
        "selling_price": 25,
        "units_sold": 2400,
    }
    data.update(overrides)
    return data


class TestBasics:
    def test_revenue(self):
        r = compute_financials(base_inputs())
        assert r.monthly_revenue == 60000.0  # 25 x 2400

    def test_variable_costs(self):
        r = compute_financials(base_inputs())
        assert r.variable_costs == 40000.0  # 22000+9000+3000+6000

    def test_fixed_costs(self):
        r = compute_financials(base_inputs())
        assert r.fixed_costs == 9000.0  # 3000+2500+2000+1500

    def test_net_profit(self):
        r = compute_financials(base_inputs())
        assert r.net_profit == 11000.0  # 60000 - 49000

    def test_profit_margin(self):
        r = compute_financials(base_inputs())
        assert abs(r.profit_margin - 18.3) < 0.2

    def test_contribution_margin(self):
        r = compute_financials(base_inputs())
        # contribution = 60000-40000 = 20000 → 33.3%
        assert abs(r.contribution_margin - 33.3) < 0.2

    def test_gross_profit_equals_revenue_minus_variable(self):
        r = compute_financials(base_inputs())
        assert r.gross_profit == 20000.0


class TestBreakEven:
    def test_break_even_units(self):
        r = compute_financials(base_inputs())
        # contribution per unit = 25 - (40000/2400=16.667) = 8.3333; fixed 9000 → exactly 1080
        assert r.break_even_units == 1080.0

    def test_break_even_revenue(self):
        r = compute_financials(base_inputs())
        assert abs(r.break_even_revenue - 1080 * 25) < 0.01

    def test_margin_of_safety_positive(self):
        r = compute_financials(base_inputs())
        assert r.margin_of_safety_pct > 0

    def test_zero_contribution_no_breakeven(self):
        # selling price 10, variable per unit 10 → zero contribution
        r = compute_financials(base_inputs(selling_price=10, raw_materials=24000, labor=0,
                                           transportation=0, packaging=0, rent=1000))
        assert r.break_even_units == 0
        assert any("Break-even not reachable" in w for w in r.warnings)


class TestROI:
    def test_roi(self):
        r = compute_financials(base_inputs())
        # annual profit 132000 / 200000 = 66%
        assert abs(r.roi_pct - 66.0) < 0.5

    def test_payback(self):
        r = compute_financials(base_inputs())
        assert abs(r.payback_months - (200000 / 11000)) < 0.3

    def test_payback_never_when_loss(self):
        r = compute_financials(base_inputs(selling_price=15, units_sold=500))
        assert r.payback_never is True


class TestEdgeCases:
    def test_all_zeros(self):
        r = compute_financials({k: 0 for k in [
            "initial_investment", "equipment", "rent", "raw_materials", "labor",
            "transportation", "utilities", "packaging", "marketing", "other_expenses",
            "selling_price", "units_sold"]})
        assert r.monthly_revenue == 0
        assert r.break_even_units == 0
        assert not r.payback_never or r.net_profit == 0

    def test_missing_fields(self):
        r = compute_financials({"selling_price": 10, "units_sold": 100})
        assert r.monthly_revenue == 1000.0

    def test_negative_input_tolerated(self):
        r = compute_financials(base_inputs(rent=-500))
        # rent replaced by -500: fixed = -500+2500+2000+1500; engine must not crash
        assert r.fixed_costs == 5500.0

    def test_huge_input_capped(self):
        r = compute_financials(base_inputs(initial_investment=1e15))
        assert r.initial_investment <= 1e11

    def test_string_input_coerced(self):
        r = compute_financials(base_inputs(selling_price="25"))
        assert r.monthly_revenue == 60000.0

    def test_nan_string(self):
        r = compute_financials(base_inputs(rent="nan"))
        assert r.fixed_costs == 6000.0  # rent nan → 0; 2500+2000+1500

    def test_negative_selling_price_clamped(self):
        r = compute_financials(base_inputs(selling_price=-25))
        assert r.monthly_revenue == 0
        assert r.break_even_units == 0
        assert any("Selling price cannot be negative" in w for w in r.warnings)

    def test_negative_units_clamped(self):
        r = compute_financials(base_inputs(units_sold=-100))
        assert r.monthly_revenue == 0
        assert any("Units sold cannot be negative" in w for w in r.warnings)

    def test_negative_fixed_costs_no_negative_breakeven(self):
        # fixed sums to -10000+2500+2000+1500 = -4000 → break-even must stay 0
        r = compute_financials(base_inputs(rent=-10000))
        assert r.fixed_costs == -4000.0
        assert r.break_even_units == 0
        assert r.break_even_revenue == 0
        assert r.margin_of_safety_pct == 100

    def test_zero_fixed_costs_margin_of_safety_100(self):
        r = compute_financials(base_inputs(rent=0, utilities=0, marketing=0, other_expenses=0))
        assert r.fixed_costs == 0
        assert r.break_even_units == 0
        assert r.margin_of_safety_pct == 100


class TestScenarios:
    def test_three_scenarios_present(self):
        s = compute_scenarios(base_inputs())
        assert set(s.keys()) == {"CONSERVATIVE", "BASE", "OPTIMISTIC"}

    def test_conservative_worse_than_base(self):
        s = compute_scenarios(base_inputs())
        assert s["CONSERVATIVE"]["net_profit"] < s["BASE"]["net_profit"]

    def test_optimistic_better_than_base(self):
        s = compute_scenarios(base_inputs())
        assert s["OPTIMISTIC"]["net_profit"] > s["BASE"]["net_profit"]


class TestCashFlow:
    def test_opening_and_closing(self):
        cf = compute_cashflow(base_inputs(), 6, opening_cash=50000)
        first = cf["rows"][0]
        assert first["closing_cash"] == first["opening_cash"] + first["net_cash_flow"]
        assert cf["rows"][1]["opening_cash"] == cf["rows"][0]["closing_cash"]

    def test_negative_warning(self):
        cf = compute_cashflow(base_inputs(opening_cash=0, initial_investment=0), 3, opening_cash=2000)
        assert cf["negative_months"], "expected negative months with tiny opening cash"
        assert cf["warning"] is not None

    def test_invalid_months_defaults(self):
        cf = compute_cashflow(base_inputs(), 5)
        assert cf["months"] == 5 or cf["months"] in (3, 6, 12)

    def test_twelve_months(self):
        cf = compute_cashflow(base_inputs(), 12)
        assert len(cf["rows"]) == 12


class TestToDecimal:
    def test_none(self):
        assert to_decimal(None) == 0

    def test_comma_string(self):
        assert to_decimal("1,50,000") == 150000

    def test_inf(self):
        assert to_decimal("inf") == 0

    def test_overflow_object(self):
        class Weird:
            def __str__(self):
                raise RuntimeError("boom")
        assert to_decimal(Weird()) == 0
