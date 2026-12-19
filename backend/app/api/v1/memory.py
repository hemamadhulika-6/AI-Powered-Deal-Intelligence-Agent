"""Deal memory chronological timeline and scoped semantic/lexical search router."""
from __future__ import annotations

from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import ExtractedFact, Interaction, User
from app.db.session import get_db
from app.services.retrieval_service import search_memory
from app.services.scope_service import assert_customer_access, assert_deal_access

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("/search")
def memory_search(
    q: str = Query(..., min_length=1, max_length=500),
    customer_id: int | None = Query(default=None),
    deal_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    fact_type: str | None = Query(default=None),
    limit: int = Query(default=8, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if deal_id is not None:
        assert_deal_access(db, deal_id, user)
    if customer_id is not None:
        assert_customer_access(db, customer_id, user)
    return search_memory(
        db,
        user,
        q,
        customer_id=customer_id,
        deal_id=deal_id,
        date_from=date_from,
        date_to=date_to,
        fact_type=fact_type,
        limit=limit,
    )


@router.get("/deals/{deal_id}/timeline")
def deal_timeline(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    interactions = db.scalars(
        select(Interaction).where(Interaction.deal_id == deal_id).order_by(Interaction.interaction_date.asc(), Interaction.id.asc())
    ).all()
    facts = db.scalars(
        select(ExtractedFact).where(ExtractedFact.deal_id == deal_id).order_by(ExtractedFact.id.asc())
    ).all()
    facts_by_inter: dict[int, list[dict]] = {}
    for f in facts:
        facts_by_inter.setdefault(f.interaction_id, []).append(
            {
                "id": f.id,
                "fact_type": f.fact_type,
                "payload": f.payload,
                "confidence": f.confidence,
                "uncertainty_note": f.uncertainty_note,
                "evidence_quote": f.evidence_quote,
                "review_status": f.review_status,
                "extraction_mode": f.extraction_mode,
            }
        )

    return [
        {
            "id": i.id,
            "deal_id": i.deal_id,
            "date": i.interaction_date.isoformat(),
            "source_type": i.source_type,
            "source": i.source_name,
            "source_name": i.source_name,
            "text": i.raw_text,
            "facts": facts_by_inter.get(i.id, []),
        }
        for i in interactions
    ]
