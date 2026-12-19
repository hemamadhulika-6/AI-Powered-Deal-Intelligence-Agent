"""Deal, DealOutcome, and FollowUpTask models."""
from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow


class Deal(Base, TimestampMixin):
    __tablename__ = "deals"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'won', 'lost')", name="ck_deals_status"),
        CheckConstraint("value IS NULL OR value >= 0", name="ck_deals_value_nonneg"),
        CheckConstraint(
            "probability_estimate IS NULL OR (probability_estimate >= 0 AND probability_estimate <= 1)",
            name="ck_deals_prob_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(250), nullable=False, index=True)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    stage: Mapped[str] = mapped_column(String(60), nullable=False, default="discovery", index=True)
    expected_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Clearly a heuristic estimate, never a validated statistical prediction
    probability_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    owner_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", index=True)
    outcome_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="deals")


class DealOutcome(Base, TimestampMixin):
    __tablename__ = "deal_outcomes"
    __table_args__ = (
        CheckConstraint("new_status IN ('active', 'won', 'lost')", name="ck_deal_outcomes_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FollowUpTask(Base, TimestampMixin):
    __tablename__ = "follow_up_tasks"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'completed', 'overdue')", name="ck_followup_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interaction_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("interactions.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    owner_role: Mapped[str | None] = mapped_column(String(120), nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    is_missed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_quote: Mapped[str | None] = mapped_column(Text, nullable=True)
