"""Phase 1 tests: health, auth + RBAC, profile, and the stub chat's grounding guard."""


def test_health_reports_services(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["redis"] == "down"  # no redis in the test run
    assert body["status"] == "degraded"
    assert "x-request-id" in r.headers


def test_public_registration_removed(client):
    body = {"email": "guest@example.org", "password": "long-enough-1", "consent": True}
    assert client.post("/api/v1/auth/register", json=body).status_code == 404


def test_only_administrators_can_login(client, legacy_user):
    legacy_user("citizen1@example.org")
    credentials = {"email": "citizen1@example.org", "password": "long-enough-1"}
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 401


def test_bad_login_and_token(client):
    assert client.post("/api/v1/auth/login", json={"email": "nobody@example.org", "password": "whatever-123"}).status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_seeded_admin_can_login_and_is_admin(client):
    tok = client.post("/api/v1/auth/login", json={"email": "admin@example.org", "password": "admin-pass-123"}).json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()["role"] == "admin"


def test_profile_roundtrip_and_validation(client, citizen_headers):
    assert client.get("/api/v1/profile", headers=citizen_headers).json()["age"] is None
    r = client.post("/api/v1/profile", headers=citizen_headers, json={"age": 32, "occupation": "farmer", "location": "Andhra Pradesh"})
    assert r.status_code == 200 and r.json()["age"] == 32
    assert client.get("/api/v1/profile", headers=citizen_headers).json()["occupation"] == "farmer"
    assert client.post("/api/v1/profile", headers=citizen_headers, json={"age": 400}).status_code == 422
    for bad in ({"occupation": "astronaut"}, {"income_band": "low"}, {"location": "Atlantis"}, {"area_type": "suburb"}, {"social_category": "BC"}):
        assert client.post("/api/v1/profile", headers=citizen_headers, json=bad).status_code == 422, bad  # free text is rejected
    ok = client.post("/api/v1/profile", headers=citizen_headers, json={"income_band": "3_to_6_lakh", "area_type": "urban", "social_category": "sc"})
    assert ok.status_code == 200 and ok.json()["area_type"] == "urban"
    assert client.post("/api/v1/profile", json={"age": 30}).status_code == 401


def test_chat_stub_refuses_to_invent_and_asks_for_missing_fields(client):
    r = client.post("/api/v1/chat", json={"message": "schemes for farmers", "language": "en", "profile": {"age": 32}})
    assert r.status_code == 200
    b = r.json()
    assert b["status"] == "no_evidence" and b["grounded"] is False and b["pipeline"] == "stub"
    assert b["recommendations"] == [] and b["citations"] == []
    assert set(b["clarification_fields"]) == {"occupation", "income_band", "location", "social_category"}
    assert b["disclaimer"]


def test_chat_detects_telugu_and_follows_conversation(client):
    r1 = client.post("/api/v1/chat", json={"message": "రైతులకు పథకాలు"}).json()
    assert r1["language"] == "te"
    r2 = client.post("/api/v1/chat", json={"message": "documents?", "language": "en", "conversation_id": r1["conversation_id"]})
    assert r2.status_code == 200 and r2.json()["conversation_id"] == r1["conversation_id"]
    assert client.post("/api/v1/chat", json={"message": "hi", "conversation_id": "00000000-0000-0000-0000-000000000000"}).status_code == 404


def test_chat_uses_saved_profile_for_logged_in_user(client, citizen_headers):
    client.post("/api/v1/profile", headers=citizen_headers, json={"age": 40, "occupation": "weaver", "income_band": "up_to_3_lakh", "location": "Andhra Pradesh", "area_type": "rural", "social_category": "obc"})
    b = client.post("/api/v1/chat", headers=citizen_headers, json={"message": "any scheme?"}).json()
    assert b["clarification_fields"] == []


def test_conversation_is_private_to_its_owner(client, citizen_headers):
    conv = client.post("/api/v1/chat", headers=citizen_headers, json={"message": "my private question"}).json()["conversation_id"]
    assert client.post("/api/v1/chat", json={"message": "peek", "conversation_id": conv}).status_code == 404  # guest cannot join


def test_chat_validation(client):
    assert client.post("/api/v1/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/v1/chat", json={"message": "x" * 2001}).status_code == 422
    assert client.post("/api/v1/chat", json={"message": "hi", "language": "fr"}).status_code == 422


def test_conversation_history_list_reopen_delete_and_isolation(client, legacy_user):
    a, b = legacy_user(), legacy_user()
    first = client.post("/api/v1/chat", json={"message": "schemes for farmers"}, headers=a).json()
    client.post("/api/v1/chat", json={"message": "and documents?", "conversation_id": first["conversation_id"]}, headers=a)
    client.post("/api/v1/chat", json={"message": "a guest question"})  # guests have no history

    listing = client.get("/api/v1/conversations", headers=a).json()
    assert len(listing) == 1 and listing[0]["title"] == "schemes for farmers" and listing[0]["messages"] == 4
    msgs = client.get(f"/api/v1/conversations/{first['conversation_id']}", headers=a).json()
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]

    assert client.get("/api/v1/conversations", headers=b).json() == []
    assert client.get(f"/api/v1/conversations/{first['conversation_id']}", headers=b).status_code == 404  # someone else's
    assert client.delete(f"/api/v1/conversations/{first['conversation_id']}", headers=b).status_code == 404
    assert client.get("/api/v1/conversations").status_code in (401, 403)  # needs sign-in

    assert client.delete(f"/api/v1/conversations/{first['conversation_id']}", headers=a).status_code == 204
    assert client.get("/api/v1/conversations", headers=a).json() == []
