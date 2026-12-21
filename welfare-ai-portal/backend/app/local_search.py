"""Guest-only local retrieval over a disposable copy of the project's documented corpus."""
import hashlib
import json
import os
import tempfile
import uuid
from pathlib import Path
from threading import Event, Lock, Thread

from fastapi import FastAPI, HTTPException, Response

from app.schemas import ChatRequest, ChatResponse, Language

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "schemes"
WEIGHTS = "1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477"
app = FastAPI(title="Welfare AI local search")
lock = Lock()  # PGlite serves one connection at a time.


def prepare_sources(db):
    from app.eligibility.rules import load_rules
    from app.eligibility.store import sync_to_db, validate_evidence
    from app.ingest.manifest import load_manifest
    from app.ingest.service import ingest_bytes, is_official_source
    from app.models import Document

    # Restore only the hash-pinned editions listed as verified in the packaged
    # source register. This path never runs in the deployed API.
    pins = json.loads((DATA / "retrieval-sources.json").read_text(encoding="utf-8"))
    restored = set()
    app.state.files = {}
    app.state.digests = pins
    for item in load_manifest(DATA / "manifest.yaml"):
        meta = item.meta
        if meta.title not in pins:
            # Keep the unverified scheme names for the wrong-scheme refusal guard.
            if meta.scheme and not meta.retired:
                from app.ingest.service import _upsert_scheme

                scheme = _upsert_scheme(db, meta.scheme)
                db.add(Document(title=meta.title, scheme_id=scheme.scheme_id, status="uploaded"))
            continue
        pdf = (DATA / "inbox" / item.file).read_bytes()
        if (meta.retired or not is_official_source(meta.source_url)
                or hashlib.sha256(pdf).hexdigest() != pins[meta.title]):
            raise ValueError(f"Source does not match the local snapshot: {item.key}")
        doc = ingest_bytes(db, pdf, item.file, meta).document
        if doc.status != "parsed":
            raise ValueError(f"Parse check failed for {item.key}")
        doc.status = "verified"
        app.state.files[doc.checksum] = DATA / "inbox" / item.file
        restored.add(meta.title)
    if restored != set(pins):
        raise ValueError("The local snapshot is incomplete")
    db.commit()
    schemes = load_rules(DATA / "rules.yaml")
    problems = validate_evidence(db, schemes)
    if problems:
        raise ValueError(problems)
    print(f"Restored {len(restored)} documents", sync_to_db(db, schemes), flush=True)


class CachedPassages:
    """Cache embeddings of public passages only. Queries are never written to disk."""
    name = "intfloat/multilingual-e5-small"

    def __init__(self, model):
        self.model = model
        self.folder = ROOT / "storage" / "passage-cache" / WEIGHTS
        self.folder.mkdir(parents=True, exist_ok=True)

    def embed_passages(self, texts):
        key = hashlib.sha256(json.dumps(texts).encode()).hexdigest()
        path = self.folder / (key + ".json")
        if path.exists():
            vectors = json.loads(path.read_text())
            if len(vectors) == len(texts) and all(len(v) == 384 for v in vectors):
                return vectors
        vectors = self.model.embed_passages(texts)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(vectors))
        temp.replace(path)
        print(f"Embedded {len(texts)} passages", flush=True)
        return vectors


@app.get("/api/v1/sources/{digest}.pdf")
def local_source(digest: str):
    path = app.state.files.get(digest)
    if path is None or not path.is_file():
        raise HTTPException(404, "Document unavailable")
    pdf = path.read_bytes()
    if hashlib.sha256(pdf).hexdigest() != digest:
        raise HTTPException(409, "Document changed since indexing")
    return Response(pdf, media_type="application/pdf", headers={"X-Content-Type-Options": "nosniff"})


@app.get("/api/v1/answer-mode")
def answer_mode():
    return {"mode": "groq" if app.state.groq else "search"}


@app.get("/health")
def health():
    return {"status": "ok", "mode": "local-search", "chunks": app.state.chunks, "groq": app.state.groq}


@app.get("/api/v1/schemes")
def directory(language: Language = "en"):
    from app.api.v1.recommendations import catalog
    from app.db import SessionLocal

    with lock, SessionLocal() as db:
        return catalog(language=language, db=db)


@app.post("/api/v1/chat")
def chat(body: ChatRequest) -> ChatResponse:
    from app.db import SessionLocal
    from app.pipeline import AI_NOTICE, DISCLAIMER, detect_language, run_pipeline

    lang = "te" if detect_language(body.message) == "te" else body.language or "en"
    with lock, SessionLocal() as db:
        result = run_pipeline(body.message, lang, body.profile, db=db, category=body.category)
    for group in [result.citations, *(card.citations for card in result.recommendations)]:
        for citation in group:
            digest = app.state.digests.get(citation.document_title)
            if digest:
                citation.local_pdf = f"/api/v1/sources/{digest}.pdf#page={citation.page or 1}"
    if app.state.groq:
        print("Answer check:", lang, result.pipeline, result.meta.get("model"), result.meta.get("llm_status"),
              result.meta.get("attempts"), result.meta.get("error", ""),
              [problem.split()[0] for problem in result.meta.get("problems", [])], flush=True)
    return ChatResponse(request_id=uuid.uuid4().hex, conversation_id=body.conversation_id or uuid.uuid4(),
                        message_id=uuid.uuid4(), language=lang, answer=result.answer, status=result.status,
                        grounded=result.grounded, pipeline=result.pipeline, recommendations=result.recommendations,
                        citations=result.citations, clarification_fields=result.clarification_fields,
                        disclaimer=DISCLAIMER[lang] + (" " + AI_NOTICE[lang] if result.pipeline == "rag" else ""))


def run(check_sources=False, groq=False, evaluate=False):
    from app.embedded import embedded_database
    import uvicorn

    # Create our own empty, in-memory PG instance. Never accept an existing database URL.
    with embedded_database() as url, tempfile.TemporaryDirectory(prefix="welfare-search-") as tmp:
        if not groq:
            os.environ["GROQ_API_KEY"] = ""
        os.environ.update(DATABASE_URL=url, STORAGE_DIR=tmp, HF_HUB_OFFLINE="1", APP_ENV="development",
                          EMBEDDING_PROVIDER="sentence-transformers", EMBEDDING_MODEL=str(ROOT / "storage/e5"),
                          OMP_NUM_THREADS="4", MKL_NUM_THREADS="4")
        from app.llm.client import get_llm
        from app.db import SessionLocal, engine, init_db
        from app.rag.embedder import get_embedder
        from app.rag.indexer import index_corpus

        try:
            app.state.groq = get_llm() is not None
            if groq and not app.state.groq:
                print("No Groq key configured. Continuing with local search.", flush=True)
            init_db()
            with SessionLocal() as db:
                prepare_sources(db)
                if check_sources:
                    return
                weights = ROOT / "storage/e5/model.safetensors"
                digest = hashlib.sha256()
                with weights.open("rb") as handle:
                    for block in iter(lambda: handle.read(1024 * 1024), b""):
                        digest.update(block)
                if digest.hexdigest() != WEIGHTS:
                    raise ValueError("The E5 model does not match the pinned weights")
                model = get_embedder()
                app.state.chunks = index_corpus(db, CachedPassages(model)).chunks
            print(f"Indexed {app.state.chunks} passages", flush=True)
            if evaluate:
                from app.rag.evaluate import evaluate as measure, format_report, load_gold, validate_labels
                questions = load_gold(ROOT / "data/eval/retrieval_gold.yaml")
                with SessionLocal() as db:
                    problems = validate_labels(db, questions)
                    if problems:
                        raise ValueError(problems)
                    print(format_report(measure(db, model, questions), verbose=False), flush=True)
                return
            from app.ingest.updates import monitor
            stop = Event()
            if groq:
                Thread(target=monitor, args=(ROOT / "storage/local-updates", None, stop), daemon=True).start()
            try:
                uvicorn.run(app, host="127.0.0.1", port=8000)
            finally:
                stop.set()
        finally:
            engine.dispose()


if __name__ == "__main__":
    import sys

    run(check_sources="--check-sources" in sys.argv, groq="--groq" in sys.argv, evaluate="--eval" in sys.argv)

