"""Phase 2 tests: parsing, the quality gate, duplicates, versioning, verification, manifest, admin API."""

import uuid
from pathlib import Path

import pymupdf
import pytest

from app.db import SessionLocal
from app.ingest import service
from app.ingest.extract import ParseError, clean_text, parse_document
from app.ingest.manifest import SECTORS, load_manifest
from app.ingest.service import DocMeta
from app.models import Document

OFFICIAL = "https://example.gov.in/scheme.pdf"
MANIFEST = Path(__file__).resolve().parents[2] / "data" / "schemes" / "manifest.yaml"


def make_pdf(pages: list[list[tuple[str, int]]]) -> bytes:
    """Build a small text PDF: each page is a list of (line, font size)."""
    doc = pymupdf.open()
    for lines in pages:
        page = doc.new_page()
        y = 72
        for text, size in lines:
            page.insert_text((72, y), text, fontsize=size)
            y += size + 14
    return doc.tobytes()


def scanned_pdf() -> bytes:
    doc = pymupdf.open()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 60))
    pix.clear_with(200)
    for _ in range(3):
        doc.new_page().insert_image(pymupdf.Rect(50, 50, 300, 300), pixmap=pix)
    return doc.tobytes()


BODY = "Eligible farmer families receive income support in three equal instalments every year. " * 2


def good_pdf(extra: str = "") -> bytes:
    return make_pdf([
        [("1. Eligibility", 18), (BODY + extra, 11)],
        [("2. Benefits", 18), (BODY, 11)],
    ])


def unique(prefix: str) -> str:
    return f"{prefix} {uuid.uuid4().hex[:8]}"


@pytest.fixture()
def db(client):  # `client` first so the tables exist
    with SessionLocal() as session:
        yield session


# ---------------------------------------------------------------- extraction


def test_text_pdf_parses_with_pages_and_headings():
    parsed = parse_document(good_pdf(), "a.pdf")
    assert parsed.status == "parsed" and parsed.metrics["pages"] == 2
    assert parsed.pages[0].page == 1 and "income support" in parsed.pages[0].text
    assert "1. Eligibility" in parsed.pages[0].headings and "2. Benefits" in parsed.pages[1].headings
    assert parsed.metrics["detected_language"] == "en"


def test_scanned_pdf_is_flagged_for_review_not_trusted():
    parsed = parse_document(scanned_pdf(), "scan.pdf")
    assert parsed.status == "needs_review"
    assert any("almost no text" in n or "No extractable text" in n for n in parsed.notes)


def test_noisy_ocr_text_layer_is_flagged():
    noisy = ("GUIDELINES POST ~~ATRiC SCHOLARSHIPS ~ ^ | frotn Scherne Guid elines " * 40).encode("utf-8")
    parsed = parse_document(noisy, "scan.txt")
    assert parsed.status == "needs_review" and any("Poor text layer" in n for n in parsed.notes)
    clean = parse_document(("Eligible farmer families receive income support every year. " * 40).encode("utf-8"), "ok.txt")
    assert clean.status == "parsed" and clean.metrics["noise_symbols_per_1k"] == 0


def test_unreadable_and_unsupported_files_raise():
    with pytest.raises(ParseError):
        parse_document(b"just some bytes", "x.pdf")  # no %PDF header and not html/txt
    # A file that claims to be a PDF but is broken must never come out as "parsed".
    try:
        broken = parse_document(b"%PDF-1.4 definitely broken", "x.pdf")
        assert broken.status == "needs_review"
    except ParseError:
        pass


def test_html_and_text_documents():
    html = b"<html><head><style>p{}</style><script>x()</script></head><body><h1>Pension scheme</h1><p>Age 60 or above.</p></body></html>"
    p = parse_document(html, "a.html")
    assert p.pages[0].headings == ["Pension scheme"] and "Age 60" in p.pages[0].text and "x()" not in p.pages[0].text
    te = parse_document(("రైతులకు పెట్టుబడి సహాయం అందించే పథకం ఇది. " * 3).encode("utf-8"), "t.txt", language="en")
    assert te.metrics["detected_language"] == "te"
    assert any("Declared language is 'en'" in n for n in te.notes)  # declared vs detected mismatch is reported


def test_clean_text_repairs_broken_apostrophes():
    assert clean_text("India�s farmers") == "India's farmers"


# ---------------------------------------------------------------- ingestion + versioning


def test_ingest_stores_original_and_parsed_text(db):
    title = unique("Scheme guideline")
    res = service.ingest_bytes(db, good_pdf(title), "g.pdf", DocMeta(title=title, source_url=OFFICIAL, version="v1"))
    assert res.outcome == "created" and res.document.status == "parsed"
    assert (service.storage_root() / res.document.storage_path).exists()
    parsed = service.read_parsed(res.document.document_id)
    assert parsed["metrics"]["pages"] == 2 and parsed["pages"][1]["headings"] == ["2. Benefits"]


def test_same_file_twice_is_a_duplicate(db):
    title = unique("Dup guideline")
    data = good_pdf(title)
    first = service.ingest_bytes(db, data, "g.pdf", DocMeta(title=title, source_url=OFFICIAL))
    second = service.ingest_bytes(db, data, "again.pdf", DocMeta(title=title, source_url=OFFICIAL))
    assert second.outcome == "duplicate" and second.document.document_id == first.document.document_id
    assert db.query(Document).filter(Document.checksum == first.document.checksum).count() == 1


def test_new_version_supersedes_old_only_when_verified(db):
    title = unique("Versioned guideline")
    v1 = service.ingest_bytes(db, good_pdf("first edition " + title), "v1.pdf", DocMeta(title=title, source_url=OFFICIAL, version="2020")).document
    service.verify(db, v1.document_id)
    v2 = service.ingest_bytes(db, good_pdf("second edition " + title), "v2.pdf", DocMeta(title=title, source_url=OFFICIAL, version="2024")).document
    assert v2.document_id != v1.document_id
    db.refresh(v1)
    assert v1.status == "verified" and v2.status == "parsed"  # old stays active until the new one is verified

    _, superseded = service.verify(db, v2.document_id)
    db.refresh(v1)
    assert superseded == [v1.document_id] and v1.status == "superseded" and v2.status == "verified"
    assert v2.last_verified is not None


def test_verify_rules(db):
    t1, t2, t3 = unique("Rule A"), unique("Rule B"), unique("Rule C")
    non_official = service.ingest_bytes(db, good_pdf(t1), "a.pdf", DocMeta(title=t1, source_url="https://blog.example.com/a.pdf")).document
    with pytest.raises(ValueError, match="official"):
        service.verify(db, non_official.document_id)
    scan = service.ingest_bytes(db, scanned_pdf() + b"\n%" + t2.encode(), "s.pdf", DocMeta(title=t2, source_url=OFFICIAL)).document
    assert scan.status == "needs_review"
    with pytest.raises(ValueError, match="quality"):
        service.verify(db, scan.document_id)
    retired = service.ingest_bytes(db, good_pdf(t3), "r.pdf", DocMeta(title=t3, source_url=OFFICIAL, retired=True)).document
    assert retired.status == "superseded"


def test_unsupported_upload_is_recorded_as_failed(db):
    title = unique("Not a document")
    res = service.ingest_bytes(db, b"\x00\x01\x02 binary " + title.encode(), "x.bin", DocMeta(title=title, source_url=OFFICIAL))
    assert res.document.status == "failed" and res.notes


# ---------------------------------------------------------------- the real manifest


def test_manifest_is_valid_and_official_only():
    entries = load_manifest(MANIFEST)
    assert len(entries) >= 7
    keys = [e.key for e in entries]
    assert len(keys) == len(set(keys))
    for e in entries:
        assert service.is_official_source(e.meta.source_url), e.key
        assert e.meta.scheme and e.meta.scheme.sector in SECTORS, e.key
        assert e.expected_bytes and e.expected_bytes > 0, e.key
    assert any(e.meta.retired for e in entries)  # the original PM-KISAN edition is kept as superseded


def test_manifest_values_must_fit_database_columns():
    # SQLite ignores VARCHAR limits but PostgreSQL enforces them: catch an overlong value at load time.
    from app.ingest.manifest import check_lengths

    check_lengths("ok", DocMeta(title="x", version="v" * 200))
    with pytest.raises(ValueError, match="version"):
        check_lengths("too-long", DocMeta(title="x", version="v" * 201))


# ---------------------------------------------------------------- admin API


def _upload(client, headers, data: bytes, title: str, **extra):
    return client.post(
        "/api/v1/admin/documents", headers=headers,
        files={"file": ("doc.pdf", data, "application/pdf")},
        data={"title": title, "source_url": OFFICIAL, "version": "v1", "scheme_name": "Test Scheme", "sector": "Healthcare", **extra},
    )


def test_admin_endpoints_need_admin(client, citizen_headers):
    assert client.get("/api/v1/admin/sources").status_code == 401
    assert client.get("/api/v1/admin/sources", headers=citizen_headers).status_code == 403
    assert _upload(client, citizen_headers, good_pdf(), "Citizen upload").status_code == 403


def test_admin_upload_verify_retry_and_list(client, admin_headers):
    title = unique("API guideline")
    data = good_pdf(title)  # build once: PyMuPDF stamps a new ID into every PDF it writes
    r = _upload(client, admin_headers, data, title)
    assert r.status_code == 201
    body = r.json()
    doc = body["document"]
    assert body["outcome"] == "created" and doc["status"] == "parsed" and doc["pages"] == 2 and doc["official_source"] is True
    assert doc["scheme_name"] == "Test Scheme" and doc["sector"] == "Healthcare"

    assert _upload(client, admin_headers, data, title).json()["outcome"] == "duplicate"

    retry = client.post(f"/api/v1/admin/ingestion/{doc['document_id']}", headers=admin_headers)
    assert retry.status_code == 200 and retry.json()["document"]["status"] == "parsed"

    ver = client.post(f"/api/v1/admin/documents/{doc['document_id']}/verify", headers=admin_headers)
    assert ver.status_code == 200 and ver.json()["status"] == "verified" and ver.json()["last_verified"]
    assert client.post(f"/api/v1/admin/ingestion/{doc['document_id']}", headers=admin_headers).status_code == 409  # verified = frozen

    listed = client.get("/api/v1/admin/sources", headers=admin_headers, params={"status": "verified"}).json()
    assert any(d["document_id"] == doc["document_id"] for d in listed)


def test_admin_upload_validation(client, admin_headers):
    assert _upload(client, admin_headers, b"", "Empty file here").status_code == 422
    assert client.post("/api/v1/admin/ingestion/00000000-0000-0000-0000-000000000000", headers=admin_headers).status_code == 404
