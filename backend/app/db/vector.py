"""Dialect-aware vector column type: pgvector on PostgreSQL, JSON text on SQLite."""
from __future__ import annotations

import json
from typing import Any
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

try:
    from pgvector.sqlalchemy import Vector as PgVector
except ImportError:  # pragma: no cover
    PgVector = None


class EmbeddingVectorType(TypeDecorator):
    """Stores embeddings as pgvector Vector(dim) on PostgreSQL and JSON TEXT on SQLite."""

    impl = Text
    cache_ok = True

    def __init__(self, dim: int = 1536) -> None:
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect: Any):
        if dialect.name == "postgresql" and PgVector is not None:
            return dialect.type_descriptor(PgVector(self.dim))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: list[float] | None, dialect: Any):
        if value is None:
            return None
        if dialect.name == "postgresql" and PgVector is not None:
            return value
        return json.dumps(value)

    def process_result_value(self, value: Any, dialect: Any) -> list[float] | None:
        if value is None:
            return None
        if isinstance(value, str):
            return json.loads(value)
        return list(value)
