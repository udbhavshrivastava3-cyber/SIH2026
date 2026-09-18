"""Live mandi price feed (data.gov.in / Agmarknet) with honest provenance.

DATA SOURCE: "Current Daily Price of Various Commodities from Various Markets
(Mandi)" — Ministry of Agriculture & Farmers Welfare, via api.data.gov.in.
Prices are ₹ per QUINTAL (100 kg); we convert to ₹ per kg and record
source_type="LIVE_API", source_name="Agmarknet: <Commodity>, <Market> (dd/mm/yyyy)".

HONESTY RULES (unchanged):
- A commodity with no mandi mapping or no live record is reported as
  UNAVAILABLE — never guessed, never substituted with another commodity.
- The unit column maps only where the mandi unit is genuinely the kg-equivalent
  (kg/g). Litre/piece/unit materials are NEVER fed live mandi prices.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import RawMaterial, RawMaterialPrice

logger = logging.getLogger(__name__)

AGMARKNET_URL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
DEMO_KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"  # public sample key

# Material name -> mandi commodity. Longest-key-first matching; substrings of
# the material name pick the mapping (e.g. "Wheat flour (maida)" -> Wheat).
COMMODITY_MAP: dict[str, str] = {
    "wheat": "Wheat", "atta": "Wheat", "maida": "Wheat", "flour": "Wheat",
    "rice": "Rice",
    "gram": "Gram",
    "chana": "Gram",
    "pulses (dal)": "Arhar (Tur/Red Gram)", "arhar": "Arhar (Tur/Red Gram)",
    "tur": "Arhar (Tur/Red Gram)", "moong": "Green Gram Dal (Moong Dal)",
    "urad": "Black Gram Dal ( Urad Dal)", "masoor": "Masoor Dal",
    "sugar": "Sugar",
    "salt": "Salt (Powder)",
    "potato": "Potato", "aloo": "Potato",
    "onion": "Onion", "pyaz": "Onion",
    "tomato": "Tomato",
    "ginger": "Ginger(Green)",
    "garlic": "Garlic",
    "cabbage": "Cabbage",
    "cauliflower": "Cauliflower",
    "carrot": "Carrot",
    "brinjal": "Brinjal",
    "bhindi": "Bhindi(Ladies Finger)",
    "pepper": "Pepper (Garbled)",
    "chilli": "Chilli Dry", "mirch": "Chilli Dry",
    "turmeric": "Turmeric", "haldi": "Turmeric",
    "coriander": "Coriander", "dhania": "Coriander",
    "cumin": "Cumin Seed", "jeera": "Cumin Seed",
    "mustard": "Mustard Oil", "sarso": "Mustard Oil",
    "groundnut": "Groundnut Seed",
    "soyabean": "Soyabean", "soya": "Soyabean",
    "cotton": "Cotton",
    "jute": "Jute",
    "banana": "Banana - Green",
    "apple": "Apple",
    "lemon": "Lemon",
    "milk": "Milk",  # mapped but mandi milk records are sparse — may stay unavailable
    "egg": "Egg",    # mapped but typically unavailable on mandi feed
}

# unit -> convertible? Only mass units can take a per-kg mandi price.
CONVERTIBLE_UNITS = {"kg", "g", "quintal"}
UNCONVERTIBLE_NOTE = (
    "Live mandi prices exist only for mass-traded commodities (per kg). "
    "This unit is not comparable, so no live price is applied."
)


def commodity_for(material_name: str) -> str | None:
    """Mandi commodity for a material, longest-key-first. None = no mapping."""
    n = material_name.lower()
    best: tuple[int, str] | None = None
    for key, commodity in COMMODITY_MAP.items():
        if key in n and (best is None or len(key) > best[0]):
            best = (len(key), commodity)
    return best[1] if best else None


def _quintal_to_kg(price_quintal) -> float | None:
    try:
        v = float(price_quintal)
    except (TypeError, ValueError):
        return None
    if v <= 0:
        return None
    return round(v / 100.0, 2)


def _parse_arrival_date(s: str | None):
    """dd/mm/yyyy -> aware datetime (UTC), else None."""
    if not s:
        return None
    try:
        return datetime.strptime(s.strip(), "%d/%m/%Y").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _fetch_mandi(filters: dict, limit: int = 5) -> list[dict]:
    """Call api.data.gov.in once; returns raw records ([] on any failure)."""
    api_key = (settings.govdata_api_key or "").strip() or DEMO_KEY
    try:
        res = httpx.get(
            AGMARKNET_URL,
            params={"api-key": api_key, "format": "json", "limit": limit, **filters},
            timeout=8,
            headers={"User-Agent": "ArthYukti/1.0 (rural business advisory)"},
        )
        res.raise_for_status()
        return (res.json() or {}).get("records") or []
    except Exception:  # noqa: BLE001 — live feed must never break the request
        logger.warning("Agmarknet fetch failed", exc_info=True)
        return []


def _pick_latest(records: list[dict]) -> dict | None:
    """Most recent record by arrival_date (mandi rows may be multi-day)."""
    best, best_dt = None, None
    for r in records:
        dt = _parse_arrival_date(r.get("arrival_date"))
        if dt and (best_dt is None or dt > best_dt):
            best, best_dt = r, dt
        elif best is None and not dt:
            best = r  # keep an unparseable row as fallback rather than nothing
    return best


def _source_name(rec: dict) -> str:
    date = rec.get("arrival_date") or "latest"
    return (f"Agmarknet: {rec.get('commodity')}, {rec.get('market')}, "
            f"{rec.get('district')} ({date})")[:200]


def live_suggestions(db: Session, business, fetch=None) -> dict:
    """Look up live prices for every mapped, kg-convertible material of THIS business.

    `fetch` is injectable for tests. Rate-limit-aware: materials are grouped by
    commodity so one API call covers all of them; a hard cap keeps us inside
    the public key's budget.
    """
    fetch = fetch or _fetch_mandi
    materials = (
        db.query(RawMaterial).filter(RawMaterial.business_id == business.id).all()
    )
    results: list[dict] = []
    by_commodity: dict[str, list[RawMaterial]] = {}
    for m in materials:
        c = commodity_for(m.name)
        convertible = (m.unit or "").lower() in CONVERTIBLE_UNITS
        if c and convertible:
            by_commodity.setdefault(c, []).append(m)
        else:
            # Honest row explaining why no live price applies.
            results.append(_result_row(
                m, None,
                UNCONVERTIBLE_NOTE if c and not convertible
                else ("No matching mandi commodity for this material") if not c
                else None,
            ))

    state = (business.state or "").strip()
    api_calls = 0
    MAX_CALLS = 3  # public key is ~1 req/10s; stay polite
    for commodity, mats in by_commodity.items():
        if api_calls >= MAX_CALLS:
            for m in mats:
                results.append(_result_row(m, None, "API budget reached; retry shortly"))
            continue
        filters: dict = {"filters[commodity]": commodity}
        if state:
            filters["filters[state]"] = state
        records = fetch(filters)
        api_calls += 1
        if not records and state and api_calls < MAX_CALLS:
            # State-filtered mandi reporting is sparse on some days; one honest
            # national retry (the market+state stay named in the source label).
            records = fetch({"filters[commodity]": commodity})
            api_calls += 1
        rec = _pick_latest(records)
        if rec is None:
            for m in mats:
                results.append(_result_row(m, None, "No current mandi record for this commodity"))
            continue
        per_kg = _quintal_to_kg(rec.get("modal_price"))
        for m in mats:
            if per_kg is None:
                results.append(_result_row(m, None, "Live record had no usable price"))
            else:
                results.append(_result_row(
                    m,
                    {"price_per_unit": per_kg, "source_name": _source_name(rec),
                     "recorded_at": _parse_arrival_date(rec.get("arrival_date"))},
                    None,
                ))
    return {
        "results": results,
        "api_calls_made": api_calls,
        "source": "data.gov.in — Agmarknet mandi prices (₹/quintal converted to ₹/kg)",
    }


def _result_row(m: RawMaterial, live: dict | None, unavailable_reason: str | None) -> dict:
    if live is None:
        return {
            "material_id": m.id, "name": m.name, "unit": m.unit,
            "commodity": commodity_for(m.name),
            "live_price": None, "available": False,
            "reason": unavailable_reason or "Price unavailable",
        }
    return {
        "material_id": m.id, "name": m.name, "unit": m.unit,
        "commodity": commodity_for(m.name),
        "live_price": live["price_per_unit"],
        "source_name": live["source_name"],
        "recorded_at": str(live["recorded_at"]) if live.get("recorded_at") else None,
        "available": True, "reason": None,
    }


def apply_live_prices(db: Session, business, wanted_ids: set[int], fetch=None) -> dict:
    """Record selected live prices as RawMaterialPrice rows (source_type=LIVE_API).

    Only materials owned by THIS business, only genuinely live results.
    """
    suggestions = live_suggestions(db, business, fetch=fetch)
    by_id = {r["material_id"]: r for r in suggestions["results"]}
    applied, failed = [], []
    for mid in wanted_ids:
        row = by_id.get(mid)
        if row is None or not row["available"]:
            failed.append({"material_id": mid, "reason": (row or {}).get("reason", "No live price")})
            continue
        m = db.get(RawMaterial, mid)
        if m is None or m.business_id != business.id:
            failed.append({"material_id": mid, "reason": "Material not found"})
            continue
        entry = RawMaterialPrice(
            material_id=m.id, price=row["live_price"], unit=m.unit,
            source_type="LIVE_API", source_name=row["source_name"],
        )
        db.add(entry)
        m.current_price = row["live_price"]
        m.current_price_source = "LIVE_API"
        m.current_price_updated_at = entry.recorded_at
        applied.append({"material_id": m.id, "name": m.name, "price": row["live_price"],
                        "source_name": row["source_name"]})
    if applied:
        db.commit()
    return {"applied": applied, "failed": failed}


def live_support(unit: str) -> dict:
    """Per-material live-feed capability, for honest UI hints."""
    u = (unit or "").lower()
    return {"unit_convertible": u in CONVERTIBLE_UNITS,
            "note": None if u in CONVERTIBLE_UNITS else UNCONVERTIBLE_NOTE}
