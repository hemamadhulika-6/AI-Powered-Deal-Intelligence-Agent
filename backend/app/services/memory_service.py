"""Interaction ingestion, extraction persistence, fact review, and memory helpers."""
from __future__ import annotations

import hashlib
from datetime import date, datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.provider import ChatModel, EmbeddingModel, get_ai_providers
from app.ai.sanitizer import detect_injection_attempts, verify_evidence_quote
from app.db.models import (
    Competitor,
    Deal,
    ExtractedFact,
    FollowUpTask,
    Interaction,
    Objection,
    PricingRecord,
    RiskAlert,
    Stakeholder,
    StrategyOutcome,
    User,
)
from app.schemas.intelligence import StructuredExtractionResult
from app.services.audit_service import create_notification, log_audit
from app.services.retrieval_service import index_interaction_embeddings


def compute_content_hash(deal_id: int, raw_text: str) -> str:
    return hashlib.sha256(f"{deal_id}|{raw_text}".encode("utf-8")).hexdigest()


def run_extraction_with_verification(
    raw_text: str,
    source_name: str,
    default_date: str,
    chat_model: ChatModel | None = None,
) -> tuple[StructuredExtractionResult, str]:
    """Run ExtractionGraph and verify every evidence quote appears in raw_text."""
    from app.ai.graphs.extraction_graph import run_extraction_graph

    return run_extraction_graph(
        raw_text=raw_text,
        source_name=source_name,
        default_date=default_date,
        chat_model=chat_model,
    )


def ingest_interaction(
    db: Session,
    *,
    deal: Deal,
    interaction_date: date,
    source_type: str,
    source_name: str,
    raw_text: str,
    user: User | None = None,
    chat_model: ChatModel | None = None,
    embed_model: EmbeddingModel | None = None,
) -> dict:
    """
    Persist a deal interaction with sha256 deduplication, structured extraction,
    quote verification, embeddings, and notifications.
    """
    content_hash = compute_content_hash(deal.id, raw_text)
    existing = db.scalar(
        select(Interaction).where(
            Interaction.deal_id == deal.id,
            Interaction.content_hash == content_hash,
        )
    )
    if existing:
        return {
            "duplicate": True,
            "interaction_id": existing.id,
            "extracted": [],
            "message": "Duplicate content detected for this deal; skipped re-ingestion.",
        }

    interaction = Interaction(
        deal_id=deal.id,
        customer_id=deal.customer_id,
        interaction_date=interaction_date,
        source_type=source_type,
        source_name=source_name,
        raw_text=raw_text,
        content_hash=content_hash,
        created_by=user.id if user else None,
    )
    db.add(interaction)
    db.flush()

    if chat_model is None or embed_model is None:
        cm, em = get_ai_providers()
        chat_model = chat_model or cm
        embed_model = embed_model or em

    extraction, mode_used = run_extraction_with_verification(
        raw_text=raw_text,
        source_name=source_name,
        default_date=interaction_date.isoformat(),
        chat_model=chat_model,
    )

    extraction_mode_db = "llm" if mode_used.startswith("llm:") else "deterministic"
    injection_hits = detect_injection_attempts(raw_text)

    legacy_extracted: list[dict] = []
    # 1. Objections & StrategyOutcomes
    for obj_item in extraction.objections:
        quote_ok = verify_evidence_quote(obj_item.quote, raw_text)
        if not quote_ok:
            continue
        obj = Objection(
            deal_id=deal.id,
            interaction_id=interaction.id,
            category=obj_item.category,
            severity=obj_item.severity,
            quote=obj_item.quote,
            response=obj_item.response,
            strategy=obj_item.strategy,
            detail=obj_item.detail,
            evidence_source=f"[{interaction_date.isoformat()} · {source_name}]",
            review_status="pending",
        )
        db.add(obj)
        db.flush()

        if obj_item.strategy:
            db.add(
                StrategyOutcome(
                    deal_id=deal.id,
                    objection_id=obj.id,
                    strategy_name=obj_item.strategy,
                    category=obj_item.category,
                    deal_status_at_record=deal.status,
                )
            )
        db.add(
            ExtractedFact(
                interaction_id=interaction.id,
                deal_id=deal.id,
                customer_id=deal.customer_id,
                fact_type="objection",
                payload=obj_item.model_dump(),
                confidence=0.85 if extraction_mode_db == "llm" else 0.78,
                uncertainty_note="Pending human review" if not injection_hits else "Prompt-injection text neutralized during parsing",
                evidence_quote=obj_item.quote,
                review_status="pending",
                extraction_mode=extraction_mode_db,
            )
        )
        legacy_extracted.append(
            {
                "category": obj.category,
                "quote": obj.quote,
                "response": obj.response,
                "strategy": obj.strategy,
                "detail": obj.detail,
            }
        )

    # 2. Competitors
    for comp in extraction.competitors:
        db.add(
            Competitor(
                deal_id=deal.id,
                interaction_id=interaction.id,
                name=comp.name,
                context_quote=comp.context_quote,
                positioning_note=comp.positioning_note,
            )
        )
        db.add(
            ExtractedFact(
                interaction_id=interaction.id,
                deal_id=deal.id,
                customer_id=deal.customer_id,
                fact_type="competitor",
                payload=comp.model_dump(),
                confidence=0.82,
                evidence_quote=comp.context_quote,
                review_status="pending",
                extraction_mode=extraction_mode_db,
            )
        )

    # 3. Pricing records (amount stays None when unknown, never 0)
    for pr in extraction.pricing:
        db.add(
            PricingRecord(
                deal_id=deal.id,
                interaction_id=interaction.id,
                amount=pr.amount,
                currency=pr.currency,
                context=pr.context,
                discount_requested=pr.discount_requested,
            )
        )
        db.add(
            ExtractedFact(
                interaction_id=interaction.id,
                deal_id=deal.id,
                customer_id=deal.customer_id,
                fact_type="pricing",
                payload=pr.model_dump(),
                confidence=0.8,
                evidence_quote=pr.context,
                review_status="pending",
                extraction_mode=extraction_mode_db,
            )
        )

    # 4. Stakeholders (upsert per role on the deal)
    for st in extraction.stakeholders:
        existing_st = db.scalar(
            select(Stakeholder).where(
                Stakeholder.deal_id == deal.id,
                Stakeholder.role == st.role,
            )
        )
        mention_str = f"[{interaction_date.isoformat()} · {source_name}] {st.evidence_quote[:160]}"
        if existing_st:
            existing_st.concerns = sorted(set(existing_st.concerns or []) | set(st.concerns))
            existing_st.pending_approval = bool(existing_st.pending_approval or st.pending_approval)
            mentions = list(existing_st.mentions or [])
            if mention_str not in mentions:
                mentions.append(mention_str)
            existing_st.mentions = mentions
        else:
            db.add(
                Stakeholder(
                    deal_id=deal.id,
                    interaction_id=interaction.id,
                    name=st.name,
                    role=st.role,
                    influence=st.influence,
                    decision_role=st.decision_role,
                    concerns=st.concerns,
                    pending_approval=st.pending_approval,
                    mentions=[mention_str],
                )
            )

    # 5. Follow-up tasks
    for fu in extraction.follow_ups:
        due_dt = None
        if fu.due_date:
            try:
                due_dt = date.fromisoformat(fu.due_date)
            except ValueError:
                due_dt = None
        db.add(
            FollowUpTask(
                deal_id=deal.id,
                interaction_id=interaction.id,
                title=fu.title,
                owner_role=fu.owner_role,
                due_date=due_dt,
                status="overdue" if fu.is_missed else "open",
                is_missed=fu.is_missed,
                source_quote=fu.source_quote,
            )
        )

    # 6. Additional extracted fact categories (requirements, preferences, budget, decisions, negotiation, stage, sentiment)
    list_fact_types = [
        ("budget_signal", extraction.budget_signals),
        ("requirement", extraction.requirements),
        ("product_preference", extraction.product_preferences),
        ("negotiation_detail", extraction.negotiation_details),
        ("decision", extraction.decisions),
        ("promised_action", extraction.promised_actions),
        ("stage_change", extraction.stage_changes),
    ]
    for ftype, items in list_fact_types:
        for item_text in items:
            if verify_evidence_quote(item_text, raw_text):
                db.add(
                    ExtractedFact(
                        interaction_id=interaction.id,
                        deal_id=deal.id,
                        customer_id=deal.customer_id,
                        fact_type=ftype,
                        payload={"text": item_text},
                        confidence=0.75,
                        evidence_quote=item_text,
                        review_status="pending",
                        extraction_mode=extraction_mode_db,
                    )
                )

    db.add(
        ExtractedFact(
            interaction_id=interaction.id,
            deal_id=deal.id,
            customer_id=deal.customer_id,
            fact_type="sentiment",
            payload={
                "sentiment": extraction.sentiment,
                "interest_level": extraction.interest_level,
                "uncertainty": extraction.sentiment_uncertainty,
            },
            confidence=0.45,
            uncertainty_note=extraction.sentiment_uncertainty,
            evidence_quote=raw_text[:200],
            review_status="pending",
            extraction_mode=extraction_mode_db,
        )
    )

    # 7. Index embeddings
    chunk_count = index_interaction_embeddings(db, interaction, embed_model=embed_model)

    # 8. Refresh heuristic RiskAlert rows & emit notifications for high-severity risks
    from app.services.intelligence_service import refresh_deal_risk_alerts

    high_risks = refresh_deal_risk_alerts(db, deal.id)
    create_notification(
        db,
        event_type="interaction_processed",
        title=f"Processed interaction for {deal.name}",
        message=f"Ingested '{source_name}' ({interaction_date.isoformat()}) with {len(legacy_extracted)} objection(s).",
        severity="info",
        deal_id=deal.id,
        user_id=deal.owner_id,
    )
    for hr in high_risks:
        create_notification(
            db,
            event_type="high_severity_risk",
            title=f"High-severity risk on {deal.name}: {hr['category']}",
            message=hr["explanation"],
            severity="high",
            deal_id=deal.id,
            user_id=deal.owner_id,
        )

    if user:
        log_audit(
            db,
            user=user,
            action="ingest_interaction",
            entity="interaction",
            entity_id=interaction.id,
            after_summary={
                "deal_id": deal.id,
                "source_name": source_name,
                "objection_count": len(legacy_extracted),
                "mode": mode_used,
                "injection_flags": len(injection_hits),
            },
        )

    db.commit()
    return {
        "duplicate": False,
        "interaction_id": interaction.id,
        "extraction_mode": mode_used,
        "chunks_indexed": chunk_count,
        "injection_attempts_neutralized": len(injection_hits),
        "extracted": legacy_extracted,
        "structured": extraction.model_dump(),
    }


def review_extracted_fact(
    db: Session,
    fact: ExtractedFact,
    *,
    review_status: str,
    user: User,
    payload: dict | None = None,
    evidence_quote: str | None = None,
) -> ExtractedFact:
    before = {"review_status": fact.review_status, "payload": fact.payload}
    fact.review_status = review_status
    if payload is not None:
        fact.payload = payload
    if evidence_quote is not None:
        fact.evidence_quote = evidence_quote
    fact.reviewed_by = user.id
    fact.reviewed_at = datetime.now(timezone.utc)

    # Keep linked Objection table synced when reviewing objection facts
    if fact.fact_type == "objection":
        linked_objs = db.scalars(
            select(Objection).where(
                Objection.interaction_id == fact.interaction_id,
                Objection.quote == before["payload"].get("quote", fact.evidence_quote),
            )
        ).all()
        for obj in linked_objs:
            obj.review_status = review_status
            if payload and "strategy" in payload:
                obj.strategy = payload["strategy"]
            if payload and "category" in payload:
                obj.category = payload["category"]

    log_audit(
        db,
        user=user,
        action="review_extracted_fact",
        entity="extracted_fact",
        entity_id=fact.id,
        before_summary=before,
        after_summary={"review_status": fact.review_status, "payload": fact.payload},
    )
    db.commit()
    db.refresh(fact)
    return fact
