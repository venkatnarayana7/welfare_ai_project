"""Loopback-only, read-only demonstration of the bundled rule snapshot. No accounts or database."""
import hashlib
import json
import re
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI

from app.eligibility.engine import evaluate_all, rank
from app.eligibility.rules import check_structure, load_rules
from app.eligibility.store import normalize
from app.ingest.extract import parse_document
from app.ingest.manifest import load_manifest
from app.ingest.service import is_official_source
from app.localize import localize_recommendations, te
from app.pipeline import DISCLAIMER, build_recommendations, detect_language, most_needed_fields
from app.schemas import ChatRequest, ChatResponse, Language

DATA = Path(__file__).resolve().parents[2] / "data" / "schemes"
app = FastAPI(title="Welfare AI local rules demo")


@lru_cache(maxsize=1)
def snapshot():
    """Validate every quote on its original PDF page without changing any review status."""
    pins = json.loads((DATA / "demo-sources.json").read_text(encoding="utf-8"))
    sources, pages = {}, {}
    for entry in load_manifest(DATA / "manifest.yaml"):
        meta = entry.meta
        if meta.title not in pins:
            continue
        pdf = (DATA / "inbox" / entry.file).read_bytes()
        if (meta.retired or not is_official_source(meta.source_url)
                or hashlib.sha256(pdf).hexdigest() != pins[meta.title]):
            raise ValueError(f"Source mismatch: {entry.key}")
        parsed = parse_document(pdf, entry.file, meta.language)
        if parsed.status != "parsed":
            raise ValueError(f"Review required: {entry.key}")
        sources[meta.title] = meta
        pages[meta.title] = {page.page: normalize(page.text) for page in parsed.pages}

    schemes = load_rules(DATA / "rules.yaml")
    problems = check_structure(schemes)
    if problems:
        raise ValueError(problems)
    for scheme in schemes:
        scheme.scheme_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "welfare-demo/" + scheme.key))
        for rule in scheme.rules:
            for evidence in rule.evidence:
                matches = [title for title in sources if evidence.document.casefold() in title.casefold()]
                if len(matches) != 1 or normalize(evidence.quote) not in pages[matches[0]].get(evidence.page, ""):
                    raise ValueError(f"Missing source for {scheme.key}/{rule.key}")
                evidence.document_title = matches[0]
                evidence.document_id = pins[matches[0]]
    return schemes, sources


@app.get("/api/v1/answer-mode")
def answer_mode():
    return {"mode": "rules"}


@app.get("/health")
def health():
    return {"status": "ok", "mode": "local-rules", "schemes": len(snapshot()[0])}


@app.get("/api/v1/schemes")
def directory(language: Language = "en"):
    return [{"name": s.name, "sector": s.sector, "summary": te(s.summary) if language == "te" else s.summary}
            for s in snapshot()[0]]


ALIASES = {
    "pm-kisan": ["pmkisan", "పీఎం కిసాన్", "పిఎం కిసాన్"],
    "pm-svanidhi": ["svanidhi", "street vendor", "street vendors", "వీధి వ్యాపార"],
    "pm-jay": ["ayushman bharat", "ayushman", "ఆయుష్మాన్"],
    "igwps": ["ignwps"], "pmay-u2": ["pmay u", "pmay urban"],
    "vb-g-ram-g": ["vb g ram g", "guaranteed wage employment"],
    "pm-vishwakarma": ["vishwakarma", "విశ్వకర్మ"],
}


def matches_scheme(scheme, question):
    names = [scheme.name, scheme.name.split(" (")[0], scheme.key, *ALIASES.get(scheme.key, [])]
    for name in names:
        term = re.escape(name.casefold().replace("-", " "))
        if re.search(r"(?<![a-z0-9])" + term + r"(?![a-z0-9])", question):
            return True
    return False


@app.post("/api/v1/chat")
def chat(body: ChatRequest) -> ChatResponse:
    language = "te" if detect_language(body.message) == "te" else body.language or "en"
    question = " ".join(body.message.casefold().replace("-", " ").split())
    schemes, sources = snapshot()
    pool = [s for s in schemes if not body.category or s.sector == body.category]
    named = [s for s in pool if matches_scheme(s, question)]
    discovery = re.search(r"\b(?:which schemes|what schemes|schemes for|welfare schemes|am i eligible)\b|పథకాలు", question)
    if re.search(r"passport|internship|పాస్‌పోర్ట్|ఇంటర్న్", question):
        named, discovery = [], False
    profile = body.profile.model_dump() if body.profile else {}
    results = rank(evaluate_all(named or (pool if discovery else []), profile))
    if not named:
        results = [r for r in results if r.state != "not_eligible"]
    cards = build_recommendations(results, language)
    for card in cards:
        for citation in card.citations:
            meta = sources[citation.document_title]
            citation.source_url, citation.version = meta.source_url, meta.version
    if cards:
        answer = ("స్థానిక డెమోలో పథకాల వివరాలు, అర్హత నిబంధనలు మాత్రమే అందుబాటులో ఉన్నాయి. తాజా సమాచారం కోసం అధికారిక పత్రాలను చూడండి."
                  if language == "te" else "Local demo · These cards show scheme summaries and eligibility checks only. Check the linked sources for current requirements and application steps.")
    else:
        answer = ("ఈ ప్రశ్నకు స్థానిక డెమోలో ఆధారం లేదు. పథకం పేరు ఎంచుకోండి."
                  if language == "te" else "I can’t verify this question in the local demo. Choose a scheme from Browse schemes or ask “Which schemes can I get?”")
    return ChatResponse(request_id=uuid.uuid4().hex, conversation_id=body.conversation_id or uuid.uuid4(),
                        message_id=uuid.uuid4(), language=language, answer=answer, grounded=bool(cards),
                        status="answered" if cards else "no_evidence", pipeline="retrieval" if cards else "stub",
                        recommendations=localize_recommendations(cards, language),
                        clarification_fields=most_needed_fields(results) if cards else [], disclaimer=DISCLAIMER[language])


if __name__ == "__main__":
    import uvicorn

    snapshot()
    uvicorn.run(app, host="127.0.0.1", port=8000)

