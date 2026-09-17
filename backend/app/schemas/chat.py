from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: int | None = None
    # Language of the reply (BCP-style short codes; advisor falls back to en).
    language: str = Field(default="en", max_length=10)
    # Explicit business context for multi-business users (must be owned by them;
    # ownership is enforced in the router, not here).
    business_id: int | None = None


class ChatOut(BaseModel):
    conversation_id: int
    role: str = "assistant"
    summary: str
    opportunities: list = []
    risks: list = []
    recommendations: list = []
    assumptions: list = []
    confidence: float = 0.5
    sources: list = []
    ai_unavailable: bool = False


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime | None = None
