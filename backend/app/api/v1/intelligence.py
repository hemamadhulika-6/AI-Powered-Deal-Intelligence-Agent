"""Intelligence modules: Briefing (+PDF), Risks, Recovery, Simulator, Stakeholders, Deal DNA."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.graphs.recovery_graph import run_recovery_graph
from app.ai.graphs.risk_graph import run_risk_graph
from app.api.deps import get_current_user, require_non_viewer
from app.db.models import MeetingBriefing, User
from app.db.session import get_db
from app.services.intelligence_service import (
    export_briefing_pdf,
    generate_briefing_payload,
    get_deal_dna,
    get_simulator,
    get_stakeholders_intelligence,
)
from app.services.scope_service import assert_deal_access

router = APIRouter(tags=["intelligence"])


@router.get("/deals/{deal_id}/briefing")
def get_or_generate_briefing(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    latest = db.scalar(
        select(MeetingBriefing)
        .where(MeetingBriefing.deal_id == deal_id)
        .order_by(MeetingBriefing.id.desc())
        .limit(1)
    )
    if latest and latest.content_json:
        data = dict(latest.content_json)
        data["briefing_id"] = latest.id
        return data
    return generate_briefing_payload(db, deal_id, user=user)


@router.post("/deals/{deal_id}/briefing/refresh")
def refresh_briefing(
    deal_id: int,
    user: User = Depends(require_non_viewer),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    return generate_briefing_payload(db, deal_id, user=user)


@router.get("/deals/{deal_id}/briefing/history")
def briefing_history(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    rows = db.scalars(
        select(MeetingBriefing)
        .where(MeetingBriefing.deal_id == deal_id)
        .order_by(MeetingBriefing.id.desc())
    ).all()
    return [
        {
            "id": r.id,
            "deal_id": r.deal_id,
            "generation_mode": r.generation_mode,
            "provider_name": r.provider_name,
            "model_name": r.model_name,
            "source_interaction_ids": r.source_interaction_ids,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/deals/{deal_id}/briefing/export/pdf")
def export_briefing_as_pdf(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    latest = db.scalar(
        select(MeetingBriefing)
        .where(MeetingBriefing.deal_id == deal_id)
        .order_by(MeetingBriefing.id.desc())
        .limit(1)
    )
    if not latest:
        generate_briefing_payload(db, deal_id, user=user)
        latest = db.scalar(
            select(MeetingBriefing)
            .where(MeetingBriefing.deal_id == deal_id)
            .order_by(MeetingBriefing.id.desc())
            .limit(1)
        )
    if not latest:
        raise HTTPException(status_code=404, detail="Briefing not found")
    pdf_bytes = export_briefing_pdf(latest)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="deal-{deal_id}-briefing.pdf"'},
    )


@router.get("/deals/{deal_id}/risks")
def deal_risks(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    return run_risk_graph(db, deal_id)


@router.get("/recovery")
def deal_recovery(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_recovery_graph(db, user)


@router.get("/deals/{deal_id}/simulator")
def deal_simulator(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    return get_simulator(db, deal_id)


@router.get("/deals/{deal_id}/stakeholders")
def deal_stakeholders(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    return get_stakeholders_intelligence(db, deal_id)


@router.get("/deals/{deal_id}/dna")
def deal_dna(
    deal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    return get_deal_dna(db, deal_id)
