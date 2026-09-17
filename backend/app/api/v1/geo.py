"""Geocoding proxy (Nominatim/OSM) for the market map.

Why a proxy instead of calling Nominatim from the browser:
- Nominatim's usage policy requires an identifying User-Agent; browsers forbid
  setting one on fetch(). Going through our backend lets us send one.
- One shared cache + one rate limit for every user, instead of per-browser.
"""
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_user_business
from app.core.database import get_db
from app.core.rate_limit import GEO_LIMIT, limiter
from app.core.security import get_current_user
from app.models import Business
from app.schemas.business import BusinessOut

router = APIRouter(prefix="/geo", tags=["geo"])

NOMINATIM = "https://nominatim.openstreetmap.org"
HEADERS = {"User-Agent": "ArthYukti/1.0 (SIH26091 rural business advisory)"}

# Simple process-level cache (query -> results). Good enough for a small user
# base; Redis can replace it later without touching the API contract.
_cache: dict[str, tuple[float, object]] = {}
_TTL = 3600  # 1 hour — places don't move
_INDIA_VIEWBOX = "68.0,37.5,97.5,6.5"  # left,top,right,bottom — bias to India


def _cached(key: str):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < _TTL:
        return hit[1]
    return None


def _store(key: str, value) -> None:
    # Keep the cache bounded.
    if len(_cache) > 500:
        oldest = min(_cache, key=lambda k: _cache[k][0])
        _cache.pop(oldest, None)
    _cache[key] = (time.time(), value)


@router.get("/search")
@limiter.limit(GEO_LIMIT)
async def geo_search(
    request: Request,
    q: str = Query(min_length=2, max_length=200),
    limit: int = Query(default=5, ge=1, le=10),
    user=Depends(get_current_user),
):
    """Forward geocoding: place name -> coordinates. Authenticated + rate-limited."""
    del user  # auth only
    cache_key = f"s:{q.lower()}:{limit}"
    hit = _cached(cache_key)
    if hit is not None:
        return {"results": hit}

    try:
        async with httpx.AsyncClient(timeout=8) as client:
            res = await client.get(
                f"{NOMINATIM}/search",
                params={
                    "format": "jsonv2",
                    "q": q,
                    "limit": limit,
                    "addressdetails": 1,
                    "viewbox": _INDIA_VIEWBOX,
                    "bounded": 0,  # bias, don't restrict — users may operate across borders
                },
                headers=HEADERS,
            )
            res.raise_for_status()
            data = res.json()
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Geocoding service unavailable") from None

    out = [
        {
            "label": r.get("display_name", ""),
            "lat": float(r["lat"]),
            "lon": float(r["lon"]),
            "type": r.get("type"),
        }
        for r in data
    ]
    _store(cache_key, out)
    return {"results": out}


@router.get("/reverse")
@limiter.limit(GEO_LIMIT)
async def geo_reverse(
    request: Request,
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    user=Depends(get_current_user),
):
    """Reverse geocoding: coordinates -> place label (for pin labels)."""
    del user
    cache_key = f"r:{round(lat, 4)}:{round(lon, 4)}"
    hit = _cached(cache_key)
    if hit is not None:
        return hit

    try:
        async with httpx.AsyncClient(timeout=8) as client:
            res = await client.get(
                f"{NOMINATIM}/reverse",
                params={"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 14},
                headers=HEADERS,
            )
            res.raise_for_status()
            data = res.json()
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Geocoding service unavailable") from None

    out = {"label": data.get("display_name", ""), "lat": lat, "lon": lon}
    _store(cache_key, out)
    return out


@router.put("/business/{business_id}/location", response_model=BusinessOut)
def set_business_location(
    business_id: int,
    payload: dict,
    business: Business = Depends(get_user_business),
    db: Session = Depends(get_db),
):
    """Persist the business coordinates picked on the market map."""
    lat = payload.get("latitude")
    lon = payload.get("longitude")
    if lat is None or lon is None:
        raise HTTPException(status_code=422, detail="latitude and longitude are required")
    try:
        lat_f, lon_f = float(lat), float(lon)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Invalid coordinates") from None
    if not (-90 <= lat_f <= 90 and -180 <= lon_f <= 180):
        raise HTTPException(status_code=422, detail="Coordinates out of range")

    business.latitude = lat_f
    business.longitude = lon_f
    db.commit()
    db.refresh(business)
    from app.api.v1.business import _business_out
    return _business_out(business)
