"""Customer, Contact, and Deal schemas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field

DealStatus = Literal["active", "won", "lost"]


class ContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    email: EmailStr | None = None
    role: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=60)
    notes: str | None = Field(default=None, max_length=2000)


class ContactOut(BaseModel):
    id: int
    customer_id: int
    name: str
    email: str | None = None
    role: str | None = None
    phone: str | None = None
    notes: str | None = None

    model_config = {"from_attributes": True}


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    size_band: str | None = Field(default=None, max_length=60)
    website: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=4000)


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    size_band: str | None = Field(default=None, max_length=60)
    website: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=4000)


class CustomerOut(BaseModel):
    id: int
    name: str
    industry: str | None = None
    size_band: str | None = None
    website: str | None = None
    notes: str | None = None
    is_demo: bool
    owner_id: int | None = None
    deal_count: int = 0
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class DealCreate(BaseModel):
    customer_id: int
    name: str = Field(min_length=1, max_length=250)
    value: float | None = Field(default=None, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    stage: str = Field(default="discovery", min_length=1, max_length=60)
    expected_close_date: date | None = None
    probability_estimate: float | None = Field(default=None, ge=0.0, le=1.0)
    owner_id: int | None = None


class DealUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=250)
    value: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=10)
    stage: str | None = Field(default=None, min_length=1, max_length=60)
    expected_close_date: date | None = None
    probability_estimate: float | None = Field(default=None, ge=0.0, le=1.0)
    owner_id: int | None = None


class DealOutcomeUpdate(BaseModel):
    status: DealStatus
    reason: str | None = Field(default=None, max_length=2000)


class DealOut(BaseModel):
    id: int
    customer_id: int
    customer: str
    name: str
    value: float | None = None
    currency: str
    stage: str
    expected_close_date: date | None = None
    probability_estimate: float | None = None
    probability_note: str = "Heuristic estimate only (not a statistical forecast)"
    owner_id: int | None = None
    owner_name: str | None = None
    status: DealStatus
    outcome_reason: str | None = None
    is_demo: bool
    interaction_count: int = 0
    open_risk_count: int = 0
    created_at: datetime | None = None

    model_config = {"from_attributes": True}
