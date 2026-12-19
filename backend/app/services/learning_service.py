"""Objection-handling learning engine with leakage prevention and Wilson intervals."""
from __future__ import annotations

import collections
import math
from datetime import date
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.local_provider import CATEGORIES, STRATEGY_RECOMMENDATIONS
from app.db.models import Customer, Deal, Interaction, Objection


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """Compute the 95% Wilson score confidence interval for a binomial proportion."""
    if total <= 0:
        return None, None
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = p + (z * z) / (2.0 * total)
    margin = z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)
    low = max(0.0, (center - margin) / denom)
    high = min(1.0, (center + margin) / denom)
    return round(low, 3), round(high, 3)


def evidence_label(closed_count: int) -> str:
    if closed_count < 3:
        return "limited (<3 closed deals): treat as a hint, not a finding"
    return "moderate: association only, not causation"


def compute_learning_for_category(
    db: Session,
    category: str,
    exclude_deal_id: int | None = None,
    as_of_date: date | None = None,
    stage: str | None = None,
    industry: str | None = None,
    size_band: str | None = None,
) -> list[dict]:
    """
    Aggregate distinct deals by objection strategy and deal status.
    Excludes `exclude_deal_id` and any interactions dated after `as_of_date` to prevent leakage.
    """
    stmt = (
        select(
            Objection.strategy,
            Deal.status,
            func.count(func.distinct(Deal.id)),
        )
        .join(Deal, Deal.id == Objection.deal_id)
        .join(Interaction, Interaction.id == Objection.interaction_id)
        .join(Customer, Customer.id == Deal.customer_id)
        .where(
            Objection.category == category,
            Objection.strategy.is_not(None),
            Objection.review_status != "rejected",
        )
    )
    if exclude_deal_id is not None:
        stmt = stmt.where(Deal.id != exclude_deal_id)
    if as_of_date is not None:
        stmt = stmt.where(Interaction.interaction_date <= as_of_date)
    if stage:
        stmt = stmt.where(Deal.stage == stage)
    if industry:
        stmt = stmt.where(Customer.industry == industry)
    if size_band:
        stmt = stmt.where(Customer.size_band == size_band)

    stmt = stmt.group_by(Objection.strategy, Deal.status)
    rows = db.execute(stmt).all()

    agg: dict[str, dict[str, int]] = collections.defaultdict(
        lambda: {"won": 0, "lost": 0, "active": 0}
    )
    for strat_name, status, n in rows:
        if strat_name and status in ("won", "lost", "active"):
            agg[strat_name][status] = int(n)

    results = []
    for strat_name, counts in agg.items():
        won = counts["won"]
        lost = counts["lost"]
        active = counts["active"]
        closed = won + lost
        win_rate = round(won / closed, 2) if closed > 0 else None
        ci_low, ci_high = wilson_interval(won, closed)
        results.append(
            {
                "category": category,
                "strategy": strat_name,
                "won": won,
                "lost": lost,
                "active": active,
                "closed": closed,
                "win_rate": win_rate,
                "wilson_ci_95": {"low": ci_low, "high": ci_high} if closed > 0 else None,
                "sample_size": closed,
                "evidence": evidence_label(closed),
                "recommended_action": STRATEGY_RECOMMENDATIONS.get(
                    strat_name, f"Review '{strat_name}' approach with deal context"
                ),
                "causation_disclaimer": "Observed historical association only; never implies causation.",
            }
        )

    return sorted(results, key=lambda r: (r["win_rate"] is None, -(r["win_rate"] or 0.0), -r["closed"]))


def get_learning_report(
    db: Session,
    category: str,
    exclude_deal_id: int | None = None,
    as_of_date: date | None = None,
    stage: str | None = None,
    industry: str | None = None,
    size_band: str | None = None,
) -> dict:
    strategies = compute_learning_for_category(
        db=db,
        category=category,
        exclude_deal_id=exclude_deal_id,
        as_of_date=as_of_date,
        stage=stage,
        industry=industry,
        size_band=size_band,
    )
    similar_context_matches: list[dict] = []
    if exclude_deal_id is not None:
        target = db.get(Deal, exclude_deal_id)
        if target:
            cust = db.get(Customer, target.customer_id)
            similar_stmt = (
                select(Deal, Customer, Objection)
                .join(Customer, Customer.id == Deal.customer_id)
                .join(Objection, Objection.deal_id == Deal.id)
                .where(
                    Deal.id != exclude_deal_id,
                    Objection.category == category,
                    Objection.review_status != "rejected",
                )
            )
            for d, c, obj in db.execute(similar_stmt).all():
                score = 1
                reasons = [f"same objection category ({category})"]
                if d.stage == target.stage:
                    score += 1
                    reasons.append(f"same stage ({d.stage})")
                if cust and c.industry and cust.industry and c.industry == cust.industry:
                    score += 1
                    reasons.append(f"same industry ({c.industry})")
                if cust and c.size_band and cust.size_band and c.size_band == cust.size_band:
                    score += 1
                    reasons.append(f"same size band ({c.size_band})")
                similar_context_matches.append(
                    {
                        "deal_id": d.id,
                        "deal_name": d.name,
                        "customer_name": c.name,
                        "status": d.status,
                        "stage": d.stage,
                        "strategy": obj.strategy,
                        "similarity_score": score,
                        "match_reasons": reasons,
                    }
                )
            similar_context_matches.sort(key=lambda x: -x["similarity_score"])

    return {
        "category": category,
        "available_categories": list(CATEGORIES.keys()),
        "excluded_deal_id": exclude_deal_id,
        "as_of_date": as_of_date.isoformat() if as_of_date else None,
        "filters": {"stage": stage, "industry": industry, "size_band": size_band},
        "strategies": strategies,
        "similar_deals": similar_context_matches[:6],
        "formulas": {
            "win_rate": "won_distinct_deals / (won_distinct_deals + lost_distinct_deals) when closed > 0 else null",
            "wilson_ci_95": "(p + z^2/(2n) +/- z*sqrt((p(1-p) + z^2/(4n))/n)) / (1 + z^2/n) with z=1.96",
            "leakage_prevention": "Excludes analysed deal_id and interactions dated after as_of_date; counts DISTINCT deals only.",
            "evidence_thresholds": "<3 closed deals => limited hint; >=3 closed deals => moderate association (never causation).",
        },
    }
