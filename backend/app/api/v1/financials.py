from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_user_business
from app.core.database import get_db
from app.core.security import get_current_user
from app.financial.engine import compute_financials, compute_scenarios, compute_cashflow
from app.models import Business, CashFlow, FinancialInput, FinancialProjection, FinancialScenario, User
from app.schemas.financial import CashFlowIn, FinancialInputIn, ScenarioIn
from app.ai.orchestrator import explain_financials

router = APIRouter(prefix="/business/{business_id}/financials", tags=["financials"])


@router.post("/analyze")
def analyze(payload: FinancialInputIn, business=Depends(get_user_business),
            db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Run the deterministic financial engine and persist inputs + projection."""
    data = payload.model_dump()

    # persist latest input
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        fi = FinancialInput(business_id=business.id, **data)
        db.add(fi)
    else:
        for k, v in data.items():
            setattr(fi, k, v)

    result = compute_financials(data)
    db.add(FinancialProjection(business_id=business.id, result=result.to_dict()))
    db.commit()
    return result.to_dict()


@router.get("/latest")
def latest(business=Depends(get_user_business), db: Session = Depends(get_db)):
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    proj = (
        db.query(FinancialProjection)
        .filter(FinancialProjection.business_id == business.id)
        .order_by(FinancialProjection.created_at.desc())
        .first()
    )
    return {
        "input": {c: getattr(fi, c) for c in (
            "initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
            "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold"
        )} if fi else None,
        "projection": proj.result if proj else None,
    }


@router.post("/scenarios")
def scenarios(payload: ScenarioIn, business=Depends(get_user_business),
              db: Session = Depends(get_db)):
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Enter your financial numbers first")
    data = {c: getattr(fi, c) for c in (
        "initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
        "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold"
    )}
    if payload.overrides:
        for k, v in payload.overrides.items():
            if k in data and isinstance(v, (int, float)) and v >= 0:
                data[k] = float(v)
    result = compute_scenarios(data)
    for st in ("CONSERVATIVE", "BASE", "OPTIMISTIC"):
        if st in result:
            db.add(FinancialScenario(
                business_id=business.id, scenario_type=st,
                assumptions=result[st].get("assumptions", {}),
                result=result[st],
            ))
    db.commit()
    return result


@router.post("/cashflow")
def cashflow(payload: CashFlowIn, business=Depends(get_user_business), db: Session = Depends(get_db)):
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Enter your financial numbers first")
    data = {c: getattr(fi, c) for c in (
        "initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
        "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold"
    )}
    result = compute_cashflow(data, payload.months, payload.opening_cash)
    db.add(CashFlow(business_id=business.id, months=payload.months, data=result))
    db.commit()
    return result


@router.post("/explain")
def explain(payload: dict, business=Depends(get_user_business), user: User = Depends(get_current_user)):
    """AI explanation of engine-computed financials. Never recalculates."""
    result = payload.get("result")
    if not result:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Provide the financial result to explain")
    lang = payload.get("language", "en")
    return explain_financials(business, result, language=lang, user_id=user.id)
