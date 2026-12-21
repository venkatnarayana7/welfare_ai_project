"""Retrieval evaluation against a labelled question set (DRD s9: Recall@K >= 0.85, Precision@K >= 0.75).

A gold question says which document should answer it and, optionally, a string the evidence must contain:

    - id: kisan-amount
      query: How much money do farmers get per year under PM-KISAN?
      language: en
      expect:
        - doc: PM-KISAN              # substring of the document title
          contains: ["6000", "6,000"]  # any one of these must appear in the retrieved chunk

Definitions (so the numbers are not ambiguous):
  Recall@K     share of questions with >= 1 EVIDENCE-relevant chunk in the top K
               (right document AND the chunk contains the expected fact)
  Precision@K  average share of the top K chunks that come from a RELEVANT DOCUMENT (right scheme/document)
  MRR          mean of 1 / rank of the first evidence-relevant chunk (0 if none)
"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingest.service import read_parsed
from app.models import Document
from app.rag.chunker import chunk_document

from app.rag.embedder import Embedder
from app.rag.retrieval import Hit, search


@dataclass
class Expect:
    doc: str
    contains: list[str] = field(default_factory=list)


@dataclass
class Question:
    id: str
    query: str
    language: str
    expects: list[Expect]
    sector: str | None = None


@dataclass
class QuestionResult:
    question: Question
    hits: list[Hit]
    first_evidence_rank: int | None  # 1-based rank of the first evidence-relevant chunk, None if absent in top K
    doc_relevant: int  # how many of the top K come from a relevant document


@dataclass
class Report:
    k: int
    results: list[QuestionResult]

    def _rate(self, pick) -> float:
        rows = [r for r in self.results if pick(r)]
        return len(rows) / len(self.results) if self.results else 0.0

    @property
    def recall(self) -> float:
        return self._rate(lambda r: r.first_evidence_rank is not None)

    @property
    def precision(self) -> float:
        return sum(r.doc_relevant / self.k for r in self.results) / len(self.results) if self.results else 0.0

    @property
    def mrr(self) -> float:
        return sum(1 / r.first_evidence_rank for r in self.results if r.first_evidence_rank) / len(self.results) if self.results else 0.0

    def by_language(self) -> dict[str, tuple[int, float]]:
        out: dict[str, tuple[int, float]] = {}
        for lang in sorted({r.question.language for r in self.results}):
            rows = [r for r in self.results if r.question.language == lang]
            out[lang] = (len(rows), sum(1 for r in rows if r.first_evidence_rank) / len(rows))
        return out


def load_gold(path: Path) -> list[Question]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out, seen = [], set()
    for q in raw.get("questions", []):
        if q["id"] in seen:
            raise ValueError(f"Duplicate question id: {q['id']}")
        seen.add(q["id"])
        expects = [Expect(doc=e["doc"], contains=list(e.get("contains", []))) for e in q["expect"]]
        out.append(Question(id=q["id"], query=q["query"], language=q.get("language", "en"), expects=expects, sector=q.get("sector")))
    return out


def validate_labels(db: Session, questions: list[Question]) -> list[str]:
    """Check each gold label against the real chunked text of the verified documents (no search involved).
    A label that points at a missing document or an absent fact is a labelling error, not a retrieval failure."""
    texts: dict[str, list[str]] = {}
    for d in db.scalars(select(Document).where(Document.status == "verified")):
        parsed = read_parsed(d.document_id)
        if parsed:
            texts[d.title] = [c.text for c in chunk_document(parsed["pages"], d.title)]
    problems: list[str] = []
    for q in questions:
        for e in q.expects:
            matching = [t for title, t in texts.items() if e.doc.lower() in title.lower()]
            if not matching:
                problems.append(f"{q.id}: no verified document has '{e.doc}' in its title")
            elif e.contains and not any(s.lower() in c.lower() for chunks in matching for c in chunks for s in e.contains):
                problems.append(f"{q.id}: none of {e.contains} appears in any chunk of '{e.doc}' documents")
    return problems


def doc_matches(hit: Hit, expects: list[Expect]) -> bool:
    return any(e.doc.lower() in hit.title.lower() for e in expects)


def evidence_matches(hit: Hit, expects: list[Expect]) -> bool:
    for e in expects:
        if e.doc.lower() in hit.title.lower() and (not e.contains or any(s.lower() in hit.text.lower() for s in e.contains)):
            return True
    return False


def score_question(q: Question, hits: list[Hit], k: int) -> QuestionResult:
    top = hits[:k]
    first = next((i for i, h in enumerate(top, start=1) if evidence_matches(h, q.expects)), None)
    return QuestionResult(q, top, first, sum(1 for h in top if doc_matches(h, q.expects)))


def evaluate(db: Session, embedder: Embedder, questions: list[Question], k: int = 5, candidates: int = 30, **search_options) -> Report:
    return Report(k=k, results=[score_question(q, search(db, q.query, embedder, top_k=k, candidates=candidates, **search_options), k)
                                for q in questions])


def format_report(rep: Report, verbose: bool = True) -> str:
    lines = []
    if verbose:
        for r in rep.results:
            mark = f"rank {r.first_evidence_rank}" if r.first_evidence_rank else "MISS"
            lines.append(f"[{mark:7}] {r.question.id:34} docs {r.doc_relevant}/{rep.k}  {r.question.query[:70]}")
            if not r.first_evidence_rank and r.hits:
                lines.append(f"            top hit: {r.hits[0].title[:50]} p{r.hits[0].page} | {(r.hits[0].section or '')[:50]}")
        lines.append("")
    lines.append(f"Questions: {len(rep.results)}   K = {rep.k}")
    lines.append(f"Recall@{rep.k}    {rep.recall:.3f}   (target >= 0.85)  {'PASS' if rep.recall >= 0.85 else 'below target'}")
    lines.append(f"Precision@{rep.k} {rep.precision:.3f}   (target >= 0.75)  {'PASS' if rep.precision >= 0.75 else 'below target'}")
    lines.append(f"MRR          {rep.mrr:.3f}")
    for lang, (n, rec) in rep.by_language().items():
        lines.append(f"  language {lang}: {n} questions, recall@{rep.k} {rec:.3f}")
    return "\n".join(lines)
