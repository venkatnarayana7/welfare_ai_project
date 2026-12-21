import hashlib
import json

import httpx
import pytest
import yaml
from sqlalchemy import select

from app.db import SessionLocal
from app.ingest import service, updates
from app.models import Document
from test_ingest import good_pdf, unique


def register(root, url="https://example.gov.in/new.pdf"):
    data = root / "data"
    (data / "inbox").mkdir(parents=True)
    original = good_pdf(unique("old"))
    (data / "inbox/source.pdf").write_bytes(original)
    source = dict(key="current", title=unique("Program"), file="source.pdf", source_url=url,
                  publisher="Department", version="Original", language="en")
    (data / "manifest.yaml").write_text(yaml.safe_dump({"documents": [
        source, dict(source, key="old", status="superseded")]}))
    return data, original


def test_revision_waits_for_review_and_keeps_old_edition(client, tmp_path, admin_headers):
    data, original = register(tmp_path)
    entry = updates.load_manifest(data / "manifest.yaml")[0]
    with SessionLocal() as db:
        old = service.ingest_bytes(db, original, entry.file, entry.meta).document
        service.verify(db, old.document_id)
    new = good_pdf(unique("new"))
    requests = []

    def serve(request):
        requests.append(request)
        if request.headers.get("if-none-match") == '"edition2"':
            return httpx.Response(304)
        return httpx.Response(200, content=new, headers={"ETag": '"edition2"'})

    for _ in range(2):
        report = updates.scan(tmp_path, SessionLocal, data=data, transport=httpx.MockTransport(serve))
        assert list(report["sources"]) == ["current"]
        row = report["sources"]["current"]
        assert row["status"] == "parsed"
    assert len(requests) == 2 and "if-none-match" in requests[1].headers
    assert (data / "inbox/source.pdf").read_bytes() == original
    assert (tmp_path / (hashlib.sha256(new).hexdigest() + ".pdf")).read_bytes() == new
    with SessionLocal() as db:
        docs = db.scalars(select(Document).where(Document.title == old.title)).all()
        assert sorted(d.status for d in docs) == ["parsed", "verified"]
    preview = "/api/v1/admin/documents/" + row["document_id"] + "/preview"
    assert client.get(preview).status_code == 401
    assert client.get(preview, headers=admin_headers).json()["pages"][0]["page"] == 1
    assert client.get("/api/v1/admin/updates").status_code == 401
    assert client.get("/api/v1/admin/updates", headers=admin_headers).status_code == 200


@pytest.mark.parametrize("url", ["https://badgov.in/x", "http://example.gov.in/x", "https://example.gov.in:8080/x",
                                 "https://example.gov.in@localhost/x", "https://example.edu.in/x"])
def test_only_government_https_links_are_polled(tmp_path, url):
    data, _ = register(tmp_path, url)
    report = updates.scan(tmp_path, data=data, transport=httpx.MockTransport(lambda req: pytest.fail("not allowed")))
    assert report["sources"]["current"]["status"] == "excluded"


@pytest.mark.parametrize("status,content", [(302, b""), (200, b"<html>error</html>"), (200, b"%PDF-incomplete"),
                                            (503, b"")])
def test_invalid_response_cannot_replace_source(tmp_path, status, content):
    data, original = register(tmp_path)
    transport = httpx.MockTransport(lambda req: httpx.Response(status, content=content, headers={"Location": "https://other.gov.in/x"}))
    updates.scan(tmp_path, data=data, transport=transport)
    row = json.loads((tmp_path / "report.json").read_text())["sources"]["current"]
    assert row["status"] == "error"
    assert (data / "inbox/source.pdf").read_bytes() == original
    assert not list(tmp_path.glob("*.pdf"))


def test_same_bytes_do_not_create_a_candidate(tmp_path):
    data, original = register(tmp_path)
    transport = httpx.MockTransport(lambda req: httpx.Response(200, content=original))
    report = updates.scan(tmp_path, data=data, transport=transport)
    assert report["sources"]["current"]["status"] == "unchanged"
    assert not list(tmp_path.glob("*.pdf"))



def test_only_indexed_unchanged_pdfs_can_be_opened(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.local_search import app

    pdf = good_pdf("local")
    path = tmp_path / "source.pdf"
    path.write_bytes(pdf)
    digest = hashlib.sha256(pdf).hexdigest()
    monkeypatch.setattr(app.state, "files", {digest: path}, raising=False)
    with TestClient(app) as client:
        url = f"/api/v1/sources/{digest}.pdf"
        assert client.get(url).content == pdf
        assert client.get("/api/v1/sources/unlisted.pdf").status_code == 404
        path.write_bytes(good_pdf("edited"))
        assert client.get(url).status_code == 409
