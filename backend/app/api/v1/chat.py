import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import CHAT_LIMIT, limiter
from app.core.security import get_current_user
from app.models import Business, Conversation, Message, User
from app.schemas.chat import ChatIn, ConversationOut
from app.ai.orchestrator import advisor_chat, advisor_chat_stream
from app.financial.engine import compute_financials
from app.models import FinancialInput
from app.services.scoring import compute_loan_readiness
from app.services.risk_engine import build_risk_assessment, overall_risk_level
from app.financial.engine import compute_cashflow

router = APIRouter(prefix="/advisor", tags=["advisor"])

INPUT_COLS = ("initial_investment", "equipment", "rent", "raw_materials", "labor", "transportation",
              "utilities", "packaging", "marketing", "other_expenses", "selling_price", "units_sold")


def _financials(db: Session, business: Business):
    fi = db.query(FinancialInput).filter(FinancialInput.business_id == business.id).first()
    if fi is None:
        return None
    data = {c: getattr(fi, c) for c in INPUT_COLS}
    return compute_financials(data).to_dict()


def _loan(db: Session, business: Business, fin):
    if not fin:
        return None
    cf = compute_cashflow(fin, 6)
    return compute_loan_readiness(business, fin, cf)


def _resolve_business(db: Session, user: User, business_id: int | None) -> Business | None:
    """Resolve the business for an advisor call: requested (and owned) > first owned."""
    if business_id:
        business = db.get(Business, business_id)
        if business is not None and business.owner_id == user.id:
            return business
    return db.query(Business).filter(Business.owner_id == user.id).order_by(Business.id).first()


@router.post("/chat")
@limiter.limit(CHAT_LIMIT)
def chat(request: Request, payload: ChatIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    business = _resolve_business(db, user, payload.business_id)

    # conversation handling
    if payload.conversation_id:
        conv = db.get(Conversation, payload.conversation_id)
        if conv is None or conv.user_id != user.id:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conv = Conversation(user_id=user.id, business_id=business.id if business else None,
                            title=payload.message[:80])
        db.add(conv)
        db.commit()
        db.refresh(conv)

    history = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at)
        .limit(12)
        .all()
    )
    history_dicts = [{"role": m.role, "content": m.content} for m in history]

    fin = _financials(db, business) if business else None
    loan = _loan(db, business, fin) if business else None

    # persist user message
    db.add(Message(conversation_id=conv.id, role="user", content=payload.message))
    db.commit()

    result = advisor_chat(
        db, business, fin, payload.message,
        history=history_dicts, language=payload.language, user_id=user.id, loan=loan,
    )

    # persist assistant reply (summary as content; full structured payload in sources col)
    db.add(Message(conversation_id=conv.id, role="assistant",
                   content=result.get("summary", ""), sources=result))
    db.commit()

    return {"conversation_id": conv.id, **result}


@router.post("/chat/stream")
@limiter.limit(CHAT_LIMIT)
def chat_stream(request: Request, payload: ChatIn,
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """SSE variant of /chat. Emits: meta (sources) -> delta* (tokens) -> final (persisted reply).

    Falls back to the non-streaming structured answer inside the stream when the
    provider cannot stream, so the frontend contract never changes.
    """
    business = _resolve_business(db, user, payload.business_id)

    if payload.conversation_id:
        conv = db.get(Conversation, payload.conversation_id)
        if conv is None or conv.user_id != user.id:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conv = Conversation(user_id=user.id, business_id=business.id if business else None,
                            title=payload.message[:80])
        db.add(conv)
        db.commit()
        db.refresh(conv)

    fin = _financials(db, business) if business else None
    loan = _loan(db, business, fin) if business else None

    # conversation history for grounding (same as the non-streaming route)
    history_dicts = [
        {"role": m.role, "content": m.content}
        for m in db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at)
        .limit(12)
        .all()
    ]

    # persist user message before streaming
    db.add(Message(conversation_id=conv.id, role="user", content=payload.message))
    db.commit()

    def event_gen():
        final: dict = {}
        try:
            for event in advisor_chat_stream(db, business, fin, payload.message,
                                             language=payload.language, user_id=user.id,
                                             loan=loan, history=history_dicts):
                if event.startswith("event: final"):
                    final = json.loads(event.split("data: ", 1)[1])
                yield event
        finally:
            if final.get("summary"):
                # persist assistant reply exactly like the non-streaming route
                db.add(Message(conversation_id=conv.id, role="assistant",
                               content=final["summary"], sources=final))
                db.commit()

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Conversation-ID": str(conv.id),
        },
    )


@router.get("/conversations", response_model=list[ConversationOut])
def conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Conversation).filter(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc()).all()


@router.get("/conversations/{conversation_id}")
def conversation_detail(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.created_at).all()
    return {
        "id": conv.id,
        "title": conv.title,
        "messages": [
            {"role": m.role, "content": m.content, "sources": m.sources, "created_at": str(m.created_at)}
            for m in msgs
        ],
    }
