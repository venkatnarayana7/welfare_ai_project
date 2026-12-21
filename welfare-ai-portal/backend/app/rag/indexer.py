"""Indexing: verified documents -> chunks -> embeddings -> pgvector (DRD s6.1 offline ingestion, FR-04).

Only `verified` documents are indexed; chunks of anything else (superseded, needs_review...) are removed,
so retrieval can never cite an old edition or an unchecked file (DRD s8 "Source authority")."""

from dataclasses import dataclass, field

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.ingest.service import read_parsed
from app.models import AuditLog, Document, DocumentChunk
from app.rag.chunker import chunk_document, embedding_text
from app.rag.embedder import Embedder

BATCH = 32


@dataclass
class IndexReport:
    indexed: dict[str, int] = field(default_factory=dict)  # title -> chunks written
    skipped: list[str] = field(default_factory=list)  # already indexed
    removed: list[str] = field(default_factory=list)  # no longer verified: chunks dropped
    model: str = ""

    @property
    def chunks(self) -> int:
        return sum(self.indexed.values())


def index_document(db: Session, doc: Document, embedder: Embedder) -> int:
    parsed = read_parsed(doc.document_id)
    if not parsed:
        raise ValueError(f"No parsed text for '{doc.title}' - ingest it first.")
    specs = chunk_document(parsed["pages"], doc.title)
    db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.document_id))
    texts = [embedding_text(doc.title, c.section, c.text) for c in specs]
    vectors: list[list[float]] = []
    for i in range(0, len(texts), BATCH):
        vectors += embedder.embed_passages(texts[i:i + BATCH])
    for spec, vec in zip(specs, vectors):
        db.add(DocumentChunk(document_id=doc.document_id, page=spec.page, section=spec.section, text=spec.text, embedding=vec))
    db.commit()
    return len(specs)


def index_corpus(db: Session, embedder: Embedder, rebuild: bool = False) -> IndexReport:
    report = IndexReport(model=embedder.name)
    counts = dict(db.execute(select(DocumentChunk.document_id, func.count()).group_by(DocumentChunk.document_id)).all())

    for doc in db.scalars(select(Document).where(Document.status == "verified").order_by(Document.title)):
        if counts.get(doc.document_id) and not rebuild:
            report.skipped.append(doc.title)
            continue
        report.indexed[doc.title] = index_document(db, doc, embedder)

    stale = db.scalars(select(Document).where(Document.status != "verified", Document.document_id.in_(
        select(DocumentChunk.document_id).distinct()))).all()
    for doc in stale:
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.document_id))
        report.removed.append(doc.title)

    db.add(AuditLog(action="index.corpus", detail={"model": embedder.name, "documents": len(report.indexed),
                                                  "chunks": report.chunks, "rebuild": rebuild, "removed": len(report.removed)}))
    db.commit()
    return report
