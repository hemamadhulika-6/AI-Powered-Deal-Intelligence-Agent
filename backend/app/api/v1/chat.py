"""Deal-scoped intelligence chat router with sessions, history, and grounded citations."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.graphs.chat_graph import run_chat_graph
from app.api.deps import get_current_user
from app.core.rate_limit import limit_requests
from app.db.models import ChatMessage, ChatSession, User
from app.db.session import get_db
from app.schemas.intelligence import ChatRequest, ChatResponse
from app.services.scope_service import assert_deal_access

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse, dependencies=[Depends(limit_requests("chat"))])
def ask_chat(
    body: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deal = assert_deal_access(db, body.deal_id, user)

    session: ChatSession | None = None
    if body.session_id is not None:
        session = db.get(ChatSession, body.session_id)
        if not session or session.deal_id != deal.id:
            raise HTTPException(status_code=404, detail="Chat session not found for this deal")
    else:
        session = ChatSession(
            deal_id=deal.id,
            user_id=user.id,
            title=body.question[:80],
        )
        db.add(session)
        db.flush()

    prev_msgs = db.scalars(
        select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.id.asc())
    ).all()
    history = [{"role": m.role, "content": m.content} for m in prev_msgs]

    db.add(
        ChatMessage(
            session_id=session.id,
            role="user",
            content=body.question,
            mode="user",
            provider_name="user",
            model_name="user",
        )
    )

    result = run_chat_graph(
        db=db,
        deal_id=deal.id,
        question=body.question,
        history=history,
    )

    db.add(
        ChatMessage(
            session_id=session.id,
            role="assistant",
            content=result["answer"],
            confirmed_facts=result["confirmed_facts"],
            recommendations=result["recommendations"],
            citations=result["citations"],
            mode=result["mode"],
            provider_name=result["provider_name"],
            model_name=result["model_name"],
        )
    )
    db.commit()

    return ChatResponse(session_id=session.id, **result)


@router.get("/sessions")
def list_chat_sessions(
    deal_id: int = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_deal_access(db, deal_id, user)
    sessions = db.scalars(
        select(ChatSession)
        .where(ChatSession.deal_id == deal_id)
        .order_by(ChatSession.id.desc())
    ).all()
    return [
        {
            "id": s.id,
            "deal_id": s.deal_id,
            "title": s.title,
            "created_at": s.created_at,
        }
        for s in sessions
    ]


@router.get("/sessions/{session_id}/messages")
def get_session_messages(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    assert_deal_access(db, session.deal_id, user)
    msgs = db.scalars(
        select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.id.asc())
    ).all()
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "confirmed_facts": m.confirmed_facts,
            "recommendations": m.recommendations,
            "citations": m.citations,
            "mode": m.mode,
            "provider_name": m.provider_name,
            "model_name": m.model_name,
            "created_at": m.created_at,
        }
        for m in msgs
    ]
