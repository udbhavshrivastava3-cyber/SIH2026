"""Tests for raw-materials, locations and the three separate PDF reports.

Data-honesty assertions included: no endpoint may return a price/score that
was not entered by the user or computed from user data.
"""
import io

import pytest


@pytest.fixture()
def auth_headers(client):
    client.post("/api/v1/auth/signup", json={
        "email": "mat@test.in", "password": "Test@1234", "full_name": "Mat Owner",
    })
    r = client.post("/api/v1/auth/login", json={"email": "mat@test.in", "password": "Test@1234"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def biz(client, auth_headers):
    r = client.post("/api/v1/business/onboarding", headers=auth_headers, json={
        "name": "Test Bakery", "stage": "EXISTING",
        "state": "Madhya Pradesh", "district": "Dhar", "village": "Kukshi",
        "products_services": "bread and cakes",
    })
    assert r.status_code == 200, r.text
    biz_id = r.json()["id"]
    # financials so sync-financials and reports have a base row
    r = client.post(f"/api/v1/business/{biz_id}/financials/analyze", headers=auth_headers, json={
        "initial_investment": 100000, "rent": 2000, "raw_materials": 5000,
        "selling_price": 50, "units_sold": 400,
    })
    assert r.status_code == 200
    return biz_id


class TestRawMaterials:
    def test_template_applies_by_category(self, client, auth_headers, biz):
        """Bakery-like products text must suggest bakery materials — names only, no prices."""
        r = client.get(f"/api/v1/business/{biz}/raw-materials/template", headers=auth_headers)
        assert r.status_code == 200
        names = [s["name"] for s in r.json()["suggested"]]
        assert any("flour" in n.lower() for n in names)
        assert all("price" not in s for s in r.json()["suggested"])

    def test_apply_template_then_list(self, client, auth_headers, biz):
        r = client.post(f"/api/v1/business/{biz}/raw-materials/apply-template", headers=auth_headers)
        assert r.status_code == 200
        assert r.json()["created_count"] > 0
        r = client.get(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers)
        data = r.json()
        assert data["materials_count"] > 0
        # No fabricated prices: everything starts UNAVAILABLE with zero totals
        assert data["total_monthly_cost"] == 0
        assert all(m["price"] is None and m["data_label"] == "UNAVAILABLE" for m in data["materials"])

    def test_add_edit_delete_material(self, client, auth_headers, biz):
        r = client.post(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers,
                        json={"name": "Custom Glaze", "unit": "litre", "monthly_quantity": 4})
        assert r.status_code == 200
        mid = r.json()["id"]
        assert r.json()["is_custom"] is True

        r = client.put(f"/api/v1/business/{biz}/raw-materials/{mid}", headers=auth_headers,
                       json={"name": "Custom Glaze II", "unit": "litre", "monthly_quantity": 6})
        assert r.json()["name"] == "Custom Glaze II"
        assert r.json()["monthly_quantity"] == 6

        r = client.delete(f"/api/v1/business/{biz}/raw-materials/{mid}", headers=auth_headers)
        assert r.json()["ok"] is True

    def test_price_recording_and_history(self, client, auth_headers, biz):
        r = client.post(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers,
                        json={"name": "Wheat flour", "unit": "kg", "monthly_quantity": 150})
        mid = r.json()["id"]

        r = client.post(f"/api/v1/business/{biz}/raw-materials/{mid}/price", headers=auth_headers,
                        json={"price": 35, "source_type": "USER_ENTERED", "source_name": "Kukshi haat"})
        assert r.status_code == 200
        assert r.json()["monthly_cost"] == 5250.0  # 35 * 150
        assert r.json()["data_label"] == "USER ENTERED"

        client.post(f"/api/v1/business/{biz}/raw-materials/{mid}/price", headers=auth_headers,
                    json={"price": 38, "source_type": "USER_ENTERED"})
        r = client.get(f"/api/v1/business/{biz}/raw-materials/{mid}/price-history", headers=auth_headers)
        data = r.json()
        assert data["has_history"] is True
        # percentage change computed ONLY from the two real recorded points
        assert data["change_pct"] == pytest.approx(8.57, abs=0.02)
        assert len(data["points"]) == 2

    def test_summary_excludes_unpriced(self, client, auth_headers, biz):
        client.post(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers,
                    json={"name": "Sugar", "unit": "kg", "monthly_quantity": 50})
        client.post(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers,
                    json={"name": "Salt", "unit": "kg", "monthly_quantity": 10})
        sugar = [m for m in client.get(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers).json()["materials"] if m["name"] == "Sugar"][0]
        client.post(f"/api/v1/business/{biz}/raw-materials/{sugar['id']}/price", headers=auth_headers,
                    json={"price": 45})
        data = client.get(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers).json()
        assert data["total_monthly_cost"] == 2250.0  # only Sugar; Salt is UNAVAILABLE
        assert data["unpriced_count"] == 1

    def test_sync_financials(self, client, auth_headers, biz):
        client.post(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers,
                    json={"name": "Wheat flour", "unit": "kg", "monthly_quantity": 150})
        mats = client.get(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers).json()["materials"]
        for m in mats:
            client.post(f"/api/v1/business/{biz}/raw-materials/{m['id']}/price", headers=auth_headers,
                        json={"price": 38})

        preview = client.get(f"/api/v1/business/{biz}/raw-materials/sync-financials", headers=auth_headers).json()
        assert preview["calculated_from_materials"] == 5700.0
        assert preview["recomputed_projection"] is not None

        r = client.post(f"/api/v1/business/{biz}/raw-materials/sync-financials/apply", headers=auth_headers)
        assert r.status_code == 200
        # financials row updated; projection recomputed through the SAME engine
        latest = client.get(f"/api/v1/business/{biz}/financials/latest", headers=auth_headers).json()
        assert latest["input"]["raw_materials"] == 5700.0

    def test_sync_requires_priced_materials(self, client, auth_headers, biz):
        client.post(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers,
                    json={"name": "Unpriced thing", "unit": "kg", "monthly_quantity": 5})
        r = client.post(f"/api/v1/business/{biz}/raw-materials/sync-financials/apply", headers=auth_headers)
        assert r.status_code == 400

    def test_business_isolation(self, client, auth_headers, biz):
        """Business B must never see Business A's materials."""
        client.post(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers,
                    json={"name": "A-only material", "unit": "kg"})
        # second business, same user: explicit null business_id forces CREATE
        r = client.post("/api/v1/business/onboarding", headers=auth_headers, json={
            "name": "Second Business", "stage": "IDEA",
            "business_id": None, "business_id_provided": True,
        })
        assert r.status_code == 200, r.text
        biz2 = r.json()["id"]
        assert biz2 != biz
        data2 = client.get(f"/api/v1/business/{biz2}/raw-materials", headers=auth_headers).json()
        names = [m["name"] for m in data2["materials"]]
        assert "A-only material" not in names

    def test_suppliers_crud(self, client, auth_headers, biz):
        r = client.post(f"/api/v1/business/{biz}/raw-materials/suppliers", headers=auth_headers,
                        json={"name": "Indore Traders", "materials_supplied": "Flour, Sugar", "phone": "9000000000"})
        assert r.status_code == 200
        sid = r.json()["id"]
        r = client.put(f"/api/v1/business/{biz}/raw-materials/suppliers/{sid}", headers=auth_headers,
                       json={"name": "Indore Traders Ltd", "materials_supplied": "Flour"})
        assert r.json()["name"] == "Indore Traders Ltd"
        lst = client.get(f"/api/v1/business/{biz}/raw-materials/suppliers/list", headers=auth_headers).json()
        assert len(lst) == 1
        r = client.delete(f"/api/v1/business/{biz}/raw-materials/suppliers/{sid}", headers=auth_headers)
        assert r.json()["ok"] is True


class TestLocations:
    def _add_loc(self, client, headers, biz, label, **kw):
        payload = {"label": label, **kw}
        r = client.post(f"/api/v1/business/{biz}/locations", headers=headers, json=payload)
        assert r.status_code == 200, r.text
        return r.json()["id"]

    def test_empty_score_is_neutral_not_fake(self, client, auth_headers, biz):
        """A location with zero observations must score the neutral midpoint —
        never a fabricated high/low score."""
        loc = self._add_loc(client, auth_headers, biz, "Blank spot")
        data = client.get(f"/api/v1/business/{biz}/locations", headers=auth_headers).json()
        a = next(a for a in data["analyses"] if a["location_id"] == loc)
        assert a["score"] == 50.0  # all six components at neutral midpoint
        assert all(f["status"] == "DATA UNAVAILABLE" for f in a["breakdown"])

    def test_score_uses_recorded_factors(self, client, auth_headers, biz):
        good = self._add_loc(client, auth_headers, biz, "Haat road",
                             demand_level="HIGH", competition_count=1,
                             supplier_access="HIGH", accessibility="HIGH", rent=2000, transport_cost=500)
        bad = self._add_loc(client, auth_headers, biz, "Isolated",
                            demand_level="LOW", competition_count=10,
                            supplier_access="LOW", accessibility="LOW", rent=8000, transport_cost=4000)
        data = client.get(f"/api/v1/business/{biz}/locations", headers=auth_headers).json()
        ag = next(a for a in data["analyses"] if a["location_id"] == good)
        ab = next(a for a in data["analyses"] if a["location_id"] == bad)
        assert ag["score"] > ab["score"]
        # every factor with recorded data must be SCORED (material cost stays
        # honestly DATA UNAVAILABLE — no per-location prices were entered)
        scored = {f["component"] for f in ag["breakdown"] if f["status"] == "SCORED"}
        assert {"Demand", "Competition", "Supplier Availability", "Accessibility",
                "Operating Cost"} <= scored
        # explanation present (the WHY requirement)
        assert any("Strongest" in w for w in ag["why"])

    def test_location_material_prices(self, client, auth_headers, biz):
        loc = self._add_loc(client, auth_headers, biz, "Mandi road")
        r = client.post(f"/api/v1/business/{biz}/locations/{loc}/raw-material-prices",
                        headers=auth_headers, json={"material_name": "Wheat flour", "unit": "kg", "price": 36})
        assert r.status_code == 200
        # upsert same material -> update not duplicate
        client.post(f"/api/v1/business/{biz}/locations/{loc}/raw-material-prices",
                    headers=auth_headers, json={"material_name": "Wheat flour", "unit": "kg", "price": 37})
        prices = client.get(f"/api/v1/business/{biz}/locations/{loc}/raw-material-prices",
                            headers=auth_headers).json()["prices"]
        assert len(prices) == 1 and prices[0]["price"] == 37

    def test_location_price_feeds_material_cost(self, client, auth_headers, biz):
        """Per-location price × the business's own quantity = location material cost."""
        client.post(f"/api/v1/business/{biz}/raw-materials", headers=auth_headers,
                    json={"name": "Wheat flour", "unit": "kg", "monthly_quantity": 150})
        loc = self._add_loc(client, auth_headers, biz, "Mandi")
        client.post(f"/api/v1/business/{biz}/locations/{loc}/raw-material-prices",
                    headers=auth_headers, json={"material_name": "Wheat flour", "unit": "kg", "price": 36})
        data = client.get(f"/api/v1/business/{biz}/locations/{loc}/analysis", headers=auth_headers).json()
        assert data["material_cost"]["total_monthly_cost"] == 5400.0
        assert data["has_material_data"] is True

    def test_compare_locations(self, client, auth_headers, biz):
        a = self._add_loc(client, auth_headers, biz, "Loc A", demand_level="HIGH", competition_count=1)
        b = self._add_loc(client, auth_headers, biz, "Loc B", demand_level="LOW", competition_count=9)
        c = self._add_loc(client, auth_headers, biz, "Loc C")
        r = client.post(f"/api/v1/business/{biz}/locations/compare", headers=auth_headers,
                        json={"location_ids": [a, b, c]})
        assert r.status_code == 200
        data = r.json()
        assert len(data["locations"]) == 3
        factors = {f["factor"]: f["values"] for f in data["factors"]}
        assert factors["Demand"] == ["High", "Low", None]
        # Loc C has no observations → its score is the neutral one
        scores = factors["Opportunity Score"]
        assert scores[0] > scores[1]  # recorded data differentiates
        assert scores[2] == 50.0

    def test_compare_requires_two(self, client, auth_headers, biz):
        r = client.post(f"/api/v1/business/{biz}/locations/compare", headers=auth_headers,
                        json={"location_ids": [1]})
        assert r.status_code == 400

    def test_ownership_guard(self, client, biz):
        client.post("/api/v1/auth/signup", json={"email": "other2@test.in", "password": "Test@1234", "full_name": "O"})
        r = client.post("/api/v1/auth/login", json={"email": "other2@test.in", "password": "Test@1234"})
        other = {"Authorization": f"Bearer {r.json()['access_token']}"}
        assert client.get(f"/api/v1/business/{biz}/locations", headers=other).status_code == 404
        assert client.get(f"/api/v1/business/{biz}/raw-materials", headers=other).status_code == 404


class TestReports:
    def test_business_plan_pdf(self, client, auth_headers, biz):
        r = client.post(f"/api/v1/business/{biz}/reports/business-plan", headers=auth_headers)
        assert r.status_code == 200
        assert r.headers["content-type"] == "application/pdf"
        assert r.content[:5] == b"%PDF-"

    def test_risk_report_pdf(self, client, auth_headers, biz):
        r = client.post(f"/api/v1/business/{biz}/reports/risk", headers=auth_headers)
        assert r.status_code == 200
        assert r.content[:5] == b"%PDF-"

    def test_action_plan_pdf(self, client, auth_headers, biz):
        r = client.post(f"/api/v1/business/{biz}/reports/action-plan", headers=auth_headers)
        assert r.status_code == 200
        assert r.content[:5] == b"%PDF-"

    def test_reports_are_distinct_documents(self, client, auth_headers, biz):
        """Each button generates a genuinely different PDF."""
        plan = client.post(f"/api/v1/business/{biz}/reports/business-plan", headers=auth_headers).content
        risk = client.post(f"/api/v1/business/{biz}/reports/risk", headers=auth_headers).content
        action = client.post(f"/api/v1/business/{biz}/reports/action-plan", headers=auth_headers).content
        assert plan != risk != action
        assert len(plan) > 1000 and len(risk) > 1000 and len(action) > 1000

    def test_business_plan_requires_financials(self, client, auth_headers):
        client.post("/api/v1/auth/signup", json={"email": "nofin@test.in", "password": "Test@1234", "full_name": "N"})
        r = client.post("/api/v1/auth/login", json={"email": "nofin@test.in", "password": "Test@1234"})
        h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        rb = client.post("/api/v1/business/onboarding", headers=h, json={"name": "X", "stage": "IDEA"})
        r = client.post(f"/api/v1/business/{rb.json()['id']}/reports/business-plan", headers=h)
        assert r.status_code == 400

    def test_risk_report_says_insufficient_data(self, client, auth_headers):
        """No financials + no materials + no locations → honest message in PDF."""
        client.post("/api/v1/auth/signup", json={"email": "nodata@test.in", "password": "Test@1234", "full_name": "N"})
        r = client.post("/api/v1/auth/login", json={"email": "nodata@test.in", "password": "Test@1234"})
        h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        rb = client.post("/api/v1/business/onboarding", headers=h, json={"name": "X", "stage": "IDEA"})
        r = client.post(f"/api/v1/business/{rb.json()['id']}/reports/risk", headers=h)
        assert r.status_code == 200
        # The PDF text contains the insufficient-data message (uncompressed stream)
        assert b"Insufficient data" in r.content
