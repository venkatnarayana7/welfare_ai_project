"""POST /api/v1/chat - the main conversational query (DRD s12, FR-02).

Guests may use it (the home-page search works without login). Messages are saved so
conversation history (PPT objective 4) has something to show once login is wired up.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app import audit
from app.db import get_db
from app.deps import get_optional_user
from app.models import CitizenProfile, Conversation, Message, User
from app.pipeline import AI_NOTICE, DISCLAIMER, detect_language, run_pipeline
from app.ratelimit import rate_limit
from app.schemas import ChatRequest, ChatResponse, ProfileIn

router = APIRouter(tags=["chat"], dependencies=[Depends(rate_limit)])


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, request: Request, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)) -> ChatResponse:
    # A question typed in Telugu script is answered in Telugu even if the page language is English (and the search is translated).
    language = "te" if detect_language(body.message) == "te" else (body.language or "en")

    conv: Conversation | None = None
    if body.conversation_id is not None:
        conv = db.get(Conversation, body.conversation_id)
        if conv is None or (conv.user_id is not None and (user is None or conv.user_id != user.user_id)):
            raise HTTPException(status_code=404, detail="Conversation not found")
    if conv is None:
        conv = Conversation(user_id=user.user_id if user else None, language=language)
        db.add(conv)
        db.flush()

    # Profile: what the request carries wins; otherwise the saved profile of a logged-in user (DRD s6.2:
    # profile fields are structured filters, never embedded into the retrieval query).
    profile = body.profile
    if profile is None and user is not None:
        saved = db.get(CitizenProfile, user.user_id)
        profile = ProfileIn.model_validate(saved, from_attributes=True) if saved else None

    db.add(Message(conversation_id=conv.conversation_id, role="user", text=body.message))
    result = run_pipeline(body.message, language, profile, db=db, category=body.category)
    reply = Message(message_id=uuid.uuid4(), conversation_id=conv.conversation_id, role="assistant", text=result.answer)
    db.add(reply)
    db.commit()

    audit.record(db, request, "chat.query", actor_id=user.user_id if user else None,
                 detail={"language": language, "category": body.category, "status": result.status, "pipeline": result.pipeline,
                         "evidence": [c.document_title for c in result.citations], "answer_step": result.meta})

    return ChatResponse(
        request_id=request.state.request_id,
        conversation_id=conv.conversation_id,
        message_id=reply.message_id,
        language=language,
        answer=result.answer,
        status=result.status,
        grounded=result.grounded,
        recommendations=result.recommendations,
        citations=result.citations,
        clarification_fields=result.clarification_fields,
        disclaimer=DISCLAIMER[language] + (" " + AI_NOTICE[language] if result.pipeline == "rag" else ""),
        pipeline=result.pipeline,
    )
