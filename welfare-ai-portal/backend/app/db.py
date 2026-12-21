"""Database engine and session (PostgreSQL + pgvector, DRD s3)."""

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

_settings = get_settings()

engine = create_engine(_settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


BACKEND_DIR = Path(__file__).resolve().parents[1]


def _migrate_postgres() -> None:
    """Bring a PostgreSQL database to the latest schema with Alembic.

    A database created before migrations existed (tables present, no alembic_version) is stamped as the
    baseline first, so nothing is re-created or lost."""
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", engine.url.render_as_string(hide_password=False).replace("%", "%%"))
    with engine.connect() as conn:
        inspector = inspect(conn)
        legacy = inspector.has_table("users") and not inspector.has_table("alembic_version")
    if legacy:
        command.stamp(cfg, "0001")
    command.upgrade(cfg, "head")


def init_db() -> None:
    """PostgreSQL: enable pgvector and apply migrations. SQLite (unit tests): create the tables directly."""
    from app import models

    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        _migrate_postgres()
    else:
        models.Base.metadata.create_all(engine)
