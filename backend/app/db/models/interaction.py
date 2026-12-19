"""Interaction, UploadedDocument, ExtractedFact, and MemoryEmbedding models."""
from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.db.base import Base, TimestampMixin
from app.db.vector import EmbeddingVectorType


class Interaction(Base, TimestampMixin):
    __tablename__ = "interactions"
    __table_args__ = (
        UniqueConstraint("deal_id", "content_hash", name="uq_interactions_deal_hash"),
        CheckConstraint(
            "source_type IN ('transcript', 'email', 'crm_note', 'document')",
            name="ck_interactions_source_type",
        ),
        Index("ix_interactions_deal_date", "deal_id", "interaction_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False, default="transcript")
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class UploadedDocument(Base, TimestampMixin):
    __tablename__ = "uploaded_documents"
    __table_args__ = (
        CheckConstraint("size_bytes >= 0", name="ck_uploaded_docs_size"),
        CheckConstraint(
            "parse_status IN ('parsed', 'failed', 'duplicate')",
            name="ck_uploaded_docs_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interaction_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("interactions.id", ondelete="SET NULL"), nullable=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    parse_status: Mapped[str] = mapped_column(String(20), nullable=False, default="parsed")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class ExtractedFact(Base, TimestampMixin):
    __tablename__ = "extracted_facts"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('pending', 'confirmed', 'corrected', 'rejected')",
            name="ck_extracted_facts_review",
        ),
        CheckConstraint(
            "extraction_mode IN ('deterministic', 'llm')",
            name="ck_extracted_facts_mode",
        ),
        Index("ix_extracted_facts_deal_type", "deal_id", "fact_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interaction_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("interactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fact_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    uncertainty_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evidence_quote: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    extraction_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="deterministic")
    reviewed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MemoryEmbedding(Base, TimestampMixin):
    __tablename__ = "memory_embeddings"
    __table_args__ = (
        Index("ix_memory_embeddings_deal_cust", "deal_id", "customer_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interaction_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("interactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    text_chunk: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_json: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_vector: Mapped[list[float] | None] = mapped_column(
        EmbeddingVectorType(settings.EMBEDDING_DIM), nullable=True
    )
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False, default="local-lexical-hashing")
    is_lexical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
