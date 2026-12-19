"""Audit logging and notification creation helpers."""
from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.db.models import AuditLog, Notification, User


def log_audit(
    db: Session,
    *,
    user: User | None,
    action: str,
    entity: str,
    entity_id: str | int | None = None,
    before_summary: dict[str, Any] | None = None,
    after_summary: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else None,
        action=action,
        entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None,
        before_summary=before_summary,
        after_summary=after_summary,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    *,
    event_type: str,
    title: str,
    message: str,
    severity: str = "info",
    deal_id: int | None = None,
    user_id: int | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        deal_id=deal_id,
        event_type=event_type,
        title=title[:200],
        message=message,
        severity=severity,
        is_read=False,
    )
    db.add(notif)
    return notif
