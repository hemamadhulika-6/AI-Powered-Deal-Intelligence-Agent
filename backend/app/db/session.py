"""Database engine, session factory, and runtime backend capability detection."""
from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.logging import logger


def build_engine(database_url: str | None = None) -> Engine:
    url = database_url or settings.DATABASE_URL
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


engine: Engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def configure_engine(database_url: str) -> Engine:
    """Reconfigure global engine/SessionLocal (used by tests and CLI tools)."""
    global engine
    engine.dispose()
    engine = build_engine(database_url)
    SessionLocal.configure(bind=engine)
    return engine


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def detect_vector_support(db: Session) -> dict[str, object]:
    """Return honest runtime database & vector search capability status."""
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"
    if dialect == "sqlite":
        return {
            "database_backend": "sqlite",
            "vector_search_enabled": False,
            "retrieval_mode": "lexical_tfidf_bm25",
            "status_message": "Vector search: DISABLED (SQLite fallback, lexical retrieval in use)",
        }
    if dialect == "postgresql":
        try:
            ext = db.execute(text("SELECT extversion FROM pg_extension WHERE extname='vector'")).scalar()
            if ext:
                return {
                    "database_backend": "postgresql",
                    "vector_search_enabled": True,
                    "pgvector_version": str(ext),
                    "retrieval_mode": "pgvector_cosine_hybrid",
                    "status_message": f"Vector search: ENABLED (PostgreSQL + pgvector {ext})",
                }
            return {
                "database_backend": "postgresql",
                "vector_search_enabled": False,
                "retrieval_mode": "lexical_tfidf_bm25",
                "status_message": "Vector search: DISABLED (PostgreSQL without pgvector extension; lexical retrieval in use)",
            }
        except Exception as exc:
            logger.warning(f"pgvector capability check failed: {type(exc).__name__}")
    return {
        "database_backend": dialect,
        "vector_search_enabled": False,
        "retrieval_mode": "lexical_tfidf_bm25",
        "status_message": "Vector search: DISABLED (lexical retrieval in use)",
    }
