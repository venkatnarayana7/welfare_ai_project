"""Export what the Kaggle embedding comparison needs (roadmap phase 8): the chunks of the VERIFIED documents and the gold
questions, as two JSON files in `kaggle/`. The comparison itself runs on Kaggle (inference of several embedding models on a
free GPU); nothing is trained or run on this laptop.

    python -m app.rag.export_kaggle
"""

import json
from pathlib import Path

from sqlalchemy import select

from app.db import SessionLocal
from app.ingest.service import read_parsed
from app.models import Document
from app.rag.chunker import chunk_document
from app.rag.evaluate import load_gold

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "kaggle"


def main() -> int:
    OUT.mkdir(exist_ok=True)
    chunks = []
    with SessionLocal() as db:
        for d in db.scalars(select(Document).where(Document.status == "verified").order_by(Document.title)):
            parsed = read_parsed(d.document_id)
            if not parsed:
                continue
            for c in chunk_document(parsed["pages"], d.title):
                chunks.append({"title": d.title, "page": c.page, "section": c.section, "text": c.text})
    gold = [{"id": q.id, "query": q.query, "language": q.language,
             "expect": [{"doc": e.doc, "contains": e.contains} for e in q.expects]}
            for q in load_gold(REPO / "data" / "eval" / "retrieval_gold.yaml")]
    (OUT / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    (OUT / "gold.json").write_text(json.dumps(gold, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(chunks)} chunks from verified documents, {len(gold)} gold questions -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
