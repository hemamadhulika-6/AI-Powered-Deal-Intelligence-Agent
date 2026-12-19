"""Database-computed dashboard KPIs and analytics series (no hardcoded numbers)."""
from __future__ import annotations

import collections
import csv
import io
from datetime import date
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.local_provider import CATEGORIES
from app.db.models import Customer, Deal, FollowUpTask, Interaction, Objection, RiskAlert, User
from app.services.learning_service import compute_learning_for_category
from app.services.scope_service import authorized_deal_ids, scope_customers_query


def compute_dashboard_kpis(
    db: Session,
    user: User,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    deal_ids = authorized_deal_ids(db, user)
    cust_count = db.scalar(
        scope_customers_query(select(func.count(Customer.id)), user, db)
    ) or 0

    if not deal_ids:
        return {
            "customers": int(cust_count),
            "interactions": 0,
            "deals": {"active": 0, "won": 0, "lost": 0},
            "deals_needing_attention": 0,
            "objections_by_category": {},
            "frequent_competitors": [],
            "recent_interactions": [],
            "upcoming_prep_tasks": [],
        }

    deals = db.scalars(select(Deal).where(Deal.id.in_(deal_ids))).all()
    deals_by_status: dict[str, int] = collections.Counter(d.status for d in deals)

    inter_stmt = select(Interaction).where(Interaction.deal_id.in_(deal_ids))
    if date_from:
        inter_stmt = inter_stmt.where(Interaction.interaction_date >= date_from)
    if date_to:
        inter_stmt = inter_stmt.where(Interaction.interaction_date <= date_to)
    interactions = db.scalars(inter_stmt.order_by(Interaction.interaction_date.desc())).all()
    inter_ids = [i.id for i in interactions]

    obj_stmt = select(Objection).where(
        Objection.deal_id.in_(deal_ids),
        Objection.review_status != "rejected",
    )
    if inter_ids and (date_from or date_to):
        obj_stmt = obj_stmt.where(Objection.interaction_id.in_(inter_ids))
    objections = db.scalars(obj_stmt).all()

    obj_by_cat = dict(collections.Counter(o.category for o in objections))
    comp_counts = collections.Counter(o.detail for o in objections if o.detail)

    risk_rows = db.scalars(
        select(RiskAlert).where(
            RiskAlert.deal_id.in_(deal_ids),
            RiskAlert.is_resolved.is_(False),
        )
    ).all()
    risks_by_deal: dict[int, list[RiskAlert]] = collections.defaultdict(list)
    for r in risk_rows:
        risks_by_deal[r.deal_id].append(r)

    deal_map = {d.id: d for d in deals}
    cust_map = {
        c.id: c.name
        for c in db.scalars(select(Customer).where(Customer.id.in_([d.customer_id for d in deals]))).all()
    }

    attention_deals = []
    for d in deals:
        if d.status != "active":
            continue
        drisks = risks_by_deal.get(d.id, [])
        if any(r.severity == "high" for r in drisks) or len(drisks) >= 2:
            top = sorted(drisks, key=lambda x: (0 if x.severity == "high" else 1))[0]
            attention_deals.append(
                {
                    "deal_id": d.id,
                    "deal_name": d.name,
                    "customer_name": cust_map.get(d.customer_id, ""),
                    "stage": d.stage,
                    "risk_count": len(drisks),
                    "highest_severity": top.severity,
                    "top_reason": top.title,
                }
            )

    tasks = db.scalars(
        select(FollowUpTask)
        .where(FollowUpTask.deal_id.in_(deal_ids), FollowUpTask.status != "completed")
        .order_by(FollowUpTask.due_date.asc())
        .limit(8)
    ).all()

    return {
        "customers": int(cust_count),
        "interactions": len(interactions),
        "deals": {
            "active": int(deals_by_status.get("active", 0)),
            "won": int(deals_by_status.get("won", 0)),
            "lost": int(deals_by_status.get("lost", 0)),
        },
        "total_pipeline_value": round(sum(d.value or 0.0 for d in deals if d.status == "active"), 2),
        "deals_needing_attention": len(attention_deals),
        "attention_deals": attention_deals,
        "objections_by_category": obj_by_cat,
        "frequent_competitors": [{"name": k, "count": v} for k, v in comp_counts.most_common(6)],
        "recent_interactions": [
            {
                "id": i.id,
                "deal_id": i.deal_id,
                "deal_name": deal_map[i.deal_id].name if i.deal_id in deal_map else "",
                "customer_name": cust_map.get(i.customer_id, ""),
                "date": i.interaction_date.isoformat(),
                "source_type": i.source_type,
                "source_name": i.source_name,
            }
            for i in interactions[:6]
        ],
        "upcoming_prep_tasks": [
            {
                "id": t.id,
                "deal_id": t.deal_id,
                "deal_name": deal_map[t.deal_id].name if t.deal_id in deal_map else "",
                "title": t.title,
                "status": t.status,
                "due_date": t.due_date.isoformat() if t.due_date else None,
            }
            for t in tasks
        ],
    }


def compute_detailed_analytics(
    db: Session,
    user: User,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    kpis = compute_dashboard_kpis(db, user, date_from=date_from, date_to=date_to)
    deal_ids = authorized_deal_ids(db, user)
    deals = db.scalars(select(Deal).where(Deal.id.in_(deal_ids))).all() if deal_ids else []

    stage_agg: dict[str, dict[str, float | int]] = collections.defaultdict(lambda: {"count": 0, "value": 0.0})
    for d in deals:
        stage_agg[d.stage]["count"] += 1
        stage_agg[d.stage]["value"] += float(d.value or 0.0)

    inter_stmt = select(Interaction).where(Interaction.deal_id.in_(deal_ids)) if deal_ids else None
    activity_by_month: dict[str, int] = collections.Counter()
    if inter_stmt is not None:
        if date_from:
            inter_stmt = inter_stmt.where(Interaction.interaction_date >= date_from)
        if date_to:
            inter_stmt = inter_stmt.where(Interaction.interaction_date <= date_to)
        for inter in db.scalars(inter_stmt).all():
            activity_by_month[inter.interaction_date.strftime("%Y-%m")] += 1

    strategy_perf = []
    for cat in CATEGORIES:
        for row in compute_learning_for_category(db, cat):
            strategy_perf.append(row)

    return {
        "kpis": kpis,
        "outcome_distribution": [
            {"status": k, "count": v} for k, v in kpis["deals"].items()
        ],
        "objection_frequency": [
            {"category": k, "count": v} for k, v in kpis["objections_by_category"].items()
        ],
        "pipeline_by_stage": [
            {"stage": k, "count": int(v["count"]), "value": round(float(v["value"]), 2)}
            for k, v in stage_agg.items()
        ],
        "activity_over_time": [
            {"month": k, "interactions": v} for k, v in sorted(activity_by_month.items())
        ],
        "strategy_performance": strategy_perf,
    }


def export_analytics_csv(analytics: dict) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Key", "Count_or_WinRate", "Extra"])
    for item in analytics.get("outcome_distribution", []):
        writer.writerow(["outcome_distribution", item["status"], item["count"], ""])
    for item in analytics.get("objection_frequency", []):
        writer.writerow(["objection_frequency", item["category"], item["count"], ""])
    for item in analytics.get("pipeline_by_stage", []):
        writer.writerow(["pipeline_by_stage", item["stage"], item["count"], f"value={item['value']}"])
    for item in analytics.get("strategy_performance", []):
        writer.writerow(
            [
                "strategy_performance",
                f"{item['category']}:{item['strategy']}",
                item["win_rate"],
                f"won={item['won']},lost={item['lost']},evidence={item['evidence']}",
            ]
        )
    return buf.getvalue()
