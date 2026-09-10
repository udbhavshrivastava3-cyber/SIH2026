"""Tests for scoring and risk engines."""
from types import SimpleNamespace

from app.services.risk_engine import build_risk_assessment, overall_risk_level, severity_of
from app.services.scoring import compute_business_health, compute_loan_readiness
from app.services.market_analysis import compute_market_opportunity, build_swot
from app.services.scheme_engine import match_schemes
from app.services.action_plan import generate_action_plan


def make_business(**kw):
    defaults = dict(
        stage="EXISTING", name="Test Unit", category=None, category_id=None,
        state="Madhya Pradesh", district="Dhar", block="Gandhwani", village="Kukshi",
        products_services="Chips", investment_available=200000, monthly_sales=60000,
        monthly_expenses=45000, customers_per_month=400, employees=2,
        current_problems="", goals="Grow", funding_requirement=100000,
        extra={"documents": {"aadhaar": True, "pan": True, "bank_account": True},
               "registrations": ["Udyam"], "existing_debt": False},
    )
    defaults.update(kw)
    return SimpleNamespace(**defaults)


def make_fin():
    return {
        "profit_margin": 18.3, "margin_of_safety_pct": 40.0, "net_profit": 11000,
        "break_even_units": 1081, "working_capital_requirement": 0, "initial_investment": 200000,
        "monthly_revenue": 60000, "funding_gap": 0,
    }


class TestRiskEngine:
    def test_healthy_business_lower_risk(self):
        risks = build_risk_assessment(make_business(), make_fin())
        assert all(r["severity"] in ("LOW", "MEDIUM", "HIGH") for r in risks)
        assert risks == sorted(risks, key=lambda r: r["score"], reverse=True)

    def test_loss_making_flags_financial_risk(self):
        fin = make_fin()
        fin["profit_margin"] = -5
        risks = build_risk_assessment(make_business(), fin)
        assert any("loss-making" in r["title"].lower() for r in risks)

    def test_no_sales_flags_demand_risk(self):
        risks = build_risk_assessment(make_business(monthly_sales=0), make_fin())
        assert any(r["category"] == "DEMAND" for r in risks)

    def test_every_risk_has_fields(self):
        risks = build_risk_assessment(make_business(), make_fin())
        for r in risks:
            assert {"category", "title", "probability", "impact", "score", "severity",
                    "explanation", "mitigation", "data_basis"} <= set(r.keys())

    def test_severity_thresholds(self):
        assert severity_of(13) == "HIGH"
        assert severity_of(7) == "MEDIUM"
        assert severity_of(3) == "LOW"

    def test_overall_level(self):
        risks = [{"severity": "HIGH"}, {"severity": "HIGH"}]
        assert overall_risk_level(risks) == "HIGH"


class TestBusinessHealth:
    def test_score_bounds(self):
        h = compute_business_health(make_business(), make_fin(), 75.0, 80.0, "MEDIUM")
        assert 0 <= h["score"] <= 100

    def test_healthy_business_scores_well(self):
        h = compute_business_health(make_business(), make_fin(), 80.0, 85.0, "LOW")
        assert h["score"] > 60

    def test_components_have_explanations(self):
        h = compute_business_health(make_business(), make_fin(), 75.0, 80.0, "MEDIUM")
        for c in h["components"]:
            assert c["explanation"]
            assert c["earned"] <= c["max"]


class TestLoanReadiness:
    def test_good_profile_scores(self):
        loan = compute_loan_readiness(make_business(), make_fin(),
                                      {"rows": [1] * 6, "negative_months": []})
        assert loan["score"] > 60
        assert loan["disclaimer"]

    def test_weak_profile_flags(self):
        b = make_business(monthly_sales=0, extra={})
        loan = compute_loan_readiness(b, make_fin(), None)
        assert "revenue_consistency" in loan["weak_areas"]
        assert loan["recommendations"]


class TestMarket:
    def test_opportunity_score_components(self):
        result = compute_market_opportunity({
            "stage": "EXISTING",
            "demand_indicators": [{"indicator": "a"}, {"indicator": "b"}],
            "competitors_mentioned": [],
            "pricing": {"typical_price": 25},
            "transportation": {"connected": True},
            "seasonality": {"notes": "festival season high"},
        })
        assert 0 <= result["score"] <= 100
        assert len(result["components"]) == 6

    def test_swot_present(self):
        swot = build_swot(make_business(), make_fin(), [])
        assert set(swot.keys()) == {"strengths", "weaknesses", "opportunities", "threats"}


class TestActionPlan:
    def test_timeframes_present(self):
        items = generate_action_plan(make_business(), make_fin(),
                                     [{"title": "Risk", "mitigation": "Do X"}], None)
        frames = {i["timeframe"] for i in items}
        assert "TODAY" in frames and "THIS WEEK" in frames and "THIS MONTH" in frames

    def test_every_item_measurable(self):
        items = generate_action_plan(make_business(), make_fin(), [], None)
        for it in items:
            assert it["measurable"]


class TestSchemeMatching:
    def test_demo_business_matches_mp_and_food(self, db_session):
        from app.models import BusinessCategory, GovernmentScheme, User, Business, FinancialInput
        from datetime import datetime, timezone

        cat = BusinessCategory(name="Food Processing", description="food")
        db_session.add(cat)
        db_session.flush()
        u = User(email="s@test.in", hashed_password="x", full_name="S")
        db_session.add(u)
        db_session.flush()
        b = Business(owner_id=u.id, name="T", stage="EXISTING", category_id=cat.id,
                     state="Madhya Pradesh", investment_available=200000, funding_requirement=150000)
        db_session.add(b)
        db_session.flush()
        db_session.add(GovernmentScheme(
            name="PMFME", authority="MoFPI", purpose="food units",
            eligibility="micro food units", benefits="35% subsidy",
            funding_type="LOAN_PLUS_SUBSIDY", required_documents=["Aadhaar"],
            application_process="online", official_source="https://pmfme.mofpi.gov.in",
            applicable_states=None, applicable_categories=["Food Processing"],
            applicable_stages=["EXISTING"], last_verified_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ))
        db_session.add(GovernmentScheme(
            name="MP State Scheme", authority="GoMP", purpose="state support",
            eligibility="MP residents", benefits="margin money",
            funding_type="LOAN_PLUS_SUBSIDY", required_documents=[],
            application_process="DTIC", official_source="https://msme.mp.gov.in",
            applicable_states=["Madhya Pradesh"], applicable_categories=None,
            applicable_stages=None, last_verified_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ))
        db_session.commit()

        results = match_schemes(db_session, b)
        names = [r["name"] for r in results]
        assert "PMFME" in names
        assert "MP State Scheme" in names
        pmfme = next(r for r in results if r["name"] == "PMFME")
        assert pmfme["match_score"] > 40
        assert "Potentially applicable" in pmfme["disclaimer"]

    def test_state_scheme_excluded_for_other_state(self, db_session):
        from app.models import BusinessCategory, GovernmentScheme, User, Business
        from datetime import datetime, timezone

        cat = BusinessCategory(name="Dairy", description="dairy")
        db_session.add(cat)
        db_session.flush()
        u = User(email="s2@test.in", hashed_password="x", full_name="S2")
        db_session.add(u)
        db_session.flush()
        b = Business(owner_id=u.id, name="T2", stage="EXISTING", category_id=cat.id,
                     state="Bihar", investment_available=100000)
        db_session.add(GovernmentScheme(
            name="MP Only Scheme", authority="GoMP", purpose="state",
            eligibility="MP only", benefits="x", funding_type="SUBSIDY",
            required_documents=[], application_process="DTIC",
            official_source="https://msme.mp.gov.in", applicable_states=["Madhya Pradesh"],
            applicable_categories=None, applicable_stages=None,
            last_verified_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ))
        db_session.commit()

        results = match_schemes(db_session, b)
        assert all(r["name"] != "MP Only Scheme" for r in results)
