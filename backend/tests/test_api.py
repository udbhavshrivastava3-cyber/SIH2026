"""API integration tests: signup/login/onboarding/financials/analysis/schemes."""
import pytest


@pytest.fixture()
def auth_headers(client):
    client.post("/api/v1/auth/signup", json={
        "email": "owner@test.in", "password": "Test@1234", "full_name": "Test Owner",
    })
    r = client.post("/api/v1/auth/login", json={"email": "owner@test.in", "password": "Test@1234"})
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def business_id(client, auth_headers):
    r = client.post("/api/v1/business/onboarding", headers=auth_headers, json={
        "name": "Test Snacks", "stage": "EXISTING",
        "state": "Madhya Pradesh", "district": "Dhar", "block": "Gandhwani", "village": "Kukshi",
        "products_services": "Chips", "investment_available": 200000,
        "monthly_sales": 65000, "monthly_expenses": 48000,
        "customers_per_month": 400, "employees": 2,
        "current_problems": "packaging cost", "goals": "grow",
        "funding_requirement": 150000,
    })
    assert r.status_code == 200, r.text
    return r.json()["id"]


class TestAuth:
    def test_signup_login_flow(self, client):
        r = client.post("/api/v1/auth/signup", json={
            "email": "a@b.in", "password": "Password@1", "full_name": "A B"})
        assert r.status_code == 200
        assert "access_token" in r.json()

        r = client.post("/api/v1/auth/login", json={"email": "a@b.in", "password": "Password@1"})
        assert r.status_code == 200

    def test_duplicate_signup_409(self, client):
        client.post("/api/v1/auth/signup", json={
            "email": "dup@b.in", "password": "Password@1", "full_name": "A"})
        r = client.post("/api/v1/auth/signup", json={
            "email": "dup@b.in", "password": "Password@1", "full_name": "A"})
        assert r.status_code == 409

    def test_wrong_password_401(self, client):
        client.post("/api/v1/auth/signup", json={
            "email": "w@b.in", "password": "Password@1", "full_name": "A"})
        r = client.post("/api/v1/auth/login", json={"email": "w@b.in", "password": "wrongpass"})
        assert r.status_code == 401

    def test_protected_route_requires_token(self, client):
        r = client.get("/api/v1/auth/me")
        assert r.status_code == 401

    def test_short_password_422(self, client):
        r = client.post("/api/v1/auth/signup", json={
            "email": "s@b.in", "password": "short", "full_name": "A"})
        assert r.status_code == 422

    def test_me_returns_profile(self, client, auth_headers):
        r = client.get("/api/v1/auth/me", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["email"] == "owner@test.in"


class TestOnboarding:
    def test_create_business(self, client, auth_headers, business_id):
        assert business_id > 0
        r = client.get("/api/v1/business/me", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["name"] == "Test Snacks"

    def test_update_business(self, client, auth_headers, business_id):
        r = client.post("/api/v1/business/onboarding", headers=auth_headers, json={
            "name": "Updated Snacks", "stage": "EXPANSION",
        })
        assert r.status_code == 200
        assert r.json()["name"] == "Updated Snacks"
        assert r.json()["stage"] == "EXPANSION"

    def test_invalid_stage_422(self, client, auth_headers):
        r = client.post("/api/v1/business/onboarding", headers=auth_headers, json={
            "name": "X", "stage": "NOT_A_STAGE"})
        assert r.status_code == 422

    def test_categories_endpoint(self, client):
        r = client.get("/api/v1/business/categories")
        assert r.status_code == 200


class TestOwnership:
    def test_cannot_access_other_business(self, client, business_id):
        client.post("/api/v1/auth/signup", json={
            "email": "other@test.in", "password": "Test@1234", "full_name": "Other"})
        r = client.post("/api/v1/auth/login", json={"email": "other@test.in", "password": "Test@1234"})
        other_headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        resp = client.get(f"/api/v1/business/{business_id}", headers=other_headers)
        assert resp.status_code == 404


class TestFinancials:
    def test_analyze_computes(self, client, auth_headers, business_id):
        r = client.post(f"/api/v1/business/{business_id}/financials/analyze",
                        headers=auth_headers, json={
                            "initial_investment": 200000, "equipment": 80000,
                            "rent": 3000, "raw_materials": 22000, "labor": 9000,
                            "transportation": 3000, "utilities": 2500, "packaging": 6000,
                            "marketing": 2000, "other_expenses": 1500,
                            "selling_price": 25, "units_sold": 2400})
        assert r.status_code == 200
        data = r.json()
        assert data["monthly_revenue"] == 60000.0
        assert data["net_profit"] == 11000.0
        assert data["break_even_units"] == 1080.0

    def test_latest_returns_saved(self, client, auth_headers, business_id):
        client.post(f"/api/v1/business/{business_id}/financials/analyze",
                    headers=auth_headers, json={"selling_price": 25, "units_sold": 100})
        r = client.get(f"/api/v1/business/{business_id}/financials/latest", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["input"]["selling_price"] == 25

    def test_scenarios_without_input_400(self, client, auth_headers, business_id):
        r = client.post(f"/api/v1/business/{business_id}/financials/scenarios",
                        headers=auth_headers, json={})
        assert r.status_code == 400

    def test_scenarios_with_input(self, client, auth_headers, business_id):
        client.post(f"/api/v1/business/{business_id}/financials/analyze",
                    headers=auth_headers, json={"selling_price": 25, "units_sold": 2400,
                                                "rent": 3000, "raw_materials": 22000})
        r = client.post(f"/api/v1/business/{business_id}/financials/scenarios",
                        headers=auth_headers, json={})
        assert r.status_code == 200
        assert set(r.json().keys()) == {"CONSERVATIVE", "BASE", "OPTIMISTIC"}

    def test_cashflow(self, client, auth_headers, business_id):
        client.post(f"/api/v1/business/{business_id}/financials/analyze",
                    headers=auth_headers, json={"selling_price": 25, "units_sold": 2400,
                                                "rent": 3000, "raw_materials": 22000})
        r = client.post(f"/api/v1/business/{business_id}/financials/cashflow",
                        headers=auth_headers, json={"months": 6})
        assert r.status_code == 200
        data = r.json()
        assert len(data["rows"]) == 6

    def test_negative_price_rejected(self, client, auth_headers, business_id):
        r = client.post(f"/api/v1/business/{business_id}/financials/analyze",
                        headers=auth_headers, json={"selling_price": -5})
        assert r.status_code == 422


class TestAnalysis:
    def test_market_analysis(self, client, auth_headers, business_id):
        r = client.get(f"/api/v1/business/{business_id}/market", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert "opportunity" in data and "swot" in data
        assert data["opportunity"]["score"] >= 0

    def test_risks(self, client, auth_headers, business_id):
        r = client.get(f"/api/v1/business/{business_id}/risks", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()["risks"]) > 0
        assert r.json()["overall_level"] in ("LOW", "MEDIUM", "MEDIUM-HIGH", "HIGH")

    def test_health_score(self, client, auth_headers, business_id):
        r = client.get(f"/api/v1/business/{business_id}/health-score", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert 0 <= data["health"]["score"] <= 100

    def test_loan_readiness_requires_financials(self, client, auth_headers, business_id):
        r = client.get(f"/api/v1/business/{business_id}/loan-readiness", headers=auth_headers)
        assert r.status_code == 400  # no financial inputs yet

    def test_action_plan(self, client, auth_headers, business_id):
        r = client.get(f"/api/v1/business/{business_id}/action-plan", headers=auth_headers)
        assert r.status_code == 200
        assert len(r.json()["items"]) > 0

    def test_schemes(self, client, auth_headers, business_id, db_session):
        from app.models import GovernmentScheme
        from datetime import datetime, timezone
        db_session.add(GovernmentScheme(
            name="Test Scheme", authority="GoI", purpose="test",
            eligibility="all", benefits="benefit", funding_type="SUBSIDY",
            required_documents=[], application_process="portal",
            official_source="https://gov.in", applicable_states=None,
            applicable_categories=None, applicable_stages=None,
            last_verified_date=datetime(2026, 1, 1, tzinfo=timezone.utc)))
        db_session.commit()
        r = client.get(f"/api/v1/business/{business_id}/schemes", headers=auth_headers)
        assert r.status_code == 200
        names = [s["name"] for s in r.json()["schemes"]]
        assert "Test Scheme" in names


class TestCompetitors:
    def test_add_and_list(self, client, auth_headers, business_id):
        r = client.post(f"/api/v1/business/{business_id}/competitors", headers=auth_headers,
                        json={"name": "Rival", "price": 30})
        assert r.status_code == 200
        r = client.get(f"/api/v1/business/{business_id}/competitors", headers=auth_headers)
        assert len(r.json()) == 1
        assert r.json()[0]["name"] == "Rival"

    def test_competitors_feed_market_analysis(self, client, auth_headers, business_id):
        """Recorded competitors must actually reach the market analysis
        (regression: missing relationship silently dropped them)."""
        r0 = client.get(f"/api/v1/business/{business_id}/market", headers=auth_headers)
        assert r0.status_code == 200
        before = r0.json()["opportunity"]["components"]
        comp_before = next(c for c in before if c["component"] == "Competition")
        assert "No competitors recorded" in comp_before["explanation"]

        client.post(f"/api/v1/business/{business_id}/competitors", headers=auth_headers,
                    json={"name": "Rival A", "price": 30})
        client.post(f"/api/v1/business/{business_id}/competitors", headers=auth_headers,
                    json={"name": "Rival B", "price": 40})

        r1 = client.get(f"/api/v1/business/{business_id}/market", headers=auth_headers)
        data = r1.json()
        names = [c["name"] for c in data["competitors_mentioned"]]
        assert "Rival A" in names and "Rival B" in names
        # two competitors -> best competition band
        comp = next(c for c in data["opportunity"]["components"] if c["component"] == "Competition")
        assert comp["earned"] == 20.0
        # SWOT threats include the recorded competitors
        assert any("Rival A" in t for t in data["swot"]["threats"])
        # competitor average price becomes a pricing benchmark
        assert data["pricing"]["competitor_avg_price"] == 35.0

    def test_health_score_reflects_competitors(self, client, auth_headers, business_id):
        """Health score's market component must see competitor data too."""
        r0 = client.get(f"/api/v1/business/{business_id}/health-score", headers=auth_headers)
        assert r0.status_code == 200
        client.post(f"/api/v1/business/{business_id}/competitors", headers=auth_headers,
                    json={"name": "Rival", "price": 30})
        r1 = client.get(f"/api/v1/business/{business_id}/health-score", headers=auth_headers)
        assert r1.status_code == 200
        assert r1.json()["market_score"] != r0.json()["market_score"]


class TestAdminRBAC:
    def test_admin_endpoint_requires_admin(self, client, auth_headers):
        r = client.get("/api/v1/admin/overview", headers=auth_headers)
        assert r.status_code == 403

    def test_admin_can_access(self, client, db_session):
        from app.core.security import hash_password
        from app.models import User
        admin = User(email="root@test.in", hashed_password=hash_password("Admin@1"), full_name="Root",
                     role="ADMIN")
        db_session.add(admin)
        db_session.commit()
        r = client.post("/api/v1/auth/login", json={"email": "root@test.in", "password": "Admin@1"})
        token = r.json()["access_token"]
        resp = client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert "users" in resp.json()


class TestAdvisorStream:
    def test_stream_endpoint_sse(self, client, auth_headers, business_id):
        r = client.post("/api/v1/advisor/chat/stream", headers=auth_headers,
                        json={"message": "hello advisor"})
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        assert "event: meta" in r.text
        assert "event: final" in r.text

        conv_id = int(r.headers["conversation-id"])
        r2 = client.get(f"/api/v1/advisor/conversations/{conv_id}", headers=auth_headers)
        roles = [m["role"] for m in r2.json()["messages"]]
        assert roles == ["user", "assistant"]  # both sides persisted

    def test_stream_requires_auth(self, client):
        r = client.post("/api/v1/advisor/chat/stream", json={"message": "hi"})
        assert r.status_code == 401


class TestHealthEndpoint:
    def test_public_health(self, client):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
