"""Deal intelligence services: Risks, 13-section Briefing + PDF, Recovery, Simulator, Stakeholders, DNA."""
from __future__ import annotations

import collections
import io
from datetime import date, datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.local_provider import CATEGORIES, STRATEGY_RECOMMENDATIONS
from app.ai.provider import ChatModel, get_ai_providers
from app.db.models import (
    Competitor,
    Customer,
    Deal,
    ExtractedFact,
    FollowUpTask,
    Interaction,
    MeetingBriefing,
    Objection,
    PricingRecord,
    RiskAlert,
    Stakeholder,
    User,
)
from app.services.learning_service import compute_learning_for_category
from app.services.scope_service import authorized_deal_ids


def _cite(inter: Interaction) -> str:
    return f"[{inter.interaction_date.isoformat()} · {inter.source_name}]"


def _deal_objections_with_interactions(db: Session, deal_id: int) -> list[tuple[Objection, Interaction]]:
    stmt = (
        select(Objection, Interaction)
        .join(Interaction, Interaction.id == Objection.interaction_id)
        .where(Objection.deal_id == deal_id, Objection.review_status != "rejected")
        .order_by(Interaction.interaction_date.asc(), Objection.id.asc())
    )
    return list(db.execute(stmt).all())


def compute_deal_risks(db: Session, deal_id: int) -> dict:
    """Compute explainable heuristic risk indicators + optional statistical note."""
    obj_rows = _deal_objections_with_interactions(db, deal_id)
    by_cat: dict[str, list[tuple[Objection, Interaction]]] = collections.defaultdict(list)
    for obj, inter in obj_rows:
        by_cat[obj.category].append((obj, inter))

    risks: list[dict] = []
    for cat, items in by_cat.items():
        if len(items) >= 2 or cat == "approval":
            sev = "high" if len(items) >= 3 or (cat == "approval" and len(items) >= 1 and any("pending" in o.quote.lower() for o, _ in items)) else "medium"
            if cat == "approval" and len(items) < 3:
                # Preserve original severity rule: high if >= 3, medium otherwise
                sev = "high" if len(items) >= 3 else "medium"
            action = {
                "pricing": "Anchor conversation on measurable ROI and total cost of ownership; avoid reactive discounting.",
                "security": "Share verified SOC 2 / ISO 27001 / data residency documentation and schedule technical security review.",
                "competitor": "Deliver an objective side-by-side capability comparison focused on customer requirements.",
                "approval": "Identify the final approver and schedule an executive alignment call before target close.",
            }.get(cat, f"Address recurring '{cat}' concern directly in the next call.")
            risks.append(
                {
                    "category": cat,
                    "severity": sev,
                    "type": "heuristic (not a validated prediction)",
                    "indicator_type": "heuristic",
                    "title": f"Recurring or blocking {cat} concern",
                    "evidence": [f"{_cite(inter)} {obj.quote}" for obj, inter in items],
                    "explanation": (
                        f"'{cat}' raised {len(items)} time(s) in this deal."
                        + (" A decision-maker approval is pending." if cat == "approval" else "")
                    ),
                    "recommended_action": action,
                }
            )

    # Check unresolved security concern even if raised once
    if "security" in by_cat and len(by_cat["security"]) == 1:
        obj, inter = by_cat["security"][0]
        if not obj.response or "soc 2" not in (obj.response or "").lower():
            risks.append(
                {
                    "category": "security_unanswered",
                    "severity": "medium",
                    "type": "heuristic (not a validated prediction)",
                    "indicator_type": "heuristic",
                    "title": "Unresolved security concern",
                    "evidence": [f"{_cite(inter)} {obj.quote}"],
                    "explanation": "Security concern was raised without verified documentation response recorded.",
                    "recommended_action": "Send verified security package (SOC 2, encryption, data residency) ahead of next meeting.",
                }
            )

    # Check missing decision-maker
    stakeholders = db.scalars(select(Stakeholder).where(Stakeholder.deal_id == deal_id)).all()
    has_dm = any(s.decision_role == "decision_maker" for s in stakeholders)
    if stakeholders and not has_dm:
        risks.append(
            {
                "category": "missing_decision_maker",
                "severity": "medium",
                "type": "heuristic (not a validated prediction)",
                "indicator_type": "heuristic",
                "title": "No engaged decision-maker identified",
                "evidence": [f"Recorded stakeholders: {', '.join(s.role for s in stakeholders)}"],
                "explanation": "Current stakeholder map includes evaluators/influencers but no confirmed final decision-maker.",
                "recommended_action": "Request introduction to executive sponsor or CFO/VP Sales.",
            }
        )

    # Check missed/overdue follow-ups
    missed_tasks = db.scalars(
        select(FollowUpTask).where(
            FollowUpTask.deal_id == deal_id,
            (FollowUpTask.is_missed.is_(True)) | (FollowUpTask.status == "overdue"),
        )
    ).all()
    if missed_tasks:
        risks.append(
            {
                "category": "missed_followups",
                "severity": "high" if len(missed_tasks) >= 2 else "medium",
                "type": "heuristic (not a validated prediction)",
                "indicator_type": "heuristic",
                "title": "Missed or overdue follow-up commitments",
                "evidence": [t.title for t in missed_tasks],
                "explanation": f"{len(missed_tasks)} promised follow-up item(s) marked overdue/missed.",
                "recommended_action": "Complete overdue commitments immediately to rebuild deal momentum.",
            }
        )

    # Check delayed customer response signals in interactions
    interactions = db.scalars(
        select(Interaction).where(Interaction.deal_id == deal_id).order_by(Interaction.interaction_date.asc())
    ).all()
    delayed_hits = [
        f"{_cite(i)} Delayed customer response signal"
        for i in interactions
        if any(w in i.raw_text.lower() for w in ("no reply", "delayed response", "ghosted", "waiting 2 weeks", "waiting three weeks"))
    ]
    if delayed_hits:
        risks.append(
            {
                "category": "delayed_response",
                "severity": "medium",
                "type": "heuristic (not a validated prediction)",
                "indicator_type": "heuristic",
                "title": "Delayed customer response detected",
                "evidence": delayed_hits,
                "explanation": "Interaction notes mention delayed customer responsiveness.",
                "recommended_action": "Re-engage via champion with a concise value recap and mutual action plan.",
            }
        )

    closed_deals_count = db.scalar(
        select(func.count(Deal.id)).where(Deal.status.in_(("won", "lost")))
    ) or 0
    if closed_deals_count >= 10:
        stat_section = {
            "available": True,
            "closed_deals_sample": int(closed_deals_count),
            "summary": "Descriptive historical win-rate comparisons are available in Objection Learning.",
            "limitations": "Small enterprise sample; observational association only, not predictive probability.",
        }
    else:
        stat_section = {
            "available": False,
            "closed_deals_sample": int(closed_deals_count),
            "summary": "Statistical risk modelling is withheld because fewer than 10 closed deals exist.",
            "limitations": "Insufficient closed-deal volume for statistical inference; rely on heuristic indicators above.",
        }

    return {"deal_id": deal_id, "risks": risks, "statistical_section": stat_section}


def refresh_deal_risk_alerts(db: Session, deal_id: int) -> list[dict]:
    """Sync RiskAlert rows for a deal and return high-severity risks."""
    computed = compute_deal_risks(db, deal_id)
    existing = db.scalars(select(RiskAlert).where(RiskAlert.deal_id == deal_id)).all()
    for row in existing:
        db.delete(row)
    db.flush()

    high_risks: list[dict] = []
    for r in computed["risks"]:
        db.add(
            RiskAlert(
                deal_id=deal_id,
                category=r["category"],
                severity=r["severity"],
                indicator_type=r["indicator_type"],
                title=r["title"],
                explanation=r["explanation"],
                evidence=r["evidence"],
                recommended_action=r["recommended_action"],
                is_resolved=False,
            )
        )
        if r["severity"] == "high":
            high_risks.append(r)
    return high_risks


def get_stakeholders_intelligence(db: Session, deal_id: int) -> dict:
    """Return stakeholders + graph nodes and edges for visual org/influence layout."""
    rows = db.scalars(select(Stakeholder).where(Stakeholder.deal_id == deal_id)).all()
    deal = db.get(Deal, deal_id)
    stakeholders = [
        {
            "id": s.id,
            "name": s.name,
            "role": s.role,
            "influence": s.influence,
            "decision_role": s.decision_role,
            "concerns": s.concerns or [],
            "pending_approval": s.pending_approval,
            "mentions": s.mentions or [],
        }
        for s in rows
    ]
    nodes = [
        {
            "id": "deal_center",
            "label": deal.name if deal else f"Deal #{deal_id}",
            "node_type": "deal",
            "influence": "high",
        }
    ]
    edges = []
    for s in stakeholders:
        nid = f"st_{s['id']}"
        nodes.append(
            {
                "id": nid,
                "label": f"{s['role']}" + (f" ({s['name']})" if s["name"] else ""),
                "node_type": s["decision_role"],
                "influence": s["influence"],
                "pending_approval": s["pending_approval"],
                "concerns": s["concerns"],
            }
        )
        edges.append(
            {
                "source": nid,
                "target": "deal_center",
                "relation": "pending_approval" if s["pending_approval"] else s["decision_role"],
            }
        )
    return {"deal_id": deal_id, "stakeholders": stakeholders, "nodes": nodes, "edges": edges}


def get_deal_dna(db: Session, deal_id: int) -> dict:
    """Compute Deal DNA profile with evidence, source dates, confidence, and hypothesis vs confirmed marker."""
    obj_rows = _deal_objections_with_interactions(db, deal_id)
    counts = collections.Counter(o.category for o, _ in obj_rows)
    confirmed_fact_quotes = set(
        db.scalars(
            select(ExtractedFact.evidence_quote).where(
                ExtractedFact.deal_id == deal_id,
                ExtractedFact.review_status == "confirmed",
            )
        ).all()
    )

    competitors = sorted({o.detail for o, _ in obj_rows if o.detail})
    comp_rows = db.scalars(select(Competitor).where(Competitor.deal_id == deal_id)).all()
    for c in comp_rows:
        if c.name not in competitors:
            competitors.append(c.name)

    pricing_rows = db.scalars(select(PricingRecord).where(PricingRecord.deal_id == deal_id)).all()
    pricing_evidence = [f"{_cite(inter)} {obj.quote}" for obj, inter in obj_rows if obj.category == "pricing"]
    stakeholder_data = get_stakeholders_intelligence(db, deal_id)["stakeholders"]

    req_facts = db.scalars(
        select(ExtractedFact).where(
            ExtractedFact.deal_id == deal_id,
            ExtractedFact.fact_type.in_(("requirement", "product_preference", "budget_signal")),
            ExtractedFact.review_status != "rejected",
        )
    ).all()

    def _status_marker(quote: str) -> str:
        return "confirmed" if quote in confirmed_fact_quotes else "hypothesis"

    insights = []
    for obj, inter in obj_rows:
        insights.append(
            {
                "dimension": obj.category,
                "statement": obj.quote,
                "source_interaction_id": inter.id,
                "date": inter.interaction_date.isoformat(),
                "source_name": inter.source_name,
                "confidence": 0.9 if obj.quote in confirmed_fact_quotes else 0.72,
                "uncertainty_note": "Verified by reviewer" if obj.quote in confirmed_fact_quotes else "Pending human review",
                "verification_status": _status_marker(obj.quote),
            }
        )

    return {
        "deal_id": deal_id,
        "recurring_objections": {k: v for k, v in counts.items() if v >= 2},
        "objection_counts": dict(counts),
        "competitors": competitors,
        "stakeholders": stakeholder_data,
        "pricing_sensitivity": {
            "level": "signalled" if counts["pricing"] else "no evidence",
            "discount_requests": sum(1 for p in pricing_rows if p.discount_requested),
            "known_amounts": [
                {"amount": p.amount, "currency": p.currency, "context": p.context}
                for p in pricing_rows
                if p.amount is not None
            ],
            "evidence": pricing_evidence,
        },
        "security_concerns": [
            {"quote": obj.quote, "source": _cite(inter), "status": _status_marker(obj.quote)}
            for obj, inter in obj_rows
            if obj.category == "security"
        ],
        "requirements_and_preferences": [
            {"type": f.fact_type, "text": f.evidence_quote, "status": f.review_status}
            for f in req_facts
        ],
        "decision_structure": {
            "decision_makers": [s["role"] for s in stakeholder_data if s["decision_role"] == "decision_maker"],
            "evaluators": [s["role"] for s in stakeholder_data if s["decision_role"] == "evaluator"],
            "pending_approvals": [s["role"] for s in stakeholder_data if s["pending_approval"]],
        },
        "buying_behaviour": {
            "interaction_count": db.scalar(select(func.count(Interaction.id)).where(Interaction.deal_id == deal_id)) or 0,
            "evidence_insights": insights,
        },
        "note": "Evidence-linked observations from stored text; items marked 'hypothesis' await human confirmation.",
    }


def get_recovery_analysis(db: Session, user: User) -> dict:
    """Mine lost-deal patterns and flag active deals within authorized scope sharing those patterns."""
    auth_deals = authorized_deal_ids(db, user)
    lost_deals = db.scalars(
        select(Deal).where(Deal.status == "lost", Deal.id.in_(auth_deals))
    ).all() if auth_deals else []
    lost_ids = [d.id for d in lost_deals]

    cat_counts: collections.Counter[str] = collections.Counter()
    strat_counts: collections.Counter[str] = collections.Counter()
    for did in lost_ids:
        for obj, _ in _deal_objections_with_interactions(db, did):
            cat_counts[obj.category] += 1
            if obj.strategy:
                strat_counts[obj.strategy] += 1

    active_deals = db.scalars(
        select(Deal).where(Deal.status == "active", Deal.id.in_(auth_deals))
    ).all() if auth_deals else []

    warnings = []
    for d in active_deals:
        objs = _deal_objections_with_interactions(db, d.id)
        shared_cats = sorted({o.category for o, _ in objs} & set(cat_counts))
        shared_strats = sorted({o.strategy for o, _ in objs if o.strategy} & set(strat_counts))
        if shared_cats or shared_strats:
            ev = [f"{_cite(inter)} {o.quote}" for o, inter in objs if o.category in shared_cats or o.strategy in shared_strats]
            warnings.append(
                {
                    "deal_id": d.id,
                    "deal": d.name,
                    "stage": d.stage,
                    "shared_objection_categories": shared_cats,
                    "strategies_also_used_in_lost_deals": shared_strats,
                    "evidence": ev[:5],
                    "recommended_pivot": (
                        "Avoid reactive discounting; shift to long-term ROI and executive alignment."
                        if "discount" in shared_strats
                        else "Address recurring shared risk categories early with documented evidence."
                    ),
                }
            )

    return {
        "lost_deals": len(lost_ids),
        "objection_patterns": dict(cat_counts),
        "strategies_in_lost_deals": dict(strat_counts),
        "active_deals_to_review": warnings,
        "note": f"Based on {len(lost_ids)} lost deal(s) in scope; patterns are descriptive, not causal.",
    }


_SIM_QUESTIONS = {
    "pricing": "Can you justify the price or offer a discount?",
    "security": "How do you protect our data, and can we see certifications?",
    "competitor": "How do you differ from the alternative we are evaluating?",
    "approval": "Who needs to approve, and by when?",
}

_SIM_DOCS = {
    "pricing": ["ROI & TCO Value Calculator", "Phased Rollout Proposal"],
    "security": ["SOC 2 Type II Report", "Data Residency & Encryption Architecture Brief"],
    "competitor": ["Side-by-Side Capability Comparison Sheet", "Migration Case Studies"],
    "approval": ["Executive Business Case One-Pager", "Mutual Action Plan"],
}


def get_simulator(db: Session, deal_id: int) -> dict:
    obj_rows = _deal_objections_with_interactions(db, deal_id)
    cats = sorted({o.category for o, _ in obj_rows})
    questions = []
    for cat in cats:
        learned = compute_learning_for_category(db, cat, exclude_deal_id=deal_id)
        top = learned[0] if learned else None
        prep = [STRATEGY_RECOMMENDATIONS.get(top["strategy"], top["strategy"])] if top else ["No comparable history yet"]
        questions.append(
            {
                "category": cat,
                "question": _SIM_QUESTIONS.get(cat, f"Follow-up on {cat}"),
                "why": f"'{cat}' was raised earlier in this deal",
                "historical_context": (
                    f"Top observed strategy '{top['strategy']}' ({top['closed']} closed deal(s), win rate {top['win_rate']}; {top['evidence']})"
                    if top
                    else "No prior closed-deal strategy observations available."
                ),
                "preparation": prep,
                "documents_to_review": _SIM_DOCS.get(cat, ["Deal Interaction Notes"]),
                "response_framework": "1) Acknowledge specific concern -> 2) Cite verified evidence -> 3) Propose concrete next step.",
            }
        )
    return {
        "deal_id": deal_id,
        "label": "Possible scenarios, not predictions",
        "questions": questions,
    }


def generate_briefing_payload(
    db: Session,
    deal_id: int,
    user: User | None = None,
    chat_model: ChatModel | None = None,
) -> dict:
    """Assemble and store the 13-section Pre-Call Briefing via BriefingGraph."""
    from app.ai.graphs.briefing_graph import run_briefing_graph

    return run_briefing_graph(db=db, deal_id=deal_id, user=user, chat_model=chat_model)


def export_briefing_pdf(briefing_record: MeetingBriefing) -> bytes:
    """Render a server-side PDF for a stored MeetingBriefing using reportlab."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter
    y = height - 48

    content = briefing_record.content_json or {}
    c.setFont("Helvetica-Bold", 15)
    c.drawString(48, y, f"DealMind AI Pre-Call Briefing: {content.get('deal', '')}")
    y -= 20
    c.setFont("Helvetica", 9)
    c.drawString(
        48,
        y,
        f"Customer: {content.get('customer', '')} | Status: {content.get('status', '')} | Mode: {briefing_record.generation_mode} | Updated: {content.get('last_updated', '')}",
    )
    y -= 24

    for sec in content.get("sections", []):
        if y < 90:
            c.showPage()
            y = height - 48
        c.setFont("Helvetica-Bold", 11)
        c.drawString(48, y, f"{sec.get('number', '')}. {sec.get('title', '')}")
        y -= 15
        c.setFont("Helvetica", 9)
        summary = str(sec.get("summary", ""))
        for line_start in range(0, len(summary), 92):
            if y < 60:
                c.showPage()
                y = height - 48
                c.setFont("Helvetica", 9)
            c.drawString(56, y, summary[line_start : line_start + 92])
            y -= 12
        y -= 8

    c.save()
    return buf.getvalue()
