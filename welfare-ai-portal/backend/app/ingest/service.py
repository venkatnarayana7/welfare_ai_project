"""Document registration, parsing and versioning (DRD s6.1, FR-03/04/13).

Lifecycle of a Document.status
    uploaded      file stored, not parsed yet
    parsed        text extracted and quality checks passed
    needs_review  extracted, but quality checks failed (scanned / garbled) - a person must look
    failed        file unreadable (corrupt, encrypted, wrong type)
    verified      a person confirmed it matches the official source  <- only these feed retrieval (phase 3)
    superseded    replaced by a newer verified version (kept for audit, never cited as current)

Versioning rules
    * same checksum already stored          -> duplicate, nothing new is created
    * same title, different checksum        -> a NEW Document row (the old row is kept)
    * the new version becomes active only when it is verified; verifying it supersedes the older
      verified versions of the same title (DRD s14: "version documents ... retirement workflow")
"""

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.ingest.extract import ParseError, parse_document, sniff_kind
from app.models import AuditLog, Document, Scheme

OFFICIAL_SUFFIXES = (".gov.in", ".nic.in", ".gov", ".ac.in", ".edu.in")
EXTENSIONS = {"pdf": "pdf", "html": "html", "text": "txt"}


@dataclass
class SchemeMeta:
    name: str
    ministry: str | None = None
    state: str | None = None
    level: str | None = None  # central | state
    sector: str | None = None  # one of the six sectors (Paper s1.1)


@dataclass
class DocMeta:
    title: str
    publisher: str | None = None
    source_url: str | None = None
    version: str | None = None
    language: str = "en"
    scheme: SchemeMeta | None = None
    retired: bool = False  # manifest says this is an old version that must never be cited as current


@dataclass
class IngestResult:
    document: Document
    outcome: str  # "created" | "duplicate"
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- storage


def storage_root() -> Path:
    root = Path(get_settings().storage_dir).resolve()
    (root / "originals").mkdir(parents=True, exist_ok=True)
    (root / "parsed").mkdir(parents=True, exist_ok=True)
    return root


def parsed_path(document_id: uuid.UUID) -> Path:
    return storage_root() / "parsed" / f"{document_id}.json"


def read_parsed(document_id: uuid.UUID) -> dict | None:
    p = parsed_path(document_id)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_official_source(url: str | None) -> bool:
    if not url:
        return False
    host = (urlparse(url).hostname or "").lower()
    return host.endswith(OFFICIAL_SUFFIXES) or host in {"gov.in", "nic.in"}


# --------------------------------------------------------------------------- audit


def _audit(db: Session, action: str, actor_id: uuid.UUID | None, request_id: str | None, detail: dict) -> None:
    db.add(AuditLog(actor_id=actor_id, action=action, request_id=request_id, detail=detail))


# --------------------------------------------------------------------------- schemes


def _upsert_scheme(db: Session, meta: SchemeMeta) -> Scheme:
    q = select(Scheme).where(func.lower(Scheme.name) == meta.name.lower())
    if meta.state:
        q = q.where(Scheme.state == meta.state)
    scheme = db.scalars(q).first()
    if scheme is None:
        scheme = Scheme(name=meta.name, ministry=meta.ministry, state=meta.state, level=meta.level, sector=meta.sector)
        db.add(scheme)
        db.flush()
    return scheme


# --------------------------------------------------------------------------- ingest


def _write_parsed(doc: Document, parsed) -> None:
    payload = {
        "document_id": str(doc.document_id),
        "title": doc.title,
        "version": doc.version,
        "checksum": doc.checksum,
        "language": doc.language,
        "status": parsed.status,
        "notes": parsed.notes,
        "metrics": parsed.metrics,
        "pages": [{"page": p.page, "text": p.text, "headings": p.headings, "ocr": p.ocr} for p in parsed.pages],
    }
    parsed_path(doc.document_id).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _parse_into(db: Session, doc: Document, data: bytes, filename: str, actor_id, request_id) -> list[str]:
    """Parse the stored original, write the parsed JSON and set doc.status. Returns notes."""
    try:
        parsed = parse_document(data, filename, doc.language)
    except ParseError as exc:
        doc.status = "failed"
        _audit(db, "ingest.failed", actor_id, request_id, {"document_id": str(doc.document_id), "error": str(exc)})
        return [str(exc)]
    _write_parsed(doc, parsed)
    doc.status = parsed.status
    _audit(db, f"ingest.{parsed.status}", actor_id, request_id,
           {"document_id": str(doc.document_id), "pages": parsed.metrics["pages"], "chars": parsed.metrics["chars"], "notes": parsed.notes})
    return parsed.notes


def ingest_bytes(db: Session, data: bytes, filename: str, meta: DocMeta, actor_id: uuid.UUID | None = None,
                 request_id: str | None = None) -> IngestResult:
    """Register one source file. Idempotent: the same bytes are never stored twice."""
    checksum = sha256(data)
    existing = db.scalars(select(Document).where(Document.checksum == checksum)).first()
    if existing is not None:
        return IngestResult(existing, "duplicate", [f"Identical file already stored as '{existing.title}' ({existing.status})."])

    try:
        kind = sniff_kind(data, filename)
    except ParseError as exc:
        # Unsupported type: record the attempt as a failed document so it shows up in the admin audit (FR-13).
        kind = None
        unsupported = str(exc)

    ext = EXTENSIONS.get(kind or "", "bin")
    rel = f"originals/{checksum}.{ext}"
    (storage_root() / rel).write_bytes(data)

    scheme = _upsert_scheme(db, meta.scheme) if meta.scheme else None
    doc = Document(
        title=meta.title, publisher=meta.publisher, source_url=meta.source_url, version=meta.version, checksum=checksum,
        language=meta.language, scheme_id=scheme.scheme_id if scheme else None, status="uploaded", storage_path=rel,
    )
    db.add(doc)
    db.flush()

    notes: list[str] = []
    if kind is None:
        doc.status = "failed"
        notes.append(unsupported)
        _audit(db, "ingest.failed", actor_id, request_id, {"document_id": str(doc.document_id), "error": unsupported})
    else:
        notes += _parse_into(db, doc, data, filename, actor_id, request_id)

    if not is_official_source(meta.source_url):
        notes.append("Source URL is missing or not on an official government domain - it cannot be verified until it is.")

    if meta.retired and doc.status != "failed":
        doc.status = "superseded"
        notes.append("Marked as an old version (superseded); it will not be cited as current.")

    _audit(db, "document.registered", actor_id, request_id,
           {"document_id": str(doc.document_id), "title": doc.title, "version": doc.version, "status": doc.status})
    db.commit()
    return IngestResult(doc, "created", notes)


def reingest(db: Session, document_id: uuid.UUID, actor_id: uuid.UUID | None = None, request_id: str | None = None) -> IngestResult:
    """Run parsing again on the stored original (FR-13 'trigger/retry ingestion')."""
    doc = db.get(Document, document_id)
    if doc is None:
        raise LookupError("Document not found")
    if doc.status in {"verified", "superseded"}:
        raise ValueError(f"A {doc.status} document cannot be re-parsed; upload a new version instead.")
    if not doc.storage_path:
        raise ValueError("No stored original for this document")
    data = (storage_root() / doc.storage_path).read_bytes()
    notes = _parse_into(db, doc, data, doc.storage_path, actor_id, request_id)
    db.commit()
    return IngestResult(doc, "created", notes)


# --------------------------------------------------------------------------- verification


def verify(db: Session, document_id: uuid.UUID, verified_on: date | None = None, actor_id: uuid.UUID | None = None,
           request_id: str | None = None, force: bool = False) -> tuple[Document, list[uuid.UUID]]:
    """A person confirms the document matches the official source. Supersedes older verified versions of
    the same title. Returns (document, ids of the versions it superseded)."""
    doc = db.get(Document, document_id)
    if doc is None:
        raise LookupError("Document not found")
    if doc.status not in {"parsed", "needs_review"}:
        raise ValueError(f"Only parsed or needs_review documents can be verified (this one is '{doc.status}').")
    if doc.status == "needs_review" and not force:
        raise ValueError("This document failed the parse-quality check; fix or review it, then verify with force.")
    if not is_official_source(doc.source_url):
        raise ValueError("Only documents from an official government source URL can be verified.")

    doc.status = "verified"
    doc.last_verified = verified_on or date.today()
    older = db.scalars(select(Document).where(
        func.lower(Document.title) == doc.title.lower(), Document.status == "verified", Document.document_id != doc.document_id)).all()
    for o in older:
        o.status = "superseded"
    _audit(db, "document.verified", actor_id, request_id,
           {"document_id": str(doc.document_id), "superseded": [str(o.document_id) for o in older]})
    db.commit()
    return doc, [o.document_id for o in older]
