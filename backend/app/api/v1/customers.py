"""Customers & contacts router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_non_viewer
from app.db.models import Contact, Customer, Deal, User
from app.db.session import get_db
from app.schemas.crm import ContactCreate, ContactOut, CustomerCreate, CustomerOut, CustomerUpdate
from app.services.audit_service import log_audit
from app.services.scope_service import assert_customer_access, scope_customers_query, scope_deals_query

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=list[CustomerOut])
def list_customers(
    q: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = scope_customers_query(select(Customer), user, db).order_by(Customer.id.asc())
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(Customer.name.ilike(like) | Customer.industry.ilike(like))
    customers = db.scalars(stmt).all()

    deal_counts = dict(
        db.execute(
            scope_deals_query(select(Deal.customer_id, func.count(Deal.id)), user, db).group_by(Deal.customer_id)
        ).all()
    )
    return [
        CustomerOut(
            id=c.id,
            name=c.name,
            industry=c.industry,
            size_band=c.size_band,
            website=c.website,
            notes=c.notes,
            is_demo=c.is_demo,
            owner_id=c.owner_id,
            deal_count=int(deal_counts.get(c.id, 0)),
            created_at=c.created_at,
        )
        for c in customers
    ]


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(
    body: CustomerCreate,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Customer).where(Customer.name == body.name.strip())):
        raise HTTPException(status_code=409, detail="Customer with this name already exists")
    cust = Customer(
        name=body.name.strip(),
        industry=body.industry,
        size_band=body.size_band,
        website=body.website,
        notes=body.notes,
        is_demo=False,
        owner_id=user.id,
    )
    db.add(cust)
    db.flush()
    log_audit(
        db,
        user=user,
        action="create_customer",
        entity="customer",
        entity_id=cust.id,
        after_summary={"name": cust.name},
    )
    db.commit()
    db.refresh(cust)
    return CustomerOut(
        id=cust.id,
        name=cust.name,
        industry=cust.industry,
        size_band=cust.size_band,
        website=cust.website,
        notes=cust.notes,
        is_demo=cust.is_demo,
        owner_id=cust.owner_id,
        deal_count=0,
        created_at=cust.created_at,
    )


@router.get("/{customer_id}")
def get_customer_detail(
    customer_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cust = assert_customer_access(db, customer_id, user)
    contacts = db.scalars(select(Contact).where(Contact.customer_id == cust.id).order_by(Contact.id.asc())).all()
    deals = db.scalars(
        scope_deals_query(select(Deal).where(Deal.customer_id == cust.id), user, db).order_by(Deal.id.asc())
    ).all()
    return {
        "customer": CustomerOut(
            id=cust.id,
            name=cust.name,
            industry=cust.industry,
            size_band=cust.size_band,
            website=cust.website,
            notes=cust.notes,
            is_demo=cust.is_demo,
            owner_id=cust.owner_id,
            deal_count=len(deals),
            created_at=cust.created_at,
        ),
        "contacts": [ContactOut.model_validate(c) for c in contacts],
        "deals": [
            {
                "id": d.id,
                "name": d.name,
                "value": d.value,
                "currency": d.currency,
                "stage": d.stage,
                "status": d.status,
            }
            for d in deals
        ],
    }


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    body: CustomerUpdate,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    cust = assert_customer_access(db, customer_id, user)
    before = {"name": cust.name, "industry": cust.industry}
    for field in ("name", "industry", "size_band", "website", "notes"):
        val = getattr(body, field)
        if val is not None:
            setattr(cust, field, val.strip() if isinstance(val, str) else val)
    log_audit(
        db,
        user=user,
        action="update_customer",
        entity="customer",
        entity_id=cust.id,
        before_summary=before,
        after_summary={"name": cust.name, "industry": cust.industry},
    )
    db.commit()
    db.refresh(cust)
    return CustomerOut(
        id=cust.id,
        name=cust.name,
        industry=cust.industry,
        size_band=cust.size_band,
        website=cust.website,
        notes=cust.notes,
        is_demo=cust.is_demo,
        owner_id=cust.owner_id,
        deal_count=db.scalar(select(func.count(Deal.id)).where(Deal.customer_id == cust.id)) or 0,
        created_at=cust.created_at,
    )


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: int,
    confirm: bool = Query(default=False),
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    cust = assert_customer_access(db, customer_id, user)
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="Delete confirmation required: pass ?confirm=true to delete this customer.",
        )
    name = cust.name
    db.delete(cust)
    log_audit(
        db,
        user=user,
        action="delete_customer",
        entity="customer",
        entity_id=customer_id,
        before_summary={"name": name},
    )
    db.commit()
    return {"deleted": True, "customer_id": customer_id}


@router.post("/{customer_id}/contacts", response_model=ContactOut, status_code=201)
def add_contact(
    customer_id: int,
    body: ContactCreate,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    cust = assert_customer_access(db, customer_id, user)
    c = Contact(
        customer_id=cust.id,
        name=body.name,
        email=body.email,
        role=body.role,
        phone=body.phone,
        notes=body.notes,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return ContactOut.model_validate(c)
