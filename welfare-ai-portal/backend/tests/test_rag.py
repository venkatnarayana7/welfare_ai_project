"""Phase 3 tests. Part 1 is pure logic (no database). Part 2 runs against a throwaway PostgreSQL database built
with the real migrations - the embedded runner is available when Docker is offline."""

import os
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import pipeline
from app.ingest.service import DocMeta, SchemeMeta
from app.rag import retrieval
from app.rag.chunker import chunk_document, embedding_text
from app.rag.embedder import HashEmbedder
from app.rag.evaluate import Expect, Question, Report, evidence_matches, load_gold, score_question
from app.rag.retrieval import Hit, fuse, keyword_tsquery
from test_ingest import OFFICIAL, make_pdf

GOLD = Path(__file__).resolve().parents[2] / "data" / "eval" / "retrieval_gold.yaml"


def page(n, text, headings=()):
    return {"page": n, "text": text, "headings": list(headings)}


def hit(title="Doc", text="", page_no=1, rank=None):
    return Hit(chunk_id=uuid.uuid4(), document_id=uuid.uuid4(), title=title, version=None, source_url=None, last_verified=None,
               page=page_no, section=None, text=text, sector=None, scheme_name=None, score=0.0, vector_rank=rank)


# =============================================================== part 1: pure logic


def test_chunks_keep_their_page_and_carry_the_section_across_pages():
    pages = [
        page(1, "Eligibility\n\n" + "Farmer families holding land are eligible for support every year. " * 8, ["Eligibility"]),
        page(2, "More about who can apply and how the money reaches the bank account directly. " * 8),
        page(3, "Benefits\n\n" + "The benefit is paid in three equal instalments. " * 8, ["Benefits"]),
    ]
    chunks = chunk_document(pages)
    assert {c.page for c in chunks} == {1, 2, 3}  # nothing crosses a page
    assert all(c.section == "Eligibility" for c in chunks if c.page in (1, 2))  # heading carried onto page 2
    assert all(c.section == "Benefits" for c in chunks if c.page == 3)


def test_long_pages_are_split_to_a_sane_size():
    body = " ".join(f"Sentence number {i} about the scheme benefits and rules." for i in range(120))
    chunks = chunk_document([page(1, body)])
    assert len(chunks) >= 3 and max(c.words for c in chunks) <= 260


def test_wrapped_headings_are_joined_and_running_headers_dropped():
    heading_lines = "Who is eligible to get\nbenefits under the Scheme?"
    # only the header repeats on every page; the heading is on page 1 and the body text differs per page
    pages = [page(i, f"Department of Agriculture - Official Circular\n" + (f"{heading_lines}\n\n" if i == 1 else "")
                  + f"Landholding farmer family number {i} is eligible when its land records match the state list.",
                  ["Who is eligible to get", "benefits under the Scheme?"] if i == 1 else []) for i in range(1, 7)]
    chunks = chunk_document(pages)
    assert len(chunks) == 6 and all(c.section == "Who is eligible to get benefits under the Scheme?" for c in chunks)
    assert not any("Official Circular" in c.text for c in chunks)  # a header repeated on every page is boilerplate


def test_embedding_text_adds_title_and_section_context():
    assert embedding_text("PM-KISAN FAQ", "Who is eligible?", "All farmers.") == "PM-KISAN FAQ | Who is eligible?\nAll farmers."
    assert embedding_text("PM-KISAN FAQ", None, "All farmers.") == "PM-KISAN FAQ\nAll farmers."


def test_keyword_query_is_or_semantics_and_ignores_non_latin_text():
    assert keyword_tsquery("How much is the PM-KISAN money?") == "how | much | is | the | pm | kisan | money"
    assert keyword_tsquery("రైతులకు పథకాలు") is None


def test_rank_fusion_prefers_chunks_found_by_both_searches():
    def row(h, **kw):
        return SimpleNamespace(**{**h.__dict__, **kw})

    a, b, c = hit("A"), hit("B"), hit("C")
    vector = [row(b, similarity=0.9), row(a, similarity=0.8), row(c, similarity=0.7)]
    keyword = [row(a), row(c)]
    fused = fuse(vector, keyword, top_k=2)
    # A is found by both lists (vector #2 + keyword #1), C by both (#3 + #2), B only by the vector list (#1):
    # 1/62+1/61 > 1/63+1/62 > 1/61, so being found twice beats being first once.
    assert [h.title for h in fused] == ["A", "C"]
    assert fused[0].vector_rank == 2 and fused[0].keyword_rank == 1 and fused[0].vector_similarity == 0.8
    assert fused[1].vector_rank == 3 and fused[1].keyword_rank == 2
    assert [h.title for h in fuse(vector, keyword, top_k=3)][-1] == "B"


def test_hash_embedder_is_deterministic_unit_length_and_lexically_sensible():
    e = HashEmbedder(384)
    v1, v2 = e.embed_query("farmers income support"), e.embed_query("farmers income support")
    assert v1 == v2 and len(v1) == 384 and abs(sum(x * x for x in v1) - 1.0) < 1e-6
    near, far = e.embed_passages(["income support for farmers", "street vendor loans"])
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))  # noqa: E731
    assert dot(v1, near) > dot(v1, far)


def test_metrics_follow_their_definitions():
    expects = [Expect(doc="PM-KISAN", contains=["6000"])]
    q1 = Question("q1", "x", "en", expects)
    q2 = Question("q2", "x", "te", expects)
    right = hit("PM-KISAN FAQ", "benefit of Rs.6000 per year")
    same_doc_wrong_fact = hit("PM-KISAN FAQ", "grievance redressal")
    other = hit("PMAY-G", "houses")
    assert evidence_matches(right, expects) and not evidence_matches(same_doc_wrong_fact, expects)

    r1 = score_question(q1, [other, right, same_doc_wrong_fact, other, other], k=5)
    r2 = score_question(q2, [other, other, other, other, other], k=5)
    assert (r1.first_evidence_rank, r1.doc_relevant) == (2, 2)
    assert (r2.first_evidence_rank, r2.doc_relevant) == (None, 0)
    rep = Report(k=5, results=[r1, r2])
    assert rep.recall == 0.5 and rep.precision == pytest.approx((2 / 5 + 0) / 2) and rep.mrr == pytest.approx(0.25)
    assert rep.by_language() == {"en": (1, 1.0), "te": (1, 0.0)}


def test_gold_set_is_well_formed():
    qs = load_gold(GOLD)
    assert len(qs) >= 30 and len({q.id for q in qs}) == len(qs)
    assert all(q.expects and all(e.doc for e in q.expects) for q in qs)
    assert {q.language for q in qs} == {"en", "te"}


def test_excerpt_is_trimmed_at_a_word_boundary():
    long = "word " * 300
    out = pipeline.make_excerpt(long, limit=50)
    assert out.endswith("…") and len(out) <= 55 and "  " not in out


def test_weak_evidence_guard_drops_dissimilar_and_unknown_passages():
    strong, weak, unknown = hit("A"), hit("B"), hit("C")
    strong.vector_similarity, weak.vector_similarity, unknown.vector_similarity = 0.90, 0.80, None
    assert pipeline.apply_guard([strong, weak, unknown], 0.84) == [strong]
    assert pipeline.apply_guard([strong, weak, unknown], 0.0) == [strong, weak, unknown]  # 0 = guard off


def test_pipeline_answers_with_citations_when_evidence_is_found(monkeypatch):
    fake_db = SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
                              begin_nested=lambda: _NullContext())
    h = hit("PM-KISAN FAQ", "Benefit of Rs.6000 per annum.", page_no=2)
    h.section, h.version, h.source_url = "What are the benefits?", "Portal copy", "https://pmkisan.gov.in/x.pdf"
    monkeypatch.setattr(pipeline, "retrieve_evidence", lambda *a, **k: [h])
    res = pipeline.run_pipeline("how much?", "en", None, db=fake_db, category="Financial Assistance")
    assert res.status == "answered" and res.grounded and res.pipeline == "retrieval"
    c = res.citations[0]
    assert (c.document_title, c.page, c.section) == ("PM-KISAN FAQ", 2, "What are the benefits?")
    assert c.excerpt == "Benefit of Rs.6000 per annum." and c.source_url.startswith("https://pmkisan.gov.in")


def test_pipeline_falls_back_to_the_guard_when_retrieval_breaks_or_finds_nothing(monkeypatch):
    fake_db = SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
                              begin_nested=lambda: _NullContext())

    def boom(*a, **k):
        raise RuntimeError("model not installed")

    monkeypatch.setattr(pipeline, "retrieve_evidence", boom)
    broken = pipeline.run_pipeline("anything", "en", None, db=fake_db)
    monkeypatch.setattr(pipeline, "retrieve_evidence", lambda *a, **k: [])
    empty = pipeline.run_pipeline("anything", "te", None, db=fake_db)
    for r in (broken, empty):
        assert r.status == "no_evidence" and not r.grounded and r.citations == [] and r.pipeline == "stub"


class _NullContext:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


# =============================================================== part 2: real PostgreSQL + pgvector

PG_ADMIN = "postgresql+psycopg://welfare:welfare@127.0.0.1:5432/postgres"


@pytest.fixture(scope="module")
def pg_url():
    from app.embedded import SCRIPT, embedded_database

    if os.getenv("WELFARE_TEST_PGLITE") == "1":
        with embedded_database() as url:
            yield url
        return

    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import OperationalError

    admin = create_engine(PG_ADMIN, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
    name = "welfare_test_" + uuid.uuid4().hex
    try:
        try:
            conn = admin.connect()
        except OperationalError:
            if not (SCRIPT.parent / "node_modules/@electric-sql/pglite").exists():
                pytest.skip("Start Docker or run npm ci --prefix backend/pg-local")
            with embedded_database() as url:
                yield url
            return
        with conn:
            conn.execute(text(f"CREATE DATABASE {name}"))
            try:
                yield PG_ADMIN.rsplit("/", 1)[0] + "/" + name
            finally:
                conn.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    finally:
        admin.dispose()


@pytest.fixture(scope="module")
def pg(pg_url):
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import NullPool

    engine = create_engine(pg_url, poolclass=NullPool)
    with engine.begin() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "migrations"))
    cfg.set_main_option("sqlalchemy.url", pg_url)
    try:
        command.upgrade(cfg, "head")
        yield engine
    finally:
        engine.dispose()


def _doc(db, title, text, sector, verify=True):
    from app.ingest import service

    data = make_pdf([[("1. Rules", 18), (text, 11)]])
    d = service.ingest_bytes(db, data, "x.pdf", DocMeta(title=title, source_url=OFFICIAL, version="v1",
                                                        scheme=SchemeMeta(name=title, sector=sector))).document
    if verify:
        service.verify(db, d.document_id)
    return d


def test_migrations_built_the_search_structures(pg):
    from sqlalchemy import text

    with pg.connect() as c:
        cols = {r[0]: r[1] for r in c.execute(text("select column_name, udt_name from information_schema.columns where table_name='document_chunks'"))}
        idx = {r[0] for r in c.execute(text("select indexname from pg_indexes where tablename='document_chunks'"))}
    assert cols["embedding"] == "vector" and cols["tsv"] == "tsvector"
    assert {"ix_document_chunks_embedding", "ix_document_chunks_tsv"} <= idx


def test_search_returns_only_verified_documents_with_exact_citations(pg):
    from sqlalchemy.orm import Session

    from app.rag.indexer import index_corpus

    u = uuid.uuid4().hex[:6]
    emb = HashEmbedder(384)
    with Session(pg) as db:
        farm = _doc(db, f"Farmer income support guideline {u}", "Eligible farmer families receive income support of Rs 6000 per year in three instalments.", "Financial Assistance")
        pens = _doc(db, f"Old age pension order {u}", "Old age pension of Rs 4000 per month is paid to widows and weavers every month.", "Social Security")
        _doc(db, f"Unverified secret circular {u}", "The zebra quota of Rs 987654 applies to unicorn breeders.", "Housing", verify=False)
        report = index_corpus(db, emb)
        assert report.chunks >= 2 and not any("Unverified" in t for t in report.indexed)

        top = retrieval.search(db, "how much income support do farmer families get per year", emb, top_k=3)
        assert top[0].document_id == farm.document_id and top[0].page == 1 and "6000" in top[0].text
        assert top[0].section == "1. Rules" and top[0].version == "v1" and top[0].source_url == OFFICIAL

        assert retrieval.search(db, "pension for widows", emb, top_k=3)[0].document_id == pens.document_id

        kw = retrieval.search(db, "6000", emb, top_k=3)  # exact figure: the keyword side must find it
        assert kw[0].document_id == farm.document_id and kw[0].keyword_rank == 1

        assert not [h for h in retrieval.search(db, "zebra unicorn breeders quota 987654", emb, top_k=10) if "zebra" in h.text]  # unverified: invisible

        assert all(h.sector == "Social Security" for h in retrieval.search(db, "pension widows income", emb, top_k=5, sector="Social Security"))
        assert retrieval.search(db, "income support", emb, top_k=5, sector="Education") == []


def test_a_superseded_version_disappears_from_search_after_reindex(pg):
    from sqlalchemy.orm import Session

    from app.ingest import service
    from app.rag.indexer import index_corpus

    u = uuid.uuid4().hex[:6]
    title, emb = f"Scholarship guideline {u}", HashEmbedder(384)
    with Session(pg) as db:
        old = _doc(db, title, "The scholarship income ceiling is Rs 250000 per year for old applicants.", "Education")
        index_corpus(db, emb)
        assert any("250000" in h.text for h in retrieval.search(db, "scholarship income ceiling", emb, top_k=5))

        new = service.ingest_bytes(db, make_pdf([[("1. Rules", 18), ("The scholarship income ceiling is Rs 800000 per year after revision.", 11)]]),
                                   "n.pdf", DocMeta(title=title, source_url=OFFICIAL, version="v2", scheme=SchemeMeta(name=title, sector="Education"))).document
        service.verify(db, new.document_id)  # supersedes v1
        db.refresh(old)
        assert old.status == "superseded"
        report = index_corpus(db, emb)
        assert title.lower() in " ".join(report.removed).lower() or old.title in report.removed
        texts = " ".join(h.text for h in retrieval.search(db, "scholarship income ceiling", emb, top_k=10))
        assert "800000" in texts and "250000" not in texts
