"""Welfare AI Framework - FastAPI application (Tech Stack DRD s3, s12).

Run:  uvicorn app.main:app --reload --port 8000
Docs: http://localhost:8000/docs
"""

import logging
import threading
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text

from app.api.v1 import admin, auth, chat, conversations, profile, recommendations
from app.config import get_settings
from app.db import SessionLocal, engine, init_db
from app.models import Role, User
from app.ratelimit import get_redis
from app.security import hash_password

log = logging.getLogger("welfare")
settings = get_settings()


def _seed_admin() -> None:
    """Create the first administrator from ADMIN_EMAIL / ADMIN_PASSWORD if it does not exist (DRD s8 RBAC)."""
    if not (settings.admin_email and settings.admin_password):
        return
    with SessionLocal() as db:
        email = settings.admin_email.lower()
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(User(email=email, password_hash=hash_password(settings.admin_password), role=Role.admin.value, consent=True))
            db.commit()
            log.info("seeded admin account")


def _warm_up_embedder() -> None:
    """Load the embedding model in the background so the first citizen question is not slow (~15 s)."""
    try:
        from app.rag.embedder import get_embedder

        get_embedder().embed_query("warm up")
        log.info("embedding model ready")
    except Exception:  # noqa: BLE001 - chat falls back to the no-evidence guard if the model is unavailable
        log.warning("embedding model could not be loaded; chat will use the no-evidence guard", exc_info=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    _seed_admin()
    stop = threading.Event()
    if settings.app_env == "production":
        from app.ingest.maintenance import maintain
        from app.ingest.service import storage_root
        from app.ingest.updates import monitor

        threading.Thread(target=maintain, args=(stop,), daemon=True).start()
        threading.Thread(target=monitor, args=(storage_root() / "updates", SessionLocal, stop), daemon=True).start()
    elif engine.dialect.name == "postgresql":
        threading.Thread(target=_warm_up_embedder, daemon=True).start()
    try:
        yield
    finally:
        stop.set()


app = FastAPI(title="Welfare AI Framework API", version="0.1.0", lifespan=lifespan)

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def request_id_and_timing(request: Request, call_next):
    """Request id + latency on every call (DRD s2.2 Observability)."""
    request.state.request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request.state.request_id
    log.info("%s %s -> %s in %.0f ms [req %s]", request.method, request.url.path, response.status_code, ms, request.state.request_id)
    return response


api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(auth.router)
api_v1.include_router(chat.router)
api_v1.include_router(profile.router)
api_v1.include_router(recommendations.router)
api_v1.include_router(conversations.router)
api_v1.include_router(admin.router)
app.include_router(api_v1)


@app.get("/api/v1/answer-mode")
def answer_mode():
    return {"mode": "groq" if settings.groq_api_key else "search"}


@app.get("/health", tags=["health"])
def health() -> dict:
    """Readiness check: reports each backing service (DRD s12)."""
    checks: dict[str, str] = {}
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001 - report, don't crash
        checks["database"] = "down"
    try:
        get_redis().ping()
        checks["redis"] = "ok"
    except Exception:  # noqa: BLE001
        checks["redis"] = "down"
    return {"status": "ok" if all(v == "ok" for v in checks.values()) else "degraded", "checks": checks, "version": app.version}
