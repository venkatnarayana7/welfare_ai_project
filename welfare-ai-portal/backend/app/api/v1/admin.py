"""Admin API (DRD s12): upload a source document, trigger/retry ingestion, see source + version status.
Administrator role only (DRD s8 RBAC). Serves FR-03, FR-13 and the admin console of roadmap phase 7."""

import json
import uuid
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db import get_db
from app.deps import require_admin
from app.ingest import service
from app.ingest.service import DocMeta, SchemeMeta
from app.models import Document, Scheme, User

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class DocumentOut(BaseModel):
    document_id: uuid.UUID
    title: str
    publisher: str | None
    source_url: str | None
    official_source: bool
    version: str | None
    language: str
    status: str
    checksum: str | None
    last_verified: date | None
    scheme_name: str | None
    sector: str | None
    pages: int | None
    chars: int | None
    notes: list[str]
    created_at: datetime


class IngestOut(BaseModel):
    outcome: Literal["created", "duplicate"]
    notes: list[str]
    document: DocumentOut


def _out(db: Session, d: Document) -> DocumentOut:
    parsed = service.read_parsed(d.document_id) or {}
    scheme = db.get(Scheme, d.scheme_id) if d.scheme_id else None
    return DocumentOut(
        document_id=d.document_id, title=d.title, publisher=d.publisher, source_url=d.source_url,
        official_source=service.is_official_source(d.source_url), version=d.version, language=d.language, status=d.status,
        checksum=d.checksum, last_verified=d.last_verified, scheme_name=scheme.name if scheme else None,
        sector=scheme.sector if scheme else None, pages=parsed.get("metrics", {}).get("pages"),
        chars=parsed.get("metrics", {}).get("chars"), notes=parsed.get("notes", []), created_at=d.created_at,
    )


@router.post("/documents", response_model=IngestOut, status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(..., min_length=3, max_length=400),
    publisher: str | None = Form(None, max_length=200),
    source_url: str | None = Form(None, max_length=1000),
    version: str | None = Form(None, max_length=200),
    language: Literal["en", "te"] = Form("en"),
    scheme_name: str | None = Form(None, max_length=300),
    ministry: str | None = Form(None, max_length=200),
    state: str | None = Form(None, max_length=100),
    level: Literal["central", "state"] | None = Form(None),
    sector: str | None = Form(None, max_length=50),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> IngestOut:
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"File is larger than {get_settings().max_upload_mb} MB")
    if not data:
        raise HTTPException(status_code=422, detail="The file is empty")
    scheme = SchemeMeta(name=scheme_name, ministry=ministry, state=state, level=level, sector=sector) if scheme_name else None
    meta = DocMeta(title=title, publisher=publisher, source_url=source_url, version=version, language=language, scheme=scheme)
    res = service.ingest_bytes(db, data, file.filename or "upload.bin", meta, actor_id=admin.user_id, request_id=request.state.request_id)
    return IngestOut(outcome=res.outcome, notes=res.notes, document=_out(db, res.document))


@router.post("/ingestion/{document_id}", response_model=IngestOut)
def retry_ingestion(document_id: uuid.UUID, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> IngestOut:
    try:
        res = service.reingest(db, document_id, actor_id=admin.user_id, request_id=request.state.request_id)
    except LookupError:
        raise HTTPException(status_code=404, detail="Document not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return IngestOut(outcome=res.outcome, notes=res.notes, document=_out(db, res.document))


@router.post("/documents/{document_id}/verify", response_model=DocumentOut)
def verify_document(document_id: uuid.UUID, request: Request, force: bool = False,
                    admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> DocumentOut:
    try:
        doc, _ = service.verify(db, document_id, actor_id=admin.user_id, request_id=request.state.request_id, force=force)
    except LookupError:
        raise HTTPException(status_code=404, detail="Document not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    if get_settings().app_env == "production":
        from app.ingest.maintenance import refresh
        refresh.set()
    return _out(db, doc)


@router.get("/sources", response_model=list[DocumentOut])
def list_sources(status: str | None = None, db: Session = Depends(get_db)) -> list[DocumentOut]:
    """Source/version status for the admin audit (FR-13)."""
    q = select(Document).order_by(Document.title, Document.created_at.desc())
    if status:
        q = q.where(Document.status == status)
    return [_out(db, d) for d in db.scalars(q)]


@router.get("/updates")
def update_report():
    folder = service.storage_root() / "updates"
    def read(name):
        path = folder / name
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return {"monitor": read("report.json"), "index": read("index.json")}


@router.get("/documents/{document_id}/preview")
def preview(document_id: uuid.UUID, db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    parsed = service.read_parsed(document_id) if doc else None
    if not parsed:
        raise HTTPException(status_code=404, detail="No parsed text available")
    return {"pages": [{"page": p["page"], "text": p["text"]} for p in parsed["pages"]]}
