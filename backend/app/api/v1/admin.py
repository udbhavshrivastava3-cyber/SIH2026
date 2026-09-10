from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_admin
from app.models import (
    AIUsage, Business, Conversation, GovernmentScheme, KnowledgeDocument, Message, User,
)


def _owner_email(db: Session, owner_id: int) -> str:
    u = db.get(User, owner_id)
    return u.email if u else "?"

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(get_current_admin)])


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    return {
        "users": db.query(func.count(User.id)).scalar() or 0,
        "businesses": db.query(func.count(Business.id)).scalar() or 0,
        "conversations": db.query(func.count(Conversation.id)).scalar() or 0,
        "messages": db.query(func.count(Message.id)).scalar() or 0,
        "schemes": db.query(func.count(GovernmentScheme.id)).scalar() or 0,
        "documents": db.query(func.count(KnowledgeDocument.id)).scalar() or 0,
    }


@router.get("/users")
def users(db: Session = Depends(get_db)):
    return [
        {
            "id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role,
            "is_active": u.is_active, "created_at": str(u.created_at),
            "businesses": db.query(func.count(Business.id)).filter(Business.owner_id == u.id).scalar() or 0,
        }
        for u in db.query(User).order_by(User.id.desc()).limit(100).all()
    ]


@router.get("/businesses")
def businesses(db: Session = Depends(get_db)):
    return [
        {
            "id": b.id, "name": b.name, "stage": b.stage, "state": b.state, "district": b.district,
            "owner_email": _owner_email(db, b.owner_id), "is_demo": b.is_demo,
        }
        for b in db.query(Business).order_by(Business.id.desc()).limit(100).all()
    ]


@router.get("/ai-usage")
def ai_usage(db: Session = Depends(get_db)):
    rows = db.query(AIUsage).order_by(AIUsage.id.desc()).limit(100).all()
    total = db.query(func.count(AIUsage.id)).scalar() or 0
    failures = db.query(func.count(AIUsage.id)).filter(AIUsage.success == False).scalar() or 0  # noqa: E712
    by_purpose = (
        db.query(AIUsage.purpose, func.count(AIUsage.id))
        .group_by(AIUsage.purpose)
        .all()
    )
    return {
        "total_calls": total,
        "failures": failures,
        "by_purpose": [{"purpose": p, "count": c} for p, c in by_purpose],
        "recent": [
            {"id": r.id, "provider": r.provider, "model": r.model, "purpose": r.purpose,
             "success": r.success, "latency_ms": r.latency_ms, "created_at": str(r.created_at)}
            for r in rows
        ],
    }


@router.get("/system-health")
def system_health(db: Session = Depends(get_db)):
    from app.core.config import settings
    from app.ai.providers import get_provider, AIError

    db_ok = True
    try:
        db.query(func.count(User.id)).scalar()
    except Exception:  # noqa: BLE001
        db_ok = False

    provider_status = "not configured"
    try:
        p = get_provider()
        provider_status = f"{p.name} (model: {getattr(p, 'model', '?')})"
    except AIError as e:
        provider_status = f"unavailable: {e}"

    return {
        "database": "ok" if db_ok else "error",
        "llm_provider": provider_status,
        "env": settings.env,
    }
