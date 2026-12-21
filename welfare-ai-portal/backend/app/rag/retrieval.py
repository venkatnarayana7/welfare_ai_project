"""Hybrid retrieval (DRD s3, s6.2, FR-05): semantic vector search + PostgreSQL full-text keyword search,
merged with Reciprocal Rank Fusion, restricted to VERIFIED documents.

Why both: vectors understand meaning and cross-language questions ("రైతులకు పథకాలు" -> English guidelines);
keywords catch exact scheme names, G.O. numbers and amounts ("G.O.Ms.No.43", "6000") that embeddings blur.

Profile fields are NEVER put into the query (DRD s6.2: structured filters, not embedded private data);
only the public filters `sector` and `state` narrow the search.
"""

import math
import re
import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.rag.embedder import Embedder

RRF_K = 60  # standard reciprocal-rank-fusion constant
VECTOR_WEIGHT = 1.0  # relative weight of the two ranked lists in the fusion (tuned on the gold set, see README)
KEYWORD_WEIGHT = 0.7


@dataclass
class Hit:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    title: str
    version: str | None
    source_url: str | None
    last_verified: date | None
    page: int | None
    section: str | None
    text: str
    sector: str | None
    scheme_name: str | None
    score: float  # fused RRF score (higher = better)
    vector_rank: int | None = None
    keyword_rank: int | None = None
    vector_similarity: float | None = None  # cosine similarity of the query to this chunk, if the vector side found it
    keyword_score: float | None = None  # sum of IDF weights of the query words this chunk contains, if the keyword side found it


_COLUMNS = """c.chunk_id, c.document_id, d.title, d.version, d.source_url, d.last_verified, c.page, c.section,
       c.text, s.sector, s.name AS scheme_name"""
_FROM = """FROM document_chunks c
JOIN documents d ON d.document_id = c.document_id
LEFT JOIN schemes s ON s.scheme_id = d.scheme_id"""


def _filters(sector: str | None, state: str | None) -> tuple[str, dict]:
    sql, params = "", {}
    if sector:
        sql += " AND s.sector = :sector"
        params["sector"] = sector
    if state:
        # a state filter keeps that state's schemes AND central schemes (citizens can use both)
        sql += " AND (s.state = :state OR s.state IS NULL)"
        params["state"] = state
    return sql, params


def keyword_tokens(query: str) -> list[str]:
    """Latin-script words and numbers of the query ("PM-KISAN 6000" -> ["pm", "kisan", "6000"]). Telugu words are
    left to the vector side (a Telugu keyword path comes with the multilingual layer, roadmap phase 6)."""
    return list(dict.fromkeys(re.findall(r"[A-Za-z0-9]+", query.lower())))[:24]


def keyword_tsquery(query: str) -> str | None:
    """'what documents do I need for PM-KISAN?' -> 'what | documents | do | i | need | for | pm | kisan'.
    OR-semantics, because a natural question rarely contains every word of the answer. Stop words are
    dropped by PostgreSQL."""
    return " | ".join(keyword_tokens(query)) or None


def idf(n_chunks: int, doc_freq: int) -> float:
    """BM25 inverse document frequency: a word found in few chunks says more than one found in most of them."""
    return math.log(1.0 + (n_chunks - doc_freq + 0.5) / (doc_freq + 0.5))


def fuse(vector_rows: list, keyword_rows: list, top_k: int, vector_weight: float = VECTOR_WEIGHT,
         keyword_weight: float = KEYWORD_WEIGHT) -> list[Hit]:
    """Weighted Reciprocal Rank Fusion over two ranked lists of rows (each row has the _COLUMNS fields)."""
    hits: dict[uuid.UUID, Hit] = {}

    def add(rows: list, which: str, weight: float) -> None:
        for rank, row in enumerate(rows, start=1):
            h = hits.get(row.chunk_id)
            if h is None:
                h = hits[row.chunk_id] = Hit(
                    chunk_id=row.chunk_id, document_id=row.document_id, title=row.title, version=row.version,
                    source_url=row.source_url, last_verified=row.last_verified, page=row.page, section=row.section,
                    text=row.text, sector=row.sector, scheme_name=row.scheme_name, score=0.0)
            h.score += weight / (RRF_K + rank)
            if which == "vector":
                h.vector_rank = rank
                h.vector_similarity = getattr(row, "similarity", None)
            else:
                h.keyword_rank = rank
                h.keyword_score = getattr(row, "kscore", None)

    add(vector_rows, "vector", vector_weight)
    add(keyword_rows, "keyword", keyword_weight)
    return sorted(hits.values(), key=lambda h: -h.score)[:top_k]


_VERIFIED = "FROM document_chunks c JOIN documents d ON d.document_id = c.document_id WHERE d.status = 'verified'"


def _keyword_rows(db: Session, query: str, flt: str, params: dict, n: int) -> list:
    tokens = keyword_tokens(query)
    tsq = " | ".join(tokens)
    if not tokens:
        return []
    total = db.execute(text(f"SELECT count(*) {_VERIFIED}")).scalar() or 1
    df_rows = db.execute(text(
        "SELECT t.tok, (SELECT count(*) " + _VERIFIED + " AND c.tsv @@ to_tsquery('english', t.tok)) AS df "
        "FROM unnest(CAST(:toks AS text[])) AS t(tok)"), {"toks": tokens}).all()
    matchable = [(r.tok, idf(total, r.df)) for r in df_rows if r.df > 0]  # a word in no chunk (or a stop word) adds nothing
    if not matchable:
        return []
    return db.execute(text(
        f"SELECT {_COLUMNS}, "
        "(SELECT coalesce(sum(w.weight), 0) FROM unnest(CAST(:toks AS text[]), CAST(:weights AS float8[])) AS w(tok, weight) "
        " WHERE c.tsv @@ to_tsquery('english', w.tok)) AS kscore, "
        "ts_rank_cd(c.tsv, to_tsquery('english', :tsq)) AS rank "
        f"{_FROM} WHERE d.status = 'verified' AND c.tsv @@ to_tsquery('english', :tsq){flt} "
        "ORDER BY kscore DESC, rank DESC LIMIT :n"),
        {**params, "toks": [t for t, _ in matchable], "weights": [w for _, w in matchable], "tsq": tsq, "n": n}).all()


def search(db: Session, query: str, embedder: Embedder, top_k: int = 5, candidates: int = 30,
           sector: str | None = None, state: str | None = None, vector_weight: float = VECTOR_WEIGHT,
           keyword_weight: float = KEYWORD_WEIGHT) -> list[Hit]:
    qvec = "[" + ",".join(f"{v:.6f}" for v in embedder.embed_query(query)) + "]"
    flt, params = _filters(sector, state)

    vector_rows = db.execute(text(
        f"SELECT {_COLUMNS}, 1 - (c.embedding <=> CAST(:qvec AS vector)) AS similarity {_FROM} "
        f"WHERE d.status = 'verified' AND c.embedding IS NOT NULL{flt} "
        "ORDER BY c.embedding <=> CAST(:qvec AS vector) LIMIT :n"), {**params, "qvec": qvec, "n": candidates}).all()
    keyword_rows = _keyword_rows(db, query, flt, params, candidates)
    return fuse(vector_rows, keyword_rows, top_k, vector_weight, keyword_weight)
