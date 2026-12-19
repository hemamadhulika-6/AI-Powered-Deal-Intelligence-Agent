"""Centralized RBAC visibility scoping enforced in SQL queries."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session

from app.db.models import Customer, Deal, User


def team_user_ids(db: Session, manager_id: int) -> list[int]:
    rows = db.scalars(select(User.id).where(User.manager_id == manager_id)).all()
    return list({manager_id, *rows})


def scope_deals_query(stmt: Select, user: User, db: Session) -> Select:
    """Apply role-based ownership filter directly to a SQLAlchemy Deal query."""
    if user.role in ("admin", "viewer"):
        return stmt
    if user.role == "manager":
        ids = team_user_ids(db, user.id)
        return stmt.where(Deal.owner_id.in_(ids))
    # sales_rep
    return stmt.where(Deal.owner_id == user.id)


def scope_customers_query(stmt: Select, user: User, db: Session) -> Select:
    """Apply role-based ownership filter directly to a SQLAlchemy Customer query."""
    if user.role in ("admin", "viewer"):
        return stmt
    if user.role == "manager":
        ids = team_user_ids(db, user.id)
        deal_cust_ids = select(Deal.customer_id).where(Deal.owner_id.in_(ids))
        return stmt.where(or_(Customer.owner_id.in_(ids), Customer.id.in_(deal_cust_ids)))
    deal_cust_ids = select(Deal.customer_id).where(Deal.owner_id == user.id)
    return stmt.where(or_(Customer.owner_id == user.id, Customer.id.in_(deal_cust_ids)))


def authorized_deal_ids(db: Session, user: User) -> list[int]:
    stmt = scope_deals_query(select(Deal.id), user, db)
    return list(db.scalars(stmt).all())


def assert_deal_access(db: Session, deal_id: int, user: User) -> Deal:
    deal = db.get(Deal, deal_id)
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    scoped = db.scalar(scope_deals_query(select(Deal).where(Deal.id == deal_id), user, db))
    if not scoped:
        raise HTTPException(status_code=403, detail="You do not have access to this deal")
    return scoped


def assert_customer_access(db: Session, customer_id: int, user: User) -> Customer:
    cust = db.get(Customer, customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found")
    scoped = db.scalar(scope_customers_query(select(Customer).where(Customer.id == customer_id), user, db))
    if not scoped:
        raise HTTPException(status_code=403, detail="You do not have access to this customer")
    return scoped


def require_write_role(user: User) -> None:
    if user.role == "viewer":
        raise HTTPException(status_code=403, detail="Read-only viewer accounts cannot modify data")
