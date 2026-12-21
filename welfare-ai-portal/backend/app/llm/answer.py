"""Writing the answer (Arch M12 + M11) and checking it (DRD step 9). One call site for the pipeline:

    outcome = write_answer(question, language, hits, recommendations, needed, client)

status: ok        a validated, cited answer (outcome.text, with [n] markers pointing into outcome.evidence)
        no_answer the model said the evidence does not answer the question
        failed    three attempts did not pass the grounding validator  -> the caller shows the cited passages instead
        error     the model could not be reached                     -> same fallback
"""

import re
import time
from dataclasses import dataclass, field

from app.llm.client import LLMError
from app.llm.prompt import NO_ANSWER, SYSTEM_PROMPT, EvidenceItem, build_user_message, eligibility_context
from app.llm.validate import Validation, validate_answer

MAX_ATTEMPTS = 3  # first try + two rewrites that are told exactly which check failed; the validator itself is never relaxed
MAX_EVIDENCE = 7  # smaller prompts: the free tier allows 8,000 tokens/minute per model
PASSAGE_CHARS = 1800  # retain amounts and conditions near the end of a 240-word chunk


@dataclass
class AnswerOutcome:
    status: str
    text: str | None = None
    evidence: list[EvidenceItem] = field(default_factory=list)
    meta: dict = field(default_factory=dict)


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def build_evidence(hits: list, recommendations: list) -> list[EvidenceItem]:
    """Numbered evidence: the retrieved passages first, then the quotes the eligibility rules rest on (deduplicated)."""
    items: list[EvidenceItem] = []
    for h in hits:
        items.append(EvidenceItem(n=len(items) + 1, title=h.title, page=h.page, section=h.section, text=h.text[:PASSAGE_CHARS],
                                  version=h.version, source_url=h.source_url, last_verified=h.last_verified))
    seen = _collapse(" ".join(i.text for i in items))
    for rec in recommendations[:3]:
        for c in rec.citations:
            quote = (c.excerpt or "").strip()
            if not quote or _collapse(quote) in seen or len(items) >= MAX_EVIDENCE:
                continue
            seen += " " + _collapse(quote)
            items.append(EvidenceItem(n=len(items) + 1, title=c.document_title, page=c.page, text=quote, kind="rule",
                                      source_url=c.source_url, version=c.version, last_verified=c.last_verified))
    return items[:MAX_EVIDENCE]


def _feedback(problems: list[str]) -> str:
    # No NO_ANSWER escape here: it must only mean "the evidence does not answer the question", never "I failed a formatting check"
    # (with the escape the real model gave up on two answerable Telugu questions after one failed check).
    return ("\n\nYour previous answer failed these checks: " + "; ".join(problems[:5]) + ". Rewrite the answer so every factual sentence ends "
            "with a valid evidence number, uses only numbers that appear in that evidence, and follows all the rules.")


def write_answer(question: str, language: str, hits: list, recommendations: list, needed: list[str], client) -> AnswerOutcome:
    evidence = build_evidence(hits, recommendations)
    meta: dict = {"model": getattr(client, "model", None), "evidence": len(evidence), "attempts": 0}
    if not evidence:
        return AnswerOutcome("no_answer", evidence=evidence, meta={**meta, "reason": "no evidence"})

    elig = eligibility_context(recommendations)
    allowed_extra = " ".join(" ".join([e["scheme"], *e["met"], *e["not_met"], *e["to_check"]]) for e in elig)
    allowed_extra += " " + " ".join(e.title for e in evidence)  # a document's own title carries its date ("PIB booklet, Sep 2021")
    # The source edition is shown beside the passage in the prompt and the citation.
    by_number = {e.n: f"{e.text} {e.version or ''}" for e in evidence}
    user = build_user_message(question, language, evidence, elig, needed)
    started = time.perf_counter()
    result: Validation | None = None
    tokens = 0
    first_ok = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        meta["attempts"] = attempt
        try:
            res = client.complete(SYSTEM_PROMPT, user if attempt == 1 else user + _feedback(result.problems), temperature=0.1 if attempt == 1 else 0.0)
        except LLMError as exc:
            meta.update(seconds=round(time.perf_counter() - started, 2), error=str(exc))
            return AnswerOutcome("error", evidence=evidence, meta=meta)
        tokens += res.tokens or 0
        meta["model"] = res.model
        if res.text.strip().upper().startswith(NO_ANSWER):
            meta.update(seconds=round(time.perf_counter() - started, 2), tokens=tokens)
            return AnswerOutcome("no_answer", evidence=evidence, meta=meta)
        result = validate_answer(res.text, by_number, language, allowed_extra=allowed_extra, question=question)
        if attempt == 1:
            first_ok = result.ok
            meta["first_attempt"] = {"ok": result.ok, "numbers": result.numbers, "ungrounded": result.ungrounded_numbers,
                                    "material": result.material, "cited_material": result.cited_material}
        if result.ok:
            break
    meta.update(seconds=round(time.perf_counter() - started, 2), tokens=tokens, coverage=round(result.coverage, 3),
                grounding=round(result.grounding, 3), cited=result.cited, problems=result.problems,
                material=result.material, cited_material=result.cited_material, numbers=result.numbers,
                ungrounded=result.ungrounded_numbers, first_attempt_ok=first_ok)
    if result.ok:
        return AnswerOutcome("ok", text=result.text, evidence=evidence, meta=meta)
    return AnswerOutcome("failed", evidence=evidence, meta=meta)


# --------------------------------------------------------------------------- a scheme the citizen names but we cannot cite

_GENERIC = {"scheme", "schemes", "yojana", "pradhan", "mantri", "national", "programme", "program", "prime", "minister", "ministers",
            "government", "india", "indian", "social", "assistance", "guidelines", "post", "benefit"}


def unverified_scheme_mentioned(db, question: str) -> str | None:
    """If the question names a scheme whose documents are all unverified (so nothing may be cited), return its name.
    Closes the gap found in phase 3: asking about the PM Internship stipend surfaced PM Vishwakarma's unrelated stipend."""
    from sqlalchemy import func, select

    from app.models import Document, Scheme

    rows = db.execute(
        select(Scheme.name, func.count(Document.document_id), func.count(Document.document_id).filter(Document.status == "verified"))
        .join(Document, Document.scheme_id == Scheme.scheme_id, isouter=True).group_by(Scheme.scheme_id, Scheme.name)).all()

    def tokens(name: str) -> set[str]:
        words = {w for w in re.findall(r"[a-z]{5,}", name.casefold()) if w not in _GENERIC}
        return words | {w for w in re.findall(r"\(([a-z\-]{3,})\)", name.casefold())}

    owners: dict[str, int] = {}
    for name, *_ in rows:
        for t in tokens(name):
            owners[t] = owners.get(t, 0) + 1
    q = question.casefold()
    for name, total, verified in rows:
        if total > 0 and verified == 0:
            if any(owners[t] == 1 and re.search(r"\b" + re.escape(t) + r"\b", q) for t in tokens(name)):
                return name
    return None
