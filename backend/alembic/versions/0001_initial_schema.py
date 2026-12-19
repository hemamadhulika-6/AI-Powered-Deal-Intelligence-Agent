"""Initial DealMind AI schema with PostgreSQL pgvector and SQLite support.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-18 00:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from app.core.config import settings
from app.db.base import Base
import app.db.models  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    if dialect == "postgresql":
        try:
            bind.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
        except Exception as exc:
            raise RuntimeError(
                "Could not enable PostgreSQL 'vector' (pgvector) extension. "
                "Install pgvector for your PostgreSQL version and run as superuser: "
                "'CREATE EXTENSION IF NOT EXISTS vector;' on the target database. "
                f"Original error: {exc}"
            ) from exc

    Base.metadata.create_all(bind=bind)

    if dialect == "postgresql" and settings.EMBEDDING_DIM <= 2000:
        bind.execute(
            sa.text(
                "CREATE INDEX IF NOT EXISTS ix_memory_embeddings_vec_hnsw "
                "ON memory_embeddings USING hnsw (embedding_vector vector_cosine_ops)"
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(sa.text("DROP INDEX IF EXISTS ix_memory_embeddings_vec_hnsw"))
    Base.metadata.drop_all(bind=bind)
