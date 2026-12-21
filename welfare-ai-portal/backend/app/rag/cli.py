"""Retrieval command line (run from backend/ with the virtual environment active, stack running):

    python -m app.rag.cli index [--rebuild]     chunk + embed every VERIFIED document into pgvector
    python -m app.rag.cli stats                 chunks per document
    python -m app.rag.cli search "question" [-k 5] [--sector Healthcare]
    python -m app.rag.cli eval [-k 5] [--gold path]    Recall@K / Precision@K on the gold question set
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy import func, select

from app.db import SessionLocal, init_db
from app.models import Document, DocumentChunk
from app.rag.embedder import get_embedder
from app.rag.evaluate import evaluate, format_report, load_gold, validate_labels
from app.rag.indexer import index_corpus
from app.rag.retrieval import search

REPO = Path(__file__).resolve().parents[3]
DEFAULT_GOLD = REPO / "data" / "eval" / "retrieval_gold.yaml"


def cmd_index(args) -> int:
    init_db()
    emb = get_embedder()
    print(f"embedding model: {emb.name} ({emb.dim}-d)")
    with SessionLocal() as db:
        rep = index_corpus(db, emb, rebuild=args.rebuild)
    for title, n in rep.indexed.items():
        print(f"indexed  {n:4} chunks  {title}")
    for title in rep.skipped:
        print(f"skipped  (already indexed)  {title}")
    for title in rep.removed:
        print(f"removed  chunks of no-longer-verified  {title}")
    print(f"total chunks written: {rep.chunks}")
    return 0


def cmd_stats(args) -> int:
    with SessionLocal() as db:
        rows = db.execute(select(Document.title, Document.status, func.count(DocumentChunk.chunk_id))
                          .join(DocumentChunk, isouter=True).group_by(Document.title, Document.status).order_by(Document.title)).all()
        for title, status, n in rows:
            print(f"{n:4} chunks  {status:12} {title}")
    return 0


def cmd_search(args) -> int:
    emb = get_embedder()
    with SessionLocal() as db:
        for i, h in enumerate(search(db, args.query, emb, top_k=args.k, sector=args.sector), start=1):
            sim = f"{h.vector_similarity:.2f}" if h.vector_similarity is not None else " -- "
            print(f"{i}. score={h.score:.4f} sim={sim} vec#{h.vector_rank or '-'} kw#{h.keyword_rank or '-'}  [{h.title[:55]}] p{h.page} | {(h.section or '')[:60]}")
            print(f"   {' '.join(h.text.split())[:230]}")
    return 0


def cmd_eval(args) -> int:
    emb = get_embedder()
    questions = load_gold(Path(args.gold))
    with SessionLocal() as db:
        problems = validate_labels(db, questions)
        if problems:
            print("LABEL PROBLEMS (fix the gold set before trusting any score):")
            for p in problems:
                print("  -", p)
            return 2
        print(f"labels OK: all {len(questions)} questions point at facts that exist in the verified documents\n")
        print(format_report(evaluate(db, emb, questions, k=args.k), verbose=not args.summary))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.rag.cli", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("index"); i.add_argument("--rebuild", action="store_true"); i.set_defaults(fn=cmd_index)
    sub.add_parser("stats").set_defaults(fn=cmd_stats)
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("-k", type=int, default=5); s.add_argument("--sector"); s.set_defaults(fn=cmd_search)
    e = sub.add_parser("eval"); e.add_argument("-k", type=int, default=5); e.add_argument("--gold", default=str(DEFAULT_GOLD)); e.add_argument("--summary", action="store_true"); e.set_defaults(fn=cmd_eval)
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
