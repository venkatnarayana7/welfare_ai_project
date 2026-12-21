"""Audit trail (DRD s8 'Auditability', Arch M15). Stores who did what under which request id,
never raw message text or personal profile values."""

import uuid

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog


def record(db: Session, request: Request, action: str, actor_id: uuid.UUID | None = None, detail: dict | None = None) -> None:
    """Add + commit one audit row for the current HTTP request."""
    db.add(AuditLog(actor_id=actor_id, action=action, request_id=getattr(request.state, "request_id", None), detail=detail))
    db.commit()
