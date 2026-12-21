import pytest
from fastapi.testclient import TestClient

from app.demo import DATA, app

pytestmark = pytest.mark.skipif(not list((DATA / "inbox").glob("*.pdf")), reason="Local demo PDFs not bundled")


def test_local_snapshot_and_guest_chat():
    with TestClient(app) as client:
        rows = client.get("/api/v1/schemes").json()
        assert len(rows) == 16
        for row in rows:
            response = client.post("/api/v1/chat", json={"message": row["name"]}).json()
            assert response["grounded"]
            card = response["recommendations"][0]
            assert card["scheme_name"] == row["name"]
            assert card["citations"] and all(c["source_url"] for c in card["citations"])
        assert client.post("/api/v1/chat", json={"message": "నాకు ఏ పథకాలు లభిస్తాయి?"}).json()["language"] == "te"
        for q in ["How do I apply for a passport?", "PM Internship", "unrelated question"]:
            assert client.post("/api/v1/chat", json={"message": q}).json()["status"] == "no_evidence"
        assert client.post("/api/v1/auth/login").status_code == 404

