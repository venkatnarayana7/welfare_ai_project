"""The chat pipeline boundary.

Phase 3 state: RETRIEVAL ONLY. The question is searched in the verified official documents (hybrid vector +
keyword search); the citizen gets the most relevant passages with exact citations. There is no written
answer yet - that is the LLM + grounding validator of roadmap phase 5 - so the intro says so plainly.

When nothing relevant is found (or retrieval is unavailable) the grounding guard applies (DRD s6.2 / s10):
say it cannot verify, never invent. Roadmap phases 4-6 add eligibility, the LLM answer and translation
without changing `run_pipeline`'s signature or the API response shape.
"""

import logging
import re
from dataclasses import dataclass, field
from itertools import zip_longest

from sqlalchemy.orm import Session

from app.config import get_settings
from app.ingest.manifest import SECTORS
from app.llm.answer import unverified_scheme_mentioned, write_answer
from app.llm.client import get_llm
from app.llm.translate import to_english
from app.localize import localize_recommendations
from app.schemas import PROFILE_FIELDS, Citation, ProfileIn, SchemeRecommendation

log = logging.getLogger("welfare.pipeline")

DISCLAIMER = {
    "en": "This is a decision-support tool, not an official eligibility decision. Always verify with the official scheme source before applying.",
    "te": "ఇది నిర్ణయ సహాయక సాధనం మాత్రమే, అధికారిక అర్హత నిర్ణయం కాదు. దరఖాస్తు చేసే ముందు అధికారిక పథక మూలంలో ధృవీకరించుకోండి.",
}

NO_EVIDENCE_ANSWER = {
    "en": (
        "I can't verify an answer to this from official sources yet. I could not find a relevant passage in the "
        "verified official documents, so I won't guess. Please check the official scheme website or your nearest "
        "Common Service Centre."
    ),
    "te": (
        "అధికారిక మూలాల నుండి దీనికి సమాధానాన్ని నేను ఇంకా ధృవీకరించలేను. ధృవీకరించిన అధికారిక పత్రాలలో సంబంధిత భాగం "
        "కనిపించలేదు, కాబట్టి ఊహించి చెప్పను. దయచేసి అధికారిక పథక వెబ్‌సైట్ లేదా మీ సమీప కామన్ సర్వీస్ సెంటర్‌ను సంప్రదించండి."
    ),
}

EVIDENCE_ANSWER = {
    "en": (
        "These passages from official documents look most relevant to your question. This is not a written answer "
        "yet - please read the sources below and check the official site before you apply."
    ),
    "te": (
        "మీ ప్రశ్నకు అధికారిక పత్రాలలోని ఈ భాగాలు అత్యంత సంబంధితంగా కనిపిస్తున్నాయి. ఇది ఇంకా వ్రాతపూర్వక సమాధానం కాదు — "
        "దయచేసి కింది మూలాలను చదివి, దరఖాస్తు చేసే ముందు అధికారిక సైట్‌లో సరిచూసుకోండి."
    ),
}

RECOMMENDATION_ANSWER = {
    "en": (
        "Based on the verified official documents, these schemes may fit your question and your details. For each one you "
        "can see what was checked, what you still need to confirm yourself, and the exact source. This is decision support, "
        "not an official decision."
    ),
    "te": (
        "ధృవీకరించిన అధికారిక పత్రాల ఆధారంగా, ఈ పథకాలు మీ ప్రశ్నకు మరియు మీ వివరాలకు సరిపోవచ్చు. ప్రతి పథకానికి ఏమి పరిశీలించామో, "
        "మీరు ఇంకా ఏమి నిర్ధారించుకోవాలో, మరియు ఖచ్చితమైన మూలం చూడవచ్చు. ఇది నిర్ణయ సహాయం మాత్రమే, అధికారిక నిర్ణయం కాదు."
    ),
}
NEXT_STEP = {
    "en": "Check the official source below and confirm the points marked 'please check' before you apply.",
    "te": "దిగువ అధికారిక మూలాన్ని చూసి, దరఖాస్తు చేసే ముందు 'దయచేసి సరిచూడండి' అని గుర్తించిన అంశాలను నిర్ధారించుకోండి.",
}

UNVERIFIED_SCHEME_ANSWER = {
    "en": "I don't have a verified official document about {name} yet, so I can't answer questions about it without guessing. Please check the official source for this scheme.",
    "te": "{name} గురించి ధృవీకరించిన అధికారిక పత్రం నా వద్ద ఇంకా లేదు, కాబట్టి ఊహించకుండా దాని గురించి సమాధానం చెప్పలేను. ఈ పథకం యొక్క అధికారిక మూలాన్ని చూడండి.",
}
AI_NOTICE = {
    "en": "An AI model on Groq wrote this answer using your question, source passages and eligibility results. The portal sends the question as typed, not your name or contact details from an account.",
    "te": "మీ ప్రశ్న, మూల పత్రాలు, అర్హత ఫలితాల ఆధారంగా Groq AI ఈ సమాధానాన్ని రూపొందించింది. మీరు టైప్ చేసిన ప్రశ్న యథాతథంగా పంపబడుతుంది. ఖాతాలోని పేరు, సంప్రదింపు వివరాలు పంపబడవు.",
}

TOP_K = 5
EXCERPT_CHARS = 450
MAX_RECOMMENDATIONS = 5

# Placeholder for module M2 (intent recognition, roadmap phase 6): a question that asks WHICH schemes the citizen can
# get ("what schemes for a farmer?", "am I eligible?") is answered over ALL schemes, not only those the search touched.
DISCOVERY = re.compile(
    r"\b(which|what)\b.{0,40}\bschemes?\b|\bschemes?\s+(for|that|i can|can i)\b|\bam i eligible\b|\bcan i (get|apply)\b|"
    r"\bwhat (can|benefits? can) i get\b|\beligible for\b|పథకాలు|అర్హ", re.I)


@dataclass
class PipelineResult:
    answer: str
    status: str  # answered | clarification | no_evidence
    grounded: bool
    recommendations: list[SchemeRecommendation] = field(default_factory=list)
    citations: list[Citation] = field(default_factory=list)
    clarification_fields: list[str] = field(default_factory=list)
    pipeline: str = "stub"
    meta: dict = field(default_factory=dict)  # what the answer step did (model, attempts, checks) - goes to the audit log


def detect_language(text: str) -> str:
    """Placeholder for module M1. Telugu script (U+0C00-0C7F) => 'te', otherwise 'en'.
    Replaced by real detection in roadmap phase 6."""
    return "te" if any("ఀ" <= ch <= "౿" for ch in text) else "en"


def missing_profile_fields(profile: ProfileIn | None) -> list[str]:
    data = profile.model_dump() if profile else {}
    return [f for f in PROFILE_FIELDS if data.get(f) in (None, "")]


def make_excerpt(text: str, limit: int = EXCERPT_CHARS) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + " …"


def apply_guard(hits: list, min_similarity: float) -> list:
    """Weak-evidence guard: drop passages whose semantic similarity to the question is below the threshold.
    A passage the vector search did not return at all (similarity unknown) counts as weak."""
    if min_similarity <= 0:
        return hits
    return [h for h in hits if (h.vector_similarity or 0.0) >= min_similarity]


def prioritize_amounts(hits: list, query: str, k: int) -> list:
    """Keep monetary evidence from the leading scheme when a rewrite would crowd it out."""
    if hits and re.search(r"how much|money|amount|stipend|ఎంత|రూ\.", query, re.I):
        lead = getattr(hits[0], "scheme_name", None)
        if lead:
            def payment(hit):
                return hit.scheme_name == lead and bool(re.search(r"(?:\bRs\.?|₹|\bINR)\s*\d", hit.text, re.I))
            hits = sorted(hits, key=payment, reverse=True)
    return hits[:k]


def retrieve_evidence(db: Session, message: str, category: str | None, k: int = TOP_K, english_query: str | None = None):
    """Search the verified documents. Returns a list of retrieval Hits (possibly empty).
    english_query: the English translation of a Telugu question (phase 6). It is tried first, with the English threshold;
    if it finds nothing the original question is searched as before."""
    from app.rag.embedder import get_embedder
    from app.rag.retrieval import search

    settings = get_settings()
    sector = category if category in SECTORS else None  # the home-page category selector = the six sectors
    if english_query:
        rewritten = apply_guard(search(db, english_query, get_embedder(), top_k=k, sector=sector), settings.retrieval_min_similarity_en)
        if detect_language(message) == "te":
            if rewritten:
                return prioritize_amounts(rewritten, message, k)
        else:
            # English: the rewrite finds passages worded the way the documents are ("benefit of Rs.6000 per year" for "how much does it pay"),
            # the original question keeps what the rewrite might lose. Interleave the two lists, best first, without repeats.
            original = apply_guard(search(db, message, get_embedder(), top_k=k, sector=sector), settings.retrieval_min_similarity_en)
            merged, seen = [], set()
            for pair in zip_longest(rewritten, original):
                for h in pair:
                    if h is not None and (h.title, h.page, h.text[:80]) not in seen:
                        seen.add((h.title, h.page, h.text[:80]))
                        merged.append(h)
            return prioritize_amounts(merged, message, k)
    # the threshold follows the language the citizen TYPED (embedding scores are on a different scale per language)
    min_sim = settings.retrieval_min_similarity_te if detect_language(message) == "te" else settings.retrieval_min_similarity_en
    return prioritize_amounts(apply_guard(search(db, message, get_embedder(), top_k=k, sector=sector), min_sim), message, k)


def scheme_relevance(hits: list, schemes: list) -> dict[str, float]:
    """0..1 relevance of each scheme to the question: how well its source documents matched in the search."""
    rel: dict[str, float] = {}
    for sc in schemes:
        best = 0.0
        for h in hits:
            if any(t.casefold() in h.title.casefold() for t in sc.source_titles):
                sim = h.vector_similarity if h.vector_similarity is not None else 0.8  # keyword-only hit: moderately relevant
                best = max(best, min(1.0, max(0.0, (sim - 0.75) / 0.20)))
        if best > 0:
            rel[sc.key] = best
    return rel


def most_needed_fields(results: list, limit: int = 3) -> list[str]:
    """The profile fields that block the most schemes right now - what to ask the citizen for (FR-12)."""
    counts: dict[str, int] = {}
    for r in results:
        if r.state == "insufficient_information":
            for f in r.missing_fields:
                counts[f] = counts.get(f, 0) + 1
    return [f for f, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def recommend(db: Session, message: str, hits: list, profile: ProfileIn | None, language: str,
              discovery: bool | None = None) -> tuple[list[SchemeRecommendation], list[str]]:
    """Eligibility matching + ranking (Arch M9/M10) over the schemes the question touches (or all of them for a
    "which schemes can I get" question). Returns (the shortlist the citizen sees, the profile fields to ask for)."""
    from app.eligibility.engine import evaluate_all, rank
    from app.eligibility.store import load_from_db

    schemes = load_from_db(db)
    if not schemes:
        return [], []
    discovery = bool(DISCOVERY.search(message)) if discovery is None else discovery
    relevance = scheme_relevance(hits, schemes)
    pool = schemes if discovery else [sc for sc in schemes if sc.key in relevance]
    if not pool:
        return [], []
    results = rank(evaluate_all(pool, profile.model_dump() if profile else {}),
                   # a discovery question matches no particular passage, so passage similarity must not reorder the profile-based ranking
                   {k: (0.5 if discovery else relevance.get(k, 0.3)) for k in (s.key for s in pool)})
    asked = most_needed_fields(results)
    if discovery:  # a discovery list is a shortlist of what may work, not of what cannot
        results = [r for r in results if r.state != "not_eligible"]
    return build_recommendations(results, language), asked


def build_recommendations(results: list, language: str, limit: int = MAX_RECOMMENDATIONS) -> list[SchemeRecommendation]:
    """Turn ranked engine results into the API shape. Shared by the chat and GET /recommendations."""
    out: list[SchemeRecommendation] = []
    for r in results[:limit]:
        seen: set[tuple] = set()
        cites: list[Citation] = []
        for e in r.evidence:
            key = (e.document_id, e.page, e.quote)
            if key in seen:
                continue
            seen.add(key)
            cites.append(Citation(document_title=e.document_title or e.document, page=e.page or None, excerpt=e.quote,
                                  source_url=e.source_url, version=e.version))
        out.append(SchemeRecommendation(
            scheme_id=r.scheme.scheme_id, scheme_name=r.scheme.name, summary=r.scheme.summary or None,
            eligibility_state=r.state, reasons=r.unmet + r.met, missing_fields=r.missing_fields, to_verify=r.to_verify,
            citations=cites[:4], next_step=NEXT_STEP[language]))
    return out


def internship_pilot_query(message: str) -> bool:
    """The March 2025 PIB snapshot supports historical pilot questions only."""
    return bool(re.search(r"\b(?:2025|round (?:two|2)|second round|pilot)\b|రెండో విడత|పైలట్", message, re.I)) and not re.search(
        r"\b(?:current|today|now|latest|2026)\b|ప్రస్తుతం|తాజా", message, re.I)


def run_pipeline(message: str, language: str, profile: ProfileIn | None, db: Session | None = None,
                 category: str | None = None) -> PipelineResult:
    missing = missing_profile_fields(profile)
    postgres = db is not None and db.get_bind().dialect.name == "postgresql"  # vector search needs PostgreSQL + pgvector
    discovery = postgres and bool(DISCOVERY.search(message))
    pilot = internship_pilot_query(message)
    if postgres and not pilot and re.search(r"\b(?:internship|pmis)\b|ఇంటర్న్", message, re.I):
        text = ("I only have historical PM Internship pilot information. I cannot verify the current rules or stipend."
                if language == "en" else "పీఎం ఇంటర్న్‌షిప్ పైలట్ పథకం పాత సమాచారం మాత్రమే ఉంది. ప్రస్తుత నిబంధనలు లేదా స్టైపెండ్‌ను ధృవీకరించలేను.")
        return PipelineResult(answer=text, status="no_evidence", grounded=False, meta={"refused": "historical pilot only"})
    if postgres:
        try:
            with db.begin_nested():
                unverified = unverified_scheme_mentioned(db, message)
        except Exception:  # noqa: BLE001
            unverified = None
        if unverified:  # never answer about a scheme we cannot cite (phase-3 finding: the PM Internship / Vishwakarma mix-up)
            return PipelineResult(answer=UNVERIFIED_SCHEME_ANSWER[language].format(name=unverified), status="no_evidence", grounded=False,
                                  clarification_fields=missing, meta={"refused": "unverified scheme", "scheme": unverified})
    hits = []
    english_query = None
    if postgres:
        llm_for_search = get_llm()
        if llm_for_search is not None:  # search with an English query worded like the documents (question text only is sent)
            english_query = to_english(message, llm_for_search)
    if postgres:
        try:
            with db.begin_nested():  # a failed search must not poison the surrounding transaction
                hits = retrieve_evidence(db, message, category, english_query=english_query)
                if not pilot:
                    hits = [h for h in hits if "Empowering Youth, Enabling Careers" not in h.title]
        except Exception:  # noqa: BLE001 - e.g. model not installed in this environment: degrade to the guard
            log.warning("retrieval unavailable, falling back to the no-evidence guard", exc_info=True)
            hits = []

    # "Which schemes can I get?" is about the citizen's profile, not about matching a passage, so it must not depend
    # on the passage search finding something (a generic question resembles no single passage).
    if not hits and not discovery:
        return PipelineResult(answer=NO_EVIDENCE_ANSWER[language], status="no_evidence", grounded=False,
                              clarification_fields=missing)

    citations = [
        Citation(document_title=h.title, version=h.version, page=h.page, section=h.section, excerpt=make_excerpt(h.text),
                 source_url=h.source_url, last_verified=h.last_verified)
        for h in hits
    ]
    recommendations: list[SchemeRecommendation] = []
    asked: list[str] = []
    try:
        with db.begin_nested():
            recommendations, asked = recommend(db, message, hits, profile, language, discovery=discovery)
    except Exception:  # noqa: BLE001 - the passages alone are still a safe, grounded answer
        log.warning("eligibility step failed; showing the passages only", exc_info=True)
    meta: dict = {"search_query": english_query} if english_query else {}
    llm = get_llm()
    if llm is not None and (hits or recommendations):
        outcome = write_answer(message, language, hits, recommendations, asked or [], llm)
        meta = meta | outcome.meta | {"llm_status": outcome.status}
        if outcome.status == "ok":
            numbered = [Citation(document_title=e.title, version=e.version, page=e.page, section=e.section, excerpt=e.text,
                                 source_url=e.source_url, last_verified=e.last_verified) for e in outcome.evidence]
            return PipelineResult(answer=outcome.text, status="answered", grounded=True, recommendations=localize_recommendations(recommendations, language),
                                  citations=numbered, clarification_fields=asked if recommendations else missing, pipeline="rag", meta=meta)
        if outcome.status == "no_answer" and (not recommendations or not discovery):
            # The writer judged the evidence irrelevant to a SPECIFIC question: refuse, and do not dress loosely related schemes up as
            # an answer (found with "how do I apply for a passport?"). Only a "which schemes can I get?" question keeps its shortlist.
            return PipelineResult(answer=NO_EVIDENCE_ANSWER[language], status="no_evidence", grounded=False, clarification_fields=missing, meta=meta)
        # failed / error (or a discovery question the writer declined): fall through to the safe cited passages / shortlist below

    if recommendations:  # `asked` = only the details that actually block schemes (FR-12), not every empty field
        return PipelineResult(answer=RECOMMENDATION_ANSWER[language], status="answered", grounded=True,
                              recommendations=localize_recommendations(recommendations, language), citations=citations, clarification_fields=asked, pipeline="retrieval", meta=meta)
    if not hits:
        return PipelineResult(answer=NO_EVIDENCE_ANSWER[language], status="no_evidence", grounded=False, clarification_fields=missing)
    return PipelineResult(answer=EVIDENCE_ANSWER[language], status="answered", grounded=True, citations=citations,
                          clarification_fields=missing, pipeline="retrieval", meta=meta)
