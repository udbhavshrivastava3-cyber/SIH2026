"""Government scheme matching.

Rules:
- Schemes live in the DB with official source URLs and last-verified dates.
- Matching is deterministic on state/category/stage/investment.
- Wording is always non-promissory: "Potentially applicable", "May be eligible".
- Unverifiable schemes are marked needs_verification=True.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import GovernmentScheme, Business, Competitor  # noqa: F401
from sqlalchemy import or_


def match_schemes(
    db: Session,
    business: Business,
    limit: int = 8,
) -> list[dict]:
    schemes = db.query(GovernmentScheme).filter(GovernmentScheme.is_active == True).all()  # noqa: E712

    results = []
    for s in schemes:
        score = 0.0
        reasons: list[str] = []

        states = s.applicable_states  # None = all India
        if states:
            if business.state and business.state.strip().lower() in [x.lower() for x in states]:
                score += 25
                reasons.append(f"Available in your state ({business.state})")
            else:
                continue  # state-specific scheme, not for this user
        else:
            score += 15
            reasons.append("Central sector scheme — available across India")

        cats = s.applicable_categories
        if cats:
            if business.category and business.category.name.lower() in [x.lower() for x in cats]:
                score += 25
                reasons.append(f"Fits your business category ({business.category.name})")
            else:
                score -= 20  # penalize but do not hide — user may pivot
        else:
            score += 10
            reasons.append("Open to all business categories")

        stages = s.applicable_stages
        if stages:
            if (business.stage or "").upper() in [x.upper() for x in stages]:
                supports_stage = True
            else:
                supports_stage = False
            if supports_stage:
                score += 15
                reasons.append(f"Supports your stage ({business.stage})")
            else:
                score -= 10
        else:
            score += 8

        inv = float(business.investment_available or 0)
        if s.min_investment is not None and inv < float(s.min_investment):
            score -= 15
            reasons.append("Your stated investment is below the typical range — verify current limits")
        if s.max_investment is not None and inv > float(s.max_investment):
            score -= 15
            reasons.append("Your stated investment may exceed the scheme limit — verify current limits")

        fr = float(business.funding_requirement or 0)
        if fr > 0:
            score += 5
            reasons.append("You stated a funding requirement")

        if s.needs_verification:
            score -= 5

        results.append({
            "scheme": s,
            "match_score": round(max(0.0, score), 1),
            "reasons": reasons,
        })

    results.sort(key=lambda x: x["match_score"], reverse=True)

    out = []
    for r in results[:limit]:
        s = r["scheme"]
        out.append({
            "id": s.id,
            "name": s.name,
            "authority": s.authority,
            "purpose": s.purpose,
            "eligibility": s.eligibility,
            "benefits": s.benefits,
            "funding_type": s.funding_type,
            "required_documents": s.required_documents or [],
            "application_process": s.application_process,
            "official_source": s.official_source,
            "last_verified_date": s.last_verified_date.isoformat() if s.last_verified_date else None,
            "needs_verification": s.needs_verification,
            "match_score": r["match_score"],
            "match_reasons": r["reasons"],
            "disclaimer": (
                "Potentially applicable — verify current eligibility on the official source before applying. "
                "This is not a promise of approval."
            ),
        })
    return out
