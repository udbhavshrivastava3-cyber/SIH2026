"""Tests for the live Agmarknet price feed (all mocked — no network).

Asserts the data-honesty contract: live prices only for mapped, kg-convertible
materials; everything else stays UNAVAILABLE with a reason; applied prices are
recorded as LIVE_API with full source attribution.
"""
import pytest


@pytest.fixture()
def auth_headers(client):
    client.post("/api/v1/auth/signup", json={
        "email": "feed@test.in", "password": "Test@1234", "full_name": "Feed Owner",
    })
    r = client.post("/api/v1/auth/login", json={"email": "feed@test.in", "password": "Test@1234"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def biz_with_materials(client, auth_headers):
    r = client.post("/api/v1/business/onboarding", headers=auth_headers, json={
        "name": "Feed Bakery", "stage": "EXISTING",
        "state": "Madhya Pradesh", "district": "Dhar",
        "products_services": "bread",
    })
    biz_id = r.json()["id"]
    created = []
    for name, unit, qty in [
        ("Wheat flour (maida)", "kg", 150),
        ("Sugar", "kg", 50),
        ("Milk", "litre", 40),       # non-convertible unit -> never fed live
        ("Handmade ribbon", "unit", 10),  # no commodity mapping
    ]:
        rr = client.post(f"/api/v1/business/{biz_id}/raw-materials", headers=auth_headers,
                         json={"name": name, "unit": unit, "monthly_quantity": qty})
        created.append(rr.json()["id"])
    return biz_id, created


REC = {
    "state": "Madhya Pradesh", "district": "Sagar", "market": "Bamora APMC",
    "commodity": "Wheat", "variety": "Mill Quality", "grade": "FAQ",
    "arrival_date": "17/09/2026", "min_price": 2481, "max_price": 2850, "modal_price": 2850,
}


def fake_fetch_wheat(filters):
    """Mock fetch: Wheat succeeds; anything else returns no records."""
    if "Wheat" in filters.get("filters[commodity]", ""):
        return [REC]
    return []


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Never let tests hit the real api.data.gov.in."""
    from app.services import price_feed
    monkeypatch.setattr(price_feed, "_fetch_mandi", fake_fetch_wheat)


class TestCommodityMapping:
    def test_basic_mapping(self):
        from app.services.price_feed import commodity_for
        assert commodity_for("Wheat flour (maida)") == "Wheat"
        assert commodity_for("Sugar") == "Sugar"
        assert commodity_for("Potato") == "Potato"

    def test_unmapped_returns_none(self):
        from app.services.price_feed import commodity_for
        assert commodity_for("Handmade ribbon") is None

    def test_quintal_conversion(self):
        from app.services.price_feed import _quintal_to_kg
        assert _quintal_to_kg(2850) == 28.5
        assert _quintal_to_kg(0) is None
        assert _quintal_to_kg(None) is None


class TestSuggestions:
    def test_live_and_unavailable_mix(self, client, auth_headers, biz_with_materials):
        biz_id, ids = biz_with_materials
        # _fetch_mandi is autouse-patched to the fake; endpoint uses it via default.
        r = client.get(f"/api/v1/business/{biz_id}/raw-materials/live-prices/suggestions",
                       headers=auth_headers)
        assert r.status_code == 200
        results = {x["name"]: x for x in r.json()["results"]}
        # Wheat flour: live at 2850/100 = 28.50 with full source attribution
        assert results["Wheat flour (maida)"]["available"] is True
        assert results["Wheat flour (maida)"]["live_price"] == 28.5
        assert "Agmarknet" in results["Wheat flour (maida)"]["source_name"]
        assert "17/09/2026" in results["Wheat flour (maida)"]["source_name"]
        # Non-convertible unit: honest refusal, no price
        assert results["Milk"]["available"] is False
        assert results["Milk"]["live_price"] is None
        # Unmapped commodity: honest refusal
        assert results["Handmade ribbon"]["available"] is False

    def test_no_records_is_unavailable_not_fake(self, client, auth_headers, biz_with_materials, monkeypatch):
        biz_id, _ = biz_with_materials
        from app.services import price_feed
        monkeypatch.setattr(price_feed, "_fetch_mandi", lambda f: [])
        r = client.get(f"/api/v1/business/{biz_id}/raw-materials/live-prices/suggestions",
                       headers=auth_headers)
        results = r.json()["results"]
        assert all(x["available"] is False for x in results)
        assert all(x["live_price"] is None for x in results)

    def test_endpoint_works(self, client, auth_headers, biz_with_materials):
        biz_id, _ = biz_with_materials
        r = client.get(f"/api/v1/business/{biz_id}/raw-materials/live-prices/suggestions",
                       headers=auth_headers)
        assert r.status_code == 200
        by_name = {x["name"]: x for x in r.json()["results"]}
        assert by_name["Wheat flour (maida)"]["available"] is True


class TestApplyLive:
    def test_apply_records_live_api_source(self, client, auth_headers, biz_with_materials):
        biz_id, ids = biz_with_materials
        r = client.post(f"/api/v1/business/{biz_id}/raw-materials/live-prices/apply",
                        headers=auth_headers, json={"material_ids": [ids[0], ids[1]]})
        # ids[1] is Sugar — no live record in the mock -> must fail honestly
        data = r.json()
        applied_ids = [a["material_id"] for a in data["applied"]]
        assert applied_ids == [ids[0]]
        assert [f["material_id"] for f in data["failed"]] == [ids[1]]

        # Now the material summary must show the LIVE label
        mats = client.get(f"/api/v1/business/{biz_id}/raw-materials", headers=auth_headers).json()
        flour = next(m for m in mats["materials"] if m["id"] == ids[0])
        assert flour["price"] == 28.5
        assert flour["data_label"] == "LIVE"
        assert "Agmarknet" in flour["price_source_name"]
        # monthly cost computed from live price x user quantity
        assert flour["monthly_cost"] == pytest.approx(28.5 * 150)

    def test_apply_rejects_non_live_material(self, client, auth_headers, biz_with_materials):
        biz_id, ids = biz_with_materials
        r = client.post(f"/api/v1/business/{biz_id}/raw-materials/live-prices/apply",
                        headers=auth_headers, json={"material_ids": [ids[2]]})  # Milk (litre)
        data = r.json()
        assert data["applied"] == []
        assert data["failed"][0]["material_id"] == ids[2]

    def test_apply_validates_body(self, client, auth_headers, biz_with_materials):
        biz_id, _ = biz_with_materials
        r = client.post(f"/api/v1/business/{biz_id}/raw-materials/live-prices/apply",
                        headers=auth_headers, json={"material_ids": []})
        assert r.status_code == 400

    def test_apply_is_business_scoped(self, client, auth_headers, biz_with_materials):
        biz_id, ids = biz_with_materials
        # another user's attempt fails via ownership guard on a foreign material id
        client.post("/api/v1/auth/signup", json={"email": "feed2@test.in", "password": "Test@1234", "full_name": "F2"})
        tok = client.post("/api/v1/auth/login", json={"email": "feed2@test.in", "password": "Test@1234"}).json()["access_token"]
        h2 = {"Authorization": f"Bearer {tok}"}
        rb = client.post("/api/v1/business/onboarding", headers=h2,
                         json={"name": "Other Biz", "stage": "IDEA", "business_id": None, "business_id_provided": True})
        other_biz = rb.json()["id"]
        r = client.post(f"/api/v1/business/{other_biz}/raw-materials/live-prices/apply",
                        headers=h2, json={"material_ids": ids})
        # Material ids belong to another business -> nothing applied
        assert r.json()["applied"] == []
