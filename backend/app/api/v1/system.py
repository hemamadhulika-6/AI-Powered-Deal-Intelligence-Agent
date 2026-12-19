"""Notifications, audit logs, system status, provider test, and global search router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.provider import get_ai_providers
from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.db.models import AuditLog, Customer, Deal, Interaction, Notification, User
from app.db.session import detect_vector_support, get_db
from app.services.scope_service import authorized_deal_ids, scope_customers_query, scope_deals_query

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    vec = detect_vector_support(db)
    chat_model, _ = get_ai_providers()
    return {
        "status": "ok",
        "ai_mode": chat_model.metadata.mode,
        "provider": chat_model.metadata.provider_name,
        "database_backend": vec["database_backend"],
        "vector_search_enabled": vec["vector_search_enabled"],
    }


@router.get("/system/status")
def system_status(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vec = detect_vector_support(db)
    chat_model, embed_model = get_ai_providers()
    azure_ok = bool(
        settings.AZURE_AI_FOUNDRY_ENDPOINT
        and (settings.AZURE_AI_FOUNDRY_API_KEY or settings.AZURE_USE_ENTRA_AUTH)
        and settings.AZURE_CHAT_DEPLOYMENT
    )
    oai_ok = bool(
        settings.OPENAI_COMPATIBLE_BASE_URL
        and settings.OPENAI_COMPATIBLE_API_KEY
        and settings.OPENAI_COMPATIBLE_MODEL
    )
    return {
        "app_env": settings.APP_ENV,
        "demo_mode": settings.DEMO_MODE,
        "ai_provider_configured": settings.AI_PROVIDER,
        "external_provider_ready": (
            azure_ok if settings.AI_PROVIDER == "azure_foundry"
            else (oai_ok if settings.AI_PROVIDER == "openai_compatible" else False)
        ),
        "ai_mode": chat_model.metadata.mode,
        "model_name": chat_model.metadata.model_name,
        "embedding_model": embed_model.model_name,
        "embedding_dim": settings.EMBEDDING_DIM,
        "is_fallback": chat_model.metadata.is_fallback,
        "database_backend": vec["database_backend"],
        "vector_search_enabled": vec["vector_search_enabled"],
        "retrieval_mode": vec["retrieval_mode"],
        "vector_status_message": vec["status_message"],
        "config_warnings": settings.config_warnings,
    }


@router.post("/system/test-provider")
def test_provider(admin: User = Depends(require_roles("admin", "manager", "sales_rep"))):
    if settings.AI_PROVIDER == "local":
        return {
            "ok": True,
            "provider": "local",
            "mode": "local-deterministic",
            "message": "Local deterministic mode active (no external LLM credentials configured).",
        }
    chat_model, _ = get_ai_providers()
    ok, msg = chat_model.health_check()
    return {
        "ok": ok,
        "provider": chat_model.metadata.provider_name,
        "mode": chat_model.metadata.mode,
        "message": msg,
    }


@router.get("/notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Notification)
    if user.role not in ("admin", "manager"):
        stmt = stmt.where((Notification.user_id == user.id) | (Notification.user_id.is_(None)))
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = db.scalars(stmt.order_by(Notification.id.desc()).limit(50)).all()
    return [
        {
            "id": n.id,
            "deal_id": n.deal_id,
            "event_type": n.event_type,
            "title": n.title,
            "message": n.message,
            "severity": n.severity,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in rows
    ]


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, notification_id)
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    if user.role not in ("admin", "manager") and notif.user_id not in (None, user.id):
        raise HTTPException(status_code=403, detail="Cannot modify another user's notification")
    notif.is_read = True
    db.commit()
    return {"id": notif.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Notification).where(Notification.is_read.is_(False))
    if user.role not in ("admin", "manager"):
        stmt = stmt.where((Notification.user_id == user.id) | (Notification.user_id.is_(None)))
    for n in db.scalars(stmt).all():
        n.is_read = True
    db.commit()
    return {"status": "ok"}


@router.get("/audit")
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
    return [
        {
            "id": a.id,
            "user_id": a.user_id,
            "user_email": a.user_email,
            "action": a.action,
            "entity": a.entity,
            "entity_id": a.entity_id,
            "before_summary": a.before_summary,
            "after_summary": a.after_summary,
            "ip_address": a.ip_address,
            "created_at": a.created_at,
        }
        for a in rows
    ]


@router.get("/search")
def global_search(
    q: str = Query(..., min_length=1, max_length=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    like = f"%{q.strip()}%"
    customers = db.scalars(
        scope_customers_query(select(Customer).where(Customer.name.ilike(like) | Customer.industry.ilike(like)), user, db).limit(8)
    ).all()
    deals = db.scalars(
        scope_deals_query(select(Deal).where(Deal.name.ilike(like) | Deal.stage.ilike(like)), user, db).limit(8)
    ).all()
    allowed_deals = authorized_deal_ids(db, user)
    interactions = (
        db.scalars(
            select(Interaction)
            .where(
                Interaction.deal_id.in_(allowed_deals),
                or_(Interaction.raw_text.ilike(like), Interaction.source_name.ilike(like)),
            )
            .order_by(Interaction.interaction_date.desc())
            .limit(8)
        ).all()
        if allowed_deals
        else []
    )
    return {
        "query": q,
        "customers": [{"id": c.id, "name": c.name, "industry": c.industry} for c in customers],
        "deals": [{"id": d.id, "name": d.name, "status": d.status, "stage": d.stage} for d in deals],
        "interactions": [
            {
                "id": i.id,
                "deal_id": i.deal_id,
                "date": i.interaction_date.isoformat(),
                "source_name": i.source_name,
                "snippet": i.raw_text[:180],
            }
            for i in interactions
        ],
    }
