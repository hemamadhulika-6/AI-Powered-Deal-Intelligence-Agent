"""Export all ORM models for Alembic and metadata discovery."""
from app.db.models.customer import Contact, Customer
from app.db.models.deal import Deal, DealOutcome, FollowUpTask
from app.db.models.interaction import (
    ExtractedFact,
    Interaction,
    MemoryEmbedding,
    UploadedDocument,
)
from app.db.models.intelligence import (
    ChatMessage,
    ChatSession,
    Competitor,
    MeetingBriefing,
    Objection,
    ObjectionStrategy,
    PricingRecord,
    RiskAlert,
    Stakeholder,
    StrategyOutcome,
)
from app.db.models.system import AuditLog, Notification
from app.db.models.user import User

__all__ = [
    "AuditLog",
    "ChatMessage",
    "ChatSession",
    "Competitor",
    "Contact",
    "Customer",
    "Deal",
    "DealOutcome",
    "ExtractedFact",
    "FollowUpTask",
    "Interaction",
    "MeetingBriefing",
    "MemoryEmbedding",
    "Notification",
    "Objection",
    "ObjectionStrategy",
    "PricingRecord",
    "RiskAlert",
    "Stakeholder",
    "StrategyOutcome",
    "UploadedDocument",
    "User",
]
