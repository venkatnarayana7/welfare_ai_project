"""Single-process production maintenance. Only reviewed editions enter search."""
import json
import logging
from threading import Event

from app.db import SessionLocal
from app.eligibility.rules import load_rules
from app.eligibility.store import sync_to_db, validate_evidence
from app.ingest.manifest import load_manifest
from app.ingest.service import ingest_bytes, storage_root
from app.ingest.updates import DATA, atomic_write, now
from app.rag.embedder import get_embedder
from app.rag.indexer import index_corpus

log = logging.getLogger("welfare.maintenance")
refresh = Event()


def stage_inbox():
    """Register source files for an administrator. Never infer approval from a filename."""
    with SessionLocal() as db:
        for entry in load_manifest(DATA / "manifest.yaml"):
            path = DATA / "inbox" / entry.file
            if path.is_file() and not entry.meta.retired:
                ingest_bytes(db, path.read_bytes(), path.name, entry.meta)


def rebuild(db, embedder, rules_path):
    report = index_corpus(db, embedder)
    valid, pending = [], {}
    for scheme in load_rules(rules_path):
        errors = validate_evidence(db, [scheme])
        if errors:
            pending[scheme.key] = errors
        else:
            valid.append(scheme)
    counts = sync_to_db(db, valid)
    return {"completed": now(), "indexed": len(report.indexed), "chunks_written": report.chunks,
            "pending_rules": pending, **counts}


def maintain(stop):
    output = storage_root() / "updates" / "index.json"
    imported = False
    refresh.set()
    while not stop.is_set():
        if not refresh.wait(30):
            continue
        refresh.clear()
        if stop.is_set():
            return
        try:
            if not imported:
                stage_inbox()
                imported = True
            with SessionLocal() as db:
                report = rebuild(db, get_embedder(), DATA / "rules.yaml")
            atomic_write(output, json.dumps(report, ensure_ascii=False).encode())
        except Exception:
            log.exception("Background index update failed")
            atomic_write(output, json.dumps({"failed": now()}).encode())
            if not stop.wait(300):
                refresh.set()

