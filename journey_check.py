"""One-off QA: complete new-entrepreneur journey against the live API."""
import json
import time
import urllib.request

BASE = "http://localhost:8000/api/v1"
FAILS = []
CHECKS = [0]


def call(method, path, token=None, body=None, raw=False):
    req = urllib.request.Request(BASE + path, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data) as r:
            payload = r.read()
            return r.status, (payload if raw else json.loads(payload or b"{}"))
    except urllib.error.HTTPError as e:
        payload = e.read()
        try:
            return e.code, json.loads(payload)
        except Exception:
            return e.code, payload


def check(name, cond, detail=""):
    CHECKS[0] += 1
    mark = "PASS" if cond else "FAIL"
    print(f"{mark}  {name}" + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        FAILS.append(f"{name}: {detail}")


# 1. signup
email = f"judge{int(time.time())}@test.in"
st, d = call("POST", "/auth/signup", body={"email": email, "password": "Judge@1234",
                                           "full_name": "Judge Kavita", "phone": "9876543210"})
check("signup returns token", st == 200 and d.get("access_token"), f"st={st} {d}")
tok = d["access_token"]

# 2. pre-onboarding state
st, d = call("GET", "/business/me", tok)
check("business/me exists=false before onboarding", d.get("exists") is False and d.get("id") == 0, str(d))

# 3. categories
st, cats = call("GET", "/business/categories", tok)
check("categories list non-empty", st == 200 and len(cats) > 0, f"st={st}")
food = next((c for c in cats if "food" in c["name"].lower()), None)
check("Food Processing category exists", food is not None)

# 4. onboarding
st, b = call("POST", "/business/onboarding", tok, {
    "name": "Kavita Achaar Bhandar", "stage": "STARTING", "category_id": food["id"],
    "state": "Madhya Pradesh", "district": "Sehore", "block": "Nasrullaganj",
    "village": "Bhairunda", "products_services": "Mango pickle, lemon pickle",
    "investment_available": 60000, "monthly_sales": 0, "monthly_expenses": 0,
    "customers_per_month": 0, "employees": 1, "funding_requirement": 100000})
check("onboarding creates business", st == 200 and b.get("id", 0) > 0, f"st={st} {b}")
check("category resolved", b.get("category_name") == food["name"], str(b.get("category_name")))
biz = b["id"]

# 5. dashboard queries BEFORE financials (new-user state)
st, hs = call("GET", f"/business/{biz}/health-score", tok)
check("health-score works with no financials", st == 200 and "health" in hs, f"st={st} {str(hs)[:120]}")
st, d = call("GET", f"/business/{biz}/action-plan", tok)
check("action-plan works with no financials", st == 200 and isinstance(d.get("items"), list), f"st={st}")
st, d = call("GET", f"/business/{biz}/risks", tok)
check("risks works with no financials", st == 200 and isinstance(d.get("risks"), list), f"st={st}")
st, d = call("GET", f"/business/{biz}/schemes", tok)
check("schemes works with no financials", st == 200 and isinstance(d.get("schemes"), list), f"st={st}")
st, d = call("GET", f"/business/{biz}/financials/latest", tok)
check("financials/latest null before analyze", st == 200 and d.get("projection") is None, str(d))
st, d = call("POST", f"/business/{biz}/financials/scenarios", tok, {})
check("scenarios blocked before analyze (400, clear message)", st == 400 and "financial" in d.get("detail", "").lower(), f"st={st} {d}")
st, d = call("POST", f"/business/{biz}/reports/business-plan", tok)
check("PDF blocked before analyze (400)", st == 400, f"st={st}")

# 6. financial analyze — hand-computed expectations
st, r = call("POST", f"/business/{biz}/financials/analyze", tok, {
    "selling_price": 80, "units_sold": 500, "rent": 2000, "raw_materials": 15000,
    "labor": 4000, "transportation": 2000, "utilities": 1000, "packaging": 3000,
    "marketing": 1000, "other_expenses": 500, "initial_investment": 60000, "equipment": 25000})
check("analyze 200", st == 200, f"st={st} {str(r)[:200]}")
check("revenue = 40000", r["monthly_revenue"] == 40000.0, str(r["monthly_revenue"]))
check("variable = 24000", r["variable_costs"] == 24000.0, str(r["variable_costs"]))
check("fixed = 4500", r["fixed_costs"] == 4500.0, str(r["fixed_costs"]))
check("profit = 11500", r["net_profit"] == 11500.0, str(r["net_profit"]))
check("margin = 28.75 (~1dp)", abs(r["profit_margin"] - 28.75) < 0.11, str(r["profit_margin"]))
vpu = 24000 / 500  # 48
cpu = 80 - vpu     # 32
import math
be = math.ceil(4500 / cpu)  # 141
check("break-even units = 141", r["break_even_units"] == float(be), str(r["break_even_units"]))
check("break-even revenue = 141*80", r["break_even_revenue"] == be * 80.0, str(r["break_even_revenue"]))
roi = 11500 * 12 / 60000 * 100  # 230
check("ROI = 230%", abs(r["roi_pct"] - 230) < 0.5, str(r["roi_pct"]))
check("payback = 60000/11500", abs(r["payback_months"] - 60000 / 11500) < 0.1, str(r["payback_months"]))
check("profitable → funding gap = opex floor (28500)", r["funding_gap"] == 28500.0, str(r["funding_gap"]))
check("margin of safety > 0", r["margin_of_safety_pct"] > 0, str(r["margin_of_safety_pct"]))
check("no warnings for healthy business", r["warnings"] == [], str(r["warnings"]))

# 7. scenarios & cashflow
st, s = call("POST", f"/business/{biz}/financials/scenarios", tok, {})
check("scenarios 3 keys", st == 200 and set(s) == {"CONSERVATIVE", "BASE", "OPTIMISTIC"}, f"st={st}")
check("C < B < O", s["CONSERVATIVE"]["net_profit"] < s["BASE"]["net_profit"] < s["OPTIMISTIC"]["net_profit"],
      f"{s['CONSERVATIVE']['net_profit']} {s['BASE']['net_profit']} {s['OPTIMISTIC']['net_profit']}")
st, cf = call("POST", f"/business/{biz}/financials/cashflow", tok, {"months": 6, "opening_cash": 20000})
check("cashflow 6 rows", st == 200 and len(cf["rows"]) == 6, f"st={st}")
check("cashflow chain", all(cf["rows"][i]["opening_cash"] == cf["rows"][i - 1]["closing_cash"] for i in range(1, 6)))
check("month1 outflow includes equipment", cf["rows"][0]["cash_outflow"] > 24000 + 4500, str(cf["rows"][0]["cash_outflow"]))

# 8. funding plan
st, fp = call("POST", f"/business/{biz}/funding-plan", tok)
check("funding-plan 200 with rationale", st == 200 and "rationale" in fp and fp["total_requirement"] > 0, f"st={st} {str(fp)[:150]}")

# 9. loan readiness
st, lr = call("GET", f"/business/{biz}/loan-readiness", tok)
check("loan-readiness 200 with score", st == 200 and isinstance(lr.get("score"), (int, float)), f"st={st} {str(lr)[:150]}")
check("loan-readiness has recommendations", len(lr.get("recommendations", [])) > 0)

# 10. market + competitors
st, m = call("GET", f"/business/{biz}/market", tok)
check("market 200 with opportunity score", st == 200 and "score" in m.get("opportunity", {}), f"st={st}")
check("market SWOT present", all(k in m.get("swot", {}) for k in ("strengths", "weaknesses", "opportunities", "threats")))
st, comp = call("POST", f"/business/{biz}/competitors", tok,
                {"name": "Sharma Pickles", "product": "Mango pickle", "price": 75, "location": "Sehore mandi"})
check("add competitor", st == 200 and comp.get("id"), f"st={st} {comp}")
cid = comp.get("id")
st, m2 = call("GET", f"/business/{biz}/market", tok)
check("competitor reflected in market analysis", any(c["name"] == "Sharma Pickles" for c in m2.get("competitors_mentioned", [])))
st, d = call("DELETE", f"/business/{biz}/competitors/{cid}", tok)
check("delete competitor", st == 200, f"st={st}")

# 11. advisor (AI may be unavailable — fallback must be honest, not broken)
st, adv = call("POST", "/advisor/chat", tok, {"message": "How can I increase my profit?", "language": "en"})
check("advisor chat 200 with summary", st == 200 and adv.get("summary"), f"st={st} {str(adv)[:150]}")
check("advisor structured fields", all(k in adv for k in ("recommendations", "risks", "opportunities", "confidence")))
st, convs = call("GET", "/advisor/conversations", tok)
check("conversation persisted", st == 200 and len(convs) >= 1, f"st={st} {str(convs)[:100]}")

# 12. PDF
st, pdf = call("POST", f"/business/{biz}/reports/business-plan", tok, raw=True)
check("PDF 200 application/pdf", st == 200 and pdf[:5] == b"%PDF-", f"st={st} head={pdf[:20]}")
check("PDF non-trivial size", len(pdf) > 3000, str(len(pdf)))

# 13. ownership guard: another fresh user cannot touch this business
st, d2 = call("POST", "/auth/signup", body={"email": f"other{int(time.time())}@test.in",
                                            "password": "Other@1234", "full_name": "Other User"})
tok2 = d2["access_token"]
st, _ = call("GET", f"/business/{biz}/risks", tok2)
check("ownership guard 404 for foreign business", st == 404, f"st={st}")

print(f"\n{CHECKS[0]} checks, {len(FAILS)} failures")
for f in FAILS:
    print("  FAIL:", f)
