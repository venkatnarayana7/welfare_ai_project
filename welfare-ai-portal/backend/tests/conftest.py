import os
import tempfile

# Must be set before `app` is imported: tests use a throwaway SQLite file, no server needed.
_db_file = os.path.join(tempfile.mkdtemp(prefix="welfare-test-"), "test.db")
os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{_db_file}"
os.environ["STORAGE_DIR"] = os.path.join(os.path.dirname(_db_file), "storage")
os.environ["APP_ENV"] = "development"
os.environ["ADMIN_EMAIL"] = "admin@example.org"
os.environ["ADMIN_PASSWORD"] = "admin-pass-123"
os.environ["GROQ_API_KEY"] = ""  # tests must NEVER call the real LLM (it would also spend the owner's quota); the env var beats .env
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"  # nothing listens: proves the limiter fails open

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # runs the lifespan: creates tables, seeds the admin
        yield c


@pytest.fixture()
def admin_headers(client):
    tok = client.post("/api/v1/auth/login", json={"email": "admin@example.org", "password": "admin-pass-123"}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture()
def legacy_user(client):
    """Pre-existing accounts still own private records, but cannot log in again."""
    import uuid
    from app.db import SessionLocal
    from app.models import Role, User
    from app.security import create_access_token, hash_password

    def create(email=None):
        with SessionLocal() as db:
            user = User(email=email or f"{uuid.uuid4().hex}@example.org",
                        password_hash=hash_password("long-enough-1"), role=Role.citizen.value, consent=True)
            db.add(user)
            db.commit()
            return {"Authorization": f"Bearer {create_access_token(user.user_id, user.role)}"}
    return create


@pytest.fixture()
def citizen_headers(legacy_user):
    return legacy_user()
