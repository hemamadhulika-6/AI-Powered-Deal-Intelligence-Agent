"""Deal intelligence models: objections, competitors, pricing, stakeholders, strategies, briefings, risks, chat."""
from __future__ import annotations

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Objection(Base, TimestampMixin):
    __tablename__ = "objections"
    __table_args__ = (
        Index("ix_objections_deal_cat", "deal_id", "category"),
        CheckConstraint(
            "review_status IN ('pending', 'confirmed', 'corrected', 'rejected')",
            name="ck_objections_review",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interaction_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("interactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[str | None] = mapped_column(Text, nullable=True)
    strategy: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    detail: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evidence_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    review_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")


class Competitor(Base, TimestampMixin):
    __tablename__ = "competitors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interaction_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("interactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    context_quote: Mapped[str] = mapped_column(Text, nullable=False)
    positioning_note: Mapped[str | None] = mapped_column(Text, nullable=True)


class PricingRecord(Base, TimestampMixin):
    __tablename__ = "pricing_records"
    __table_args__ = (
        CheckConstraint("amount IS NULL OR amount >= 0", name="ck_pricing_amount_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interaction_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("interactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Unknown amount MUST remain NULL, never 0
    amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    context: Mapped[str] = mapped_column(Text, nullable=False)
    discount_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Stakeholder(Base, TimestampMixin):
    __tablename__ = "stakeholders"
    __table_args__ = (
        CheckConstraint("influence IN ('low', 'medium', 'high')", name="ck_stakeholders_influence"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interaction_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("interactions.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    role: Mapped[str] = mapped_column(String(120), nullable=False)
    influence: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    decision_role: Mapped[str] = mapped_column(String(40), nullable=False, default="unknown")
    concerns: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    pending_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mentions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)


class ObjectionStrategy(Base, TimestampMixin):
    __tablename__ = "objection_strategies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)


class StrategyOutcome(Base, TimestampMixin):
    __tablename__ = "strategy_outcomes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    objection_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("objections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    strategy_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    deal_status_at_record: Mapped[str] = mapped_column(String(20), nullable=False, default="active")


class MeetingBriefing(Base, TimestampMixin):
    __tablename__ = "meeting_briefings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(60), nullable=False, default="local-deterministic")
    provider_name: Mapped[str] = mapped_column(String(60), nullable=False, default="local")
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, default="deterministic-rules-v1")
    source_interaction_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    generated_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class RiskAlert(Base, TimestampMixin):
    __tablename__ = "risk_alerts"
    __table_args__ = (
        CheckConstraint("severity IN ('low', 'medium', 'high')", name="ck_risk_alerts_severity"),
        CheckConstraint(
            "indicator_type IN ('heuristic', 'statistical')",
            name="ck_risk_alerts_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    indicator_type: Mapped[str] = mapped_column(String(30), nullable=False, default="heuristic")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ChatSession(Base, TimestampMixin):
    __tablename__ = "chat_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="Deal Intelligence Chat")


class ChatMessage(Base, TimestampMixin):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_messages_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    confirmed_facts: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    recommendations: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    citations: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    mode: Mapped[str] = mapped_column(String(60), nullable=False, default="local-deterministic")
    provider_name: Mapped[str] = mapped_column(String(60), nullable=False, default="local")
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, default="deterministic-rules-v1")
