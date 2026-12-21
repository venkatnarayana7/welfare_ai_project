"""Alembic environment: schema changes are versioned migrations, not ad-hoc ALTERs.

    alembic upgrade head        apply every pending migration (docker/backend start does this)
    alembic revision --autogenerate -m "what changed"      draft a new migration from app/models.py
"""

from logging.config import fileConfig

import pgvector.sqlalchemy  # noqa: F401  (registers the 'vector' type for autogenerate)
from alembic import context
from sqlalchemy import create_engine, pool

from app import models
from app.config import get_settings

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)  # keep the app's own loggers alive

target_metadata = models.Base.metadata
DATABASE_URL = config.get_main_option("sqlalchemy.url") or get_settings().database_url  # tests pass their own

# Columns/indexes created by hand-written migrations that the ORM models deliberately do not map
# (PostgreSQL-only full-text column and vector/GIN indexes); autogenerate must not try to drop them.
_UNMAPPED = {"tsv", "ix_document_chunks_tsv", "ix_document_chunks_embedding"}


def include_object(obj, name, type_, reflected, compare_to):
    return not (reflected and name in _UNMAPPED)


def run_migrations_offline() -> None:
    context.configure(url=DATABASE_URL, target_metadata=target_metadata, literal_binds=True, include_object=include_object)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(DATABASE_URL, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, include_object=include_object)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
