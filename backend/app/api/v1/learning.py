"""Objection-handling learning analytics router."""
from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.ai.local_provider import CATEGORIES
from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.services.learning_service import get_learning_report

router = APIRouter(prefix="/learning", tags=["learning"])


@router.get("/{category}")
def learning_by_category(
    category: str,
    exclude_deal: int | None = Query(default=None),
    as_of_date: date | None = Query(default=None),
    stage: str | None = Query(default=None),
    industry: str | None = Query(default=None),
    size_band: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if category not in CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Unknown category '{category}'")
    return get_learning_report(
        db=db,
        category=category,
        exclude_deal_id=exclude_deal,
        as_of_date=as_of_date,
        stage=stage,
        industry=industry,
        size_band=size_band,
    )
