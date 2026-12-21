"""Checking rules against the verified documents, and moving them between rules.yaml and the database.

validate_evidence is the guarantee that a rule cannot be invented: its quote must appear, word for word, on the stated
page of a VERIFIED document (DRD s8 "Source authority", s6.1 "retain source chunks as authority").
"""

import re
import uuid
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.eligibility.rules import Evidence, Rule, SchemeRules, check_structure
from app.ingest.service import SchemeMeta, _upsert_scheme, read_parsed
from app.models import Document, EligibilityRule, Scheme

_PUNCT = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "−": "-", "‐": "-", " ": " "})


def normalize(text: str) -> str:
    """Whitespace-, quote- and dash-insensitive form used to compare a quote with a parsed page."""
    return re.sub(r"\s+", " ", text.translate(_PUNCT)).strip().casefold()


def _verified_documents(db: Session) -> list[Document]:
    return list(db.scalars(select(Document).where(Document.status == "verified")))


def resolve_document(docs: list[Document], fragment: str) -> tuple[Document | None, str | None]:
    hits = [d for d in docs if fragment.casefold() in d.title.casefold()]
    if not hits:
        return None, f"no VERIFIED document has '{fragment}' in its title"
    if len(hits) > 1:
        return None, f"'{fragment}' matches {len(hits)} verified documents; make it more specific"
    return hits[0], None


def validate_evidence(db: Session, schemes: list[SchemeRules]) -> list[str]:
    """Problems found in the rules: structure, plus every quote checked against its document page."""
    problems = check_structure(schemes)
    docs = _verified_documents(db)
    pages: dict[uuid.UUID, dict[int, str]] = {}
    for s in schemes:
        for t in s.source_titles:
            _, err = resolve_document(docs, t)
            if err:
                problems.append(f"{s.key}: source_titles: {err}")
        for r in s.rules:
            for e in r.evidence:
                doc, err = resolve_document(docs, e.document)
                if err:
                    problems.append(f"{s.key}/{r.key}: {err}")
                    continue
                if doc.document_id not in pages:
                    parsed = read_parsed(doc.document_id) or {"pages": []}
                    pages[doc.document_id] = {p["page"]: normalize(p["text"]) for p in parsed["pages"]}
                text = pages[doc.document_id].get(e.page)
                if text is None:
                    problems.append(f"{s.key}/{r.key}: '{doc.title[:40]}' has no page {e.page}")
                elif normalize(e.quote) not in text:
                    problems.append(f"{s.key}/{r.key}: quote not found on page {e.page} of '{doc.title[:40]}': \"{e.quote[:70]}\"")
                else:
                    e.document_id, e.document_title = str(doc.document_id), doc.title
    return problems


def sync_to_db(db: Session, schemes: list[SchemeRules]) -> dict[str, int]:
    """Write validated rules to the database (schemes + eligibility_rules). Call validate_evidence first."""
    docs = {str(d.document_id): d for d in _verified_documents(db)}
    counts = {"schemes": 0, "rules": 0}
    for s in schemes:
        scheme = _upsert_scheme(db, SchemeMeta(name=s.name, state=s.state, level=s.level, sector=s.sector))
        scheme.level, scheme.sector, scheme.state, scheme.status = s.level, s.sector, s.state, "active"
        scheme.summary, scheme.source_titles = s.summary, s.source_titles
        verified_dates = [docs[e.document_id].last_verified for r in s.rules for e in r.evidence
                          if e.document_id in docs and docs[e.document_id].last_verified]
        scheme.last_verified = max(verified_dates) if verified_dates else date.today()
        db.flush()

        keep = {r.key for r in s.rules}
        db.execute(delete(EligibilityRule).where(EligibilityRule.scheme_id == scheme.scheme_id, EligibilityRule.rule_key.notin_(keep)))
        existing = {r.rule_key: r for r in db.scalars(select(EligibilityRule).where(EligibilityRule.scheme_id == scheme.scheme_id))}
        for i, r in enumerate(s.rules):
            row = existing.get(r.key) or EligibilityRule(scheme_id=scheme.scheme_id, rule_key=r.key)
            row.kind, row.description, row.sort = r.kind, r.description, i
            row.attribute, row.operator, row.value = r.attribute or "none", r.operator or "none", r.value
            row.evidence = [{"document_id": e.document_id, "document": e.document_title, "page": e.page, "quote": e.quote} for e in r.evidence]
            db.add(row)
            counts["rules"] += 1
        counts["schemes"] += 1
    db.commit()
    return counts


def load_from_db(db: Session) -> list[SchemeRules]:
    """Only return complete rule sets still backed by verified editions."""
    verified = {str(d.document_id): d for d in _verified_documents(db)}
    out: list[SchemeRules] = []
    for sc in db.scalars(select(Scheme).where(Scheme.status == "active").order_by(Scheme.name)):
        rows = list(db.scalars(select(EligibilityRule).where(EligibilityRule.scheme_id == sc.scheme_id).order_by(EligibilityRule.sort)))
        # Dropping just one stale exclusion could incorrectly improve someone's outcome.
        if not rows or any(
            not row.evidence or any(e.get("document_id") not in verified for e in row.evidence)
            for row in rows
        ):
            continue
        rules = [Rule(key=r.rule_key or str(r.rule_id), kind=r.kind, description=r.description or "",
                      attribute=None if r.attribute == "none" else r.attribute, operator=None if r.operator == "none" else r.operator,
                      value=r.value, evidence=[Evidence(document=e.get("document") or "", page=e.get("page") or 0, quote=e.get("quote") or "",
                                                         document_id=e.get("document_id"), document_title=e.get("document"),
                                                         source_url=verified[e["document_id"]].source_url,
                                                         version=verified[e["document_id"]].version)
                                               for e in (r.evidence or [])]) for r in rows]
        out.append(SchemeRules(key=sc.name, name=sc.name, sector=sc.sector or "", level=sc.level or "central", summary=sc.summary or "",
                               state=sc.state, source_titles=list(sc.source_titles or []), rules=rules, scheme_id=str(sc.scheme_id)))
    return out
