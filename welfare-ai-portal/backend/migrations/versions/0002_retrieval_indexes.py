"""retrieval structures: 384-d embeddings, full-text column, vector + keyword indexes

Phase 3 (RAG). PostgreSQL only; the ORM does not map these (see migrations/env.py `_UNMAPPED`).

* embedding: vector(1024) -> vector(384) for intfloat/multilingual-e5-small. The column is empty at this
  point (no chunks exist yet), so the type change loses nothing. The migration refuses to run otherwise.
* tsv: generated full-text column over section heading + text ('english' config; Telugu text is matched
  by the vector side - roadmap phase 6 adds a Telugu keyword path).
* HNSW index on embedding (cosine) and GIN index on tsv: hybrid retrieval, FR-05.

Revision ID: 0002
Revises: 0001
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    filled = bind.exec_driver_sql("SELECT count(*) FROM document_chunks WHERE embedding IS NOT NULL").scalar()
    if filled:
        raise RuntimeError(f"{filled} chunks already have embeddings; re-embed after changing the vector size instead.")

    op.execute("ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector(384)")
    op.execute(
        "ALTER TABLE document_chunks ADD COLUMN tsv tsvector GENERATED ALWAYS AS "
        "(to_tsvector('english', coalesce(section, '') || ' ' || text)) STORED"
    )
    op.execute("CREATE INDEX ix_document_chunks_tsv ON document_chunks USING gin (tsv)")
    op.execute("CREATE INDEX ix_document_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding")
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_tsv")
    op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS tsv")
    op.execute("ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector(1024)")
