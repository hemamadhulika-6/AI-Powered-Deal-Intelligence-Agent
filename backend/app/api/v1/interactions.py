"""Interactions & extracted-fact review router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_non_viewer
from app.db.models import Customer, Deal, ExtractedFact, Interaction, User
from app.db.session import get_db
from app.schemas.intelligence import FactReviewUpdate, InteractionCreate
from app.services.audit_service import log_audit
from app.services.memory_service import ingest_interaction, review_extracted_fact
from app.services.scope_service import assert_deal_access, authorized_deal_ids

router = APIRouter(prefix="/interactions", tags=["interactions"])


@router.get("")
def list_interactions(
    deal_id: int | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    allowed = authorized_deal_ids(db, user)
    if not allowed:
        return []
    stmt = (
        select(Interaction, Deal.name, Customer.name)
        .join(Deal, Deal.id == Interaction.deal_id)
        .join(Customer, Customer.id == Interaction.customer_id)
        .where(Interaction.deal_id.in_(allowed))
    )
    if deal_id is not None:
        assert_deal_access(db, deal_id, user)
        stmt = stmt.where(Interaction.deal_id == deal_id)

    rows = db.execute(stmt.order_by(Interaction.interaction_date.desc(), Interaction.id.desc())).all()
    return [
        {
            "id": i.id,
            "deal_id": i.deal_id,
            "deal_name": dname,
            "customer_id": i.customer_id,
            "customer_name": cname,
            "date": i.interaction_date.isoformat(),
            "source_type": i.source_type,
            "source_name": i.source_name,
            "text_preview": i.raw_text[:220],
            "created_at": i.created_at,
        }
        for i, dname, cname in rows
    ]


@router.post("", status_code=201)
def create_interaction(
    body: InteractionCreate,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    deal = assert_deal_access(db, body.deal_id, user)
    return ingest_interaction(
        db,
        deal=deal,
        interaction_date=body.date,
        source_type=body.source_type,
        source_name=body.source,
        raw_text=body.text,
        user=user,
    )


@router.get("/{interaction_id}")
def get_interaction_detail(
    interaction_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inter = db.get(Interaction, interaction_id)
    if not inter:
        raise HTTPException(status_code=404, detail="Interaction not found")
    assert_deal_access(db, inter.deal_id, user)
    facts = db.scalars(
        select(ExtractedFact).where(ExtractedFact.interaction_id == inter.id).order_by(ExtractedFact.id.asc())
    ).all()
    return {
        "id": inter.id,
        "deal_id": inter.deal_id,
        "customer_id": inter.customer_id,
        "date": inter.interaction_date.isoformat(),
        "source_type": inter.source_type,
        "source_name": inter.source_name,
        "raw_text": inter.raw_text,
        "content_hash": inter.content_hash,
        "extracted_facts": [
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
            for f in facts
        ],
    }


@router.patch("/facts/{fact_id}")
def review_fact(
    fact_id: int,
    body: FactReviewUpdate,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    fact = db.get(ExtractedFact, fact_id)
    if not fact:
        raise HTTPException(status_code=404, detail="Extracted fact not found")
    assert_deal_access(db, fact.deal_id, user)
    updated = review_extracted_fact(
        db,
        fact,
        review_status=body.review_status,
        user=user,
        payload=body.payload,
        evidence_quote=body.evidence_quote,
    )
    return {
        "id": updated.id,
        "review_status": updated.review_status,
        "payload": updated.payload,
        "evidence_quote": updated.evidence_quote,
    }


@router.delete("/{interaction_id}")
def delete_interaction(
    interaction_id: int,
    confirm: bool = Query(default=False),
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    inter = db.get(Interaction, interaction_id)
    if not inter:
        raise HTTPException(status_code=404, detail="Interaction not found")
    assert_deal_access(db, inter.deal_id, user)
    if not confirm:
        raise HTTPException(status_code=400, detail="Pass ?confirm=true to delete this interaction.")
    src = inter.source_name
    did = inter.deal_id
    db.delete(inter)
    log_audit(
        db,
        user=user,
        action="delete_interaction",
        entity="interaction",
        entity_id=interaction_id,
        before_summary={"deal_id": did, "source_name": src},
    )
    db.commit()
    return {"deleted": True, "interaction_id": interaction_id}
