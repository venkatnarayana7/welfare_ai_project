"""Conversation history of a signed-in citizen: list, reopen, delete (DRD s12; privacy: the citizen can remove their own history)."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_current_user
from app.models import Conversation, Message, User

router = APIRouter(tags=["conversations"])


class ConversationOut(BaseModel):
    conversation_id: uuid.UUID
    title: str
    language: str
    created_at: datetime
    messages: int


class MessageOut(BaseModel):
    message_id: uuid.UUID
    role: Literal["user", "assistant"]
    text: str
    timestamp: datetime


def _own(db: Session, user: User, conversation_id: uuid.UUID) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(limit: int = 30, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ConversationOut]:
    convs = db.scalars(select(Conversation).where(Conversation.user_id == user.user_id).order_by(Conversation.created_at.desc())
                       .limit(max(1, min(limit, 100)))).all()
    out = []
    for c in convs:
        first = db.scalar(select(Message.text).where(Message.conversation_id == c.conversation_id, Message.role == "user")
                          .order_by(Message.timestamp).limit(1))
        count = db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == c.conversation_id)) or 0
        if count:
            out.append(ConversationOut(conversation_id=c.conversation_id, title=(first or "")[:120], language=c.language,
                                       created_at=c.created_at, messages=count))
    return out


@router.get("/conversations/{conversation_id}", response_model=list[MessageOut])
def read_conversation(conversation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[MessageOut]:
    conv = _own(db, user, conversation_id)
    return [MessageOut(message_id=m.message_id, role=m.role, text=m.text, timestamp=m.timestamp) for m in conv.messages]


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: uuid.UUID, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    conv = _own(db, user, conversation_id)
    db.delete(conv)
    db.commit()
    audit.record(db, request, "conversation.delete", actor_id=user.user_id)
