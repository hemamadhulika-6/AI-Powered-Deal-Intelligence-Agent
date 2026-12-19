"""Deals CRUD, filtering, outcome updates (updating learning analytics), and follow-up tasks."""
from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_non_viewer
from app.db.models import (
    Customer,
    Deal,
    DealOutcome,
    FollowUpTask,
    Interaction,
    RiskAlert,
    StrategyOutcome,
    User,
)
from app.db.session import get_db
from app.schemas.crm import DealCreate, DealOutcomeUpdate, DealOut, DealUpdate
from app.services.audit_service import create_notification, log_audit
from app.services.scope_service import assert_customer_access, assert_deal_access, scope_deals_query

router = APIRouter(prefix="/deals", tags=["deals"])


def _serialize_deal(db: Session, d: Deal, cust_name: str, owner_name: str | None) -> DealOut:
    inter_cnt = db.scalar(select(func.count(Interaction.id)).where(Interaction.deal_id == d.id)) or 0
    risk_cnt = (
        db.scalar(
            select(func.count(RiskAlert.id)).where(
                RiskAlert.deal_id == d.id, RiskAlert.is_resolved.is_(False)
            )
        )
        or 0
    )
    return DealOut(
        id=d.id,
        customer_id=d.customer_id,
        customer=cust_name,
        name=d.name,
        value=d.value,
        currency=d.currency,
        stage=d.stage,
        expected_close_date=d.expected_close_date,
        probability_estimate=d.probability_estimate,
        owner_id=d.owner_id,
        owner_name=owner_name,
        status=d.status,
        outcome_reason=d.outcome_reason,
        is_demo=d.is_demo,
        interaction_count=int(inter_cnt),
        open_risk_count=int(risk_cnt),
        created_at=d.created_at,
    )


@router.get("", response_model=list[DealOut])
def list_deals(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    stage: str | None = Query(default=None),
    owner_id: int | None = Query(default=None),
    min_value: float | None = Query(default=None),
    max_value: float | None = Query(default=None),
    close_after: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = scope_deals_query(
        select(Deal, Customer.name, User.name)
        .join(Customer, Customer.id == Deal.customer_id)
        .outerjoin(User, User.id == Deal.owner_id),
        user,
        db,
    )
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(Deal.name.ilike(like) | Customer.name.ilike(like))
    if status:
        stmt = stmt.where(Deal.status == status)
    if stage:
        stmt = stmt.where(Deal.stage == stage)
    if owner_id is not None:
        stmt = stmt.where(Deal.owner_id == owner_id)
    if min_value is not None:
        stmt = stmt.where(Deal.value >= min_value)
    if max_value is not None:
        stmt = stmt.where(Deal.value <= max_value)
    if close_after is not None:
        stmt = stmt.where(Deal.expected_close_date >= close_after)

    rows = db.execute(stmt.order_by(Deal.id.asc())).all()
    return [_serialize_deal(db, d, cname, uname) for d, cname, uname in rows]


@router.post("", response_model=DealOut, status_code=201)
def create_deal(
    body: DealCreate,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    cust = assert_customer_access(db, body.customer_id, user)
    owner_id = body.owner_id if (body.owner_id and user.role in ("admin", "manager")) else user.id
    d = Deal(
        customer_id=cust.id,
        name=body.name.strip(),
        value=body.value,
        currency=body.currency.upper(),
        stage=body.stage,
        expected_close_date=body.expected_close_date,
        probability_estimate=body.probability_estimate,
        owner_id=owner_id,
        status="active",
        is_demo=False,
    )
    db.add(d)
    db.flush()
    log_audit(
        db,
        user=user,
        action="create_deal",
        entity="deal",
        entity_id=d.id,
        after_summary={"name": d.name, "customer_id": d.customer_id, "value": d.value},
    )
    db.commit()
    db.refresh(d)
    owner = db.get(User, d.owner_id) if d.owner_id else None
    return _serialize_deal(db, d, cust.name, owner.name if owner else None)


@router.get("/{deal_id}", response_model=DealOut)
def get_deal(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    d = assert_deal_access(db, deal_id, user)
    cust = db.get(Customer, d.customer_id)
    owner = db.get(User, d.owner_id) if d.owner_id else None
    return _serialize_deal(db, d, cust.name if cust else "", owner.name if owner else None)


@router.patch("/{deal_id}", response_model=DealOut)
def update_deal(
    deal_id: int,
    body: DealUpdate,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    d = assert_deal_access(db, deal_id, user)
    before = {"name": d.name, "stage": d.stage, "value": d.value}
    for field in ("name", "value", "currency", "stage", "expected_close_date", "probability_estimate"):
        val = getattr(body, field)
        if val is not None:
            setattr(d, field, val.strip() if isinstance(val, str) else val)
    if body.owner_id is not None and user.role in ("admin", "manager"):
        d.owner_id = body.owner_id

    log_audit(
        db,
        user=user,
        action="update_deal",
        entity="deal",
        entity_id=d.id,
        before_summary=before,
        after_summary={"name": d.name, "stage": d.stage, "value": d.value},
    )
    db.commit()
    db.refresh(d)
    cust = db.get(Customer, d.customer_id)
    owner = db.get(User, d.owner_id) if d.owner_id else None
    return _serialize_deal(db, d, cust.name if cust else "", owner.name if owner else None)


@router.put("/{deal_id}/outcome")
def update_deal_outcome(
    deal_id: int,
    body: DealOutcomeUpdate,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    d = assert_deal_access(db, deal_id, user)
    prev = d.status
    d.status = body.status
    if body.reason is not None:
        d.outcome_reason = body.reason
    if body.status == "won":
        d.stage = "closed_won"
    elif body.status == "lost":
        d.stage = "closed_lost"

    db.add(
        DealOutcome(
            deal_id=d.id,
            previous_status=prev,
            new_status=body.status,
            reason=body.reason,
            changed_by=user.id,
        )
    )
    # Update strategy outcome snapshots so outcome change immediately propagates
    for so in db.scalars(select(StrategyOutcome).where(StrategyOutcome.deal_id == d.id)).all():
        so.deal_status_at_record = body.status

    create_notification(
        db,
        event_type="outcome_changed",
        title=f"Deal outcome updated: {d.name} -> {body.status.upper()}",
        message=f"Status changed from {prev} to {body.status}." + (f" Reason: {body.reason}" if body.reason else ""),
        severity="info" if body.status == "won" else "medium",
        deal_id=d.id,
        user_id=d.owner_id,
    )
    log_audit(
        db,
        user=user,
        action="update_deal_outcome",
        entity="deal",
        entity_id=d.id,
        before_summary={"status": prev},
        after_summary={"status": body.status, "reason": body.reason},
    )
    db.commit()
    return {"deal_id": d.id, "previous_status": prev, "status": d.status, "reason": d.outcome_reason}


@router.delete("/{deal_id}")
def delete_deal(
    deal_id: int,
    confirm: bool = Query(default=False),
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    d = assert_deal_access(db, deal_id, user)
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="Delete confirmation required: pass ?confirm=true to delete this deal.",
        )
    name = d.name
    db.delete(d)
    log_audit(
        db,
        user=user,
        action="delete_deal",
        entity="deal",
        entity_id=deal_id,
        before_summary={"name": name},
    )
    db.commit()
    return {"deleted": True, "deal_id": deal_id}


@router.get("/{deal_id}/tasks")
def list_deal_tasks(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    tasks = db.scalars(select(FollowUpTask).where(FollowUpTask.deal_id == deal_id).order_by(FollowUpTask.id.asc())).all()
    return [
        {
            "id": t.id,
            "deal_id": t.deal_id,
            "title": t.title,
            "owner_role": t.owner_role,
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "status": t.status,
            "is_missed": t.is_missed,
            "source_quote": t.source_quote,
        }
        for t in tasks
    ]


@router.patch("/{deal_id}/tasks/{task_id}")
def update_task_status(
    deal_id: int,
    task_id: int,
    status: str = Query(..., pattern="^(open|completed|overdue)$"),
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    task = db.get(FollowUpTask, task_id)
    if not task or task.deal_id != deal_id:
        raise HTTPException(status_code=404, detail="Task not found")
    task.status = status
    task.is_missed = status == "overdue"
    db.commit()
    return {"id": task.id, "status": task.status}
