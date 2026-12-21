"""Corpus command line (run from the backend/ folder with the virtual environment active):

    python -m app.ingest.cli status            manifest vs inbox folder vs database
    python -m app.ingest.cli fetch             download the manifest's missing files from their official URLs
    python -m app.ingest.cli ingest            parse + register every file that is present
    python -m app.ingest.cli list              what is in the database, with status
    python -m app.ingest.cli verify <id>       confirm a document matches its official source
    python -m app.ingest.cli show <id>         parse report and first lines of text

The database must be running (docker compose up -d).
"""

import argparse
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal, init_db
from app.ingest import service
from app.ingest.manifest import ManifestEntry, load_manifest
from app.models import Document

REPO = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = REPO / "data" / "schemes" / "manifest.yaml"
DEFAULT_INBOX = REPO / "data" / "schemes" / "inbox"


def _entries(args) -> list[ManifestEntry]:
    return load_manifest(Path(args.manifest))


def cmd_status(args) -> int:
    inbox = Path(args.inbox)
    with SessionLocal() as db:
        print(f"{'key':34} {'file':8} {'database':14} title")
        for e in _entries(args):
            present = "yes" if (inbox / e.file).exists() else "MISSING"
            doc = db.scalars(select(Document).where(Document.title == e.meta.title).order_by(Document.created_at.desc())).first()
            print(f"{e.key:34} {present:8} {(doc.status if doc else '-'):14} {e.meta.title}")
    return 0


def cmd_fetch(args) -> int:
    inbox = Path(args.inbox)
    inbox.mkdir(parents=True, exist_ok=True)
    limit = get_settings().max_upload_mb * 1024 * 1024
    failures = 0
    for e in _entries(args):
        target = inbox / e.file
        if target.exists():
            continue
        if args.only and e.key not in args.only:
            continue
        url = e.meta.source_url
        if not url or not service.is_official_source(url):
            print(f"SKIP  {e.key}: no official source URL"); continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (welfare-ai corpus fetch)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read(limit + 1)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"FAIL  {e.key}: {exc}"); failures += 1; continue
        if len(data) > limit:
            print(f"FAIL  {e.key}: larger than {get_settings().max_upload_mb} MB"); failures += 1; continue
        if not data.startswith(b"%PDF-") and not e.file.lower().endswith((".html", ".htm", ".txt")):
            print(f"FAIL  {e.key}: not a PDF (the link may have moved)"); failures += 1; continue
        if e.expected_bytes and len(data) != e.expected_bytes and not args.accept_size_change:
            print(f"FAIL  {e.key}: size {len(data)} differs from the {e.expected_bytes} seen when the manifest was written "
                  f"(file changed? re-check, then use --accept-size-change)"); failures += 1; continue
        target.write_bytes(data)
        print(f"OK    {e.key}: {len(data):,} bytes -> {target.name}")
    return 1 if failures else 0


def cmd_ingest(args) -> int:
    init_db()
    inbox = Path(args.inbox)
    counts: dict[str, int] = {}
    with SessionLocal() as db:
        for e in _entries(args):
            path = inbox / e.file
            if not path.exists():
                counts["missing"] = counts.get("missing", 0) + 1
                print(f"MISSING   {e.key}"); continue
            res = service.ingest_bytes(db, path.read_bytes(), path.name, e.meta)
            label = "duplicate" if res.outcome == "duplicate" else res.document.status
            counts[label] = counts.get(label, 0) + 1
            m = (service.read_parsed(res.document.document_id) or {}).get("metrics", {})
            print(f"{label.upper():12} {e.key}  pages={m.get('pages', '-')} chars={m.get('chars', '-')}  id={res.document.document_id}")
            for n in res.notes:
                print(f"             - {n}")
    print("summary:", counts)
    return 0


def cmd_list(args) -> int:
    with SessionLocal() as db:
        for d in db.scalars(select(Document).order_by(Document.title, Document.created_at)):
            print(f"{d.document_id}  {d.status:13} v={d.version or '-':28} verified={d.last_verified or '-'}  {d.title}")
    return 0


def cmd_verify(args) -> int:
    with SessionLocal() as db:
        ids = [uuid.UUID(args.id)] if args.id else [
            d.document_id for d in db.scalars(select(Document).where(Document.status == "parsed")) ] if args.all_parsed else []
        if not ids:
            print("Give a document id, or --all-parsed."); return 2
        rc = 0
        for i in ids:
            try:
                doc, old = service.verify(db, i, force=args.force)
                print(f"VERIFIED  {doc.title}" + (f"  (superseded {len(old)} older version(s))" if old else ""))
            except (ValueError, LookupError) as exc:
                print(f"REFUSED   {i}: {exc}"); rc = 1
    return rc


def cmd_show(args) -> int:
    parsed = service.read_parsed(uuid.UUID(args.id))
    if not parsed:
        print("No parsed text for that id."); return 1
    print("status:", parsed["status"]); print("notes:", parsed["notes"] or "none"); print("metrics:", parsed["metrics"])
    first = parsed["pages"][0] if parsed["pages"] else None
    if first:
        print(f"--- page {first['page']} headings: {first['headings']}"); print(first["text"][:700])
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.ingest.cli", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--inbox", default=str(DEFAULT_INBOX))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    f = sub.add_parser("fetch"); f.add_argument("--only", nargs="*"); f.add_argument("--accept-size-change", action="store_true"); f.set_defaults(fn=cmd_fetch)
    sub.add_parser("ingest").set_defaults(fn=cmd_ingest)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    v = sub.add_parser("verify"); v.add_argument("id", nargs="?"); v.add_argument("--all-parsed", action="store_true"); v.add_argument("--force", action="store_true"); v.set_defaults(fn=cmd_verify)
    s = sub.add_parser("show"); s.add_argument("id"); s.set_defaults(fn=cmd_show)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
