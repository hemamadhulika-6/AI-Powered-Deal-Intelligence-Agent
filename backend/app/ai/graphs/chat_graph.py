"""ChatGraph: resolve context -> retrieve deal memory -> gather stats -> draft -> verify claims -> format."""
from __future__ import annotations

import collections
import math
import re
from typing import Any, TypedDict
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.local_provider import CATEGORIES
from app.ai.prompts import CHAT_SYSTEM_PROMPT
from app.ai.provider import ChatModel, get_ai_providers
from app.ai.sanitizer import verify_claims_against_sources, wrap_untrusted_data
from app.db.models import Customer, Deal, Interaction, Objection
from app.services.learning_service import compute_learning_for_category


def _tok(text: str) -> collections.Counter:
    return collections.Counter(re.findall(r"[a-z]{3,}", text.lower()))


def _cos(a: collections.Counter, b: collections.Counter) -> float:
    dot = sum(a[k] * b[k] for k in a)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def _cite(inter: Interaction) -> str:
    return f"[{inter.interaction_date.isoformat()} · {inter.source_name}]"


class ChatState(TypedDict):
    db: Any
    deal_id: int
    question: str
    history: list[dict]
    chat_model: Any
    deal_name: str
    customer_name: str
    matched_categories: list[str]
    confirmed_facts: list[str]
    recommendations: list[str]
    citations: list[dict]
    source_snippets: list[str]
    answer: str
    data_availability_note: str | None
    mode: str
    provider_name: str
    model_name: str
    is_fallback: bool
    fallback_reason: str | None


def _resolve_context_node(state: ChatState) -> dict:
    db: Session = state["db"]
    deal = db.get(Deal, state["deal_id"])
    cust = db.get(Customer, deal.customer_id) if deal else None
    low = state["question"].lower()
    cats = [k for k, kws in CATEGORIES.items() if k in low or any(w in low for w in kws)]
    if "objection" in low and not cats:
        cats = list(CATEGORIES.keys())
    return {
        "deal_name": deal.name if deal else "",
        "customer_name": cust.name if cust else "",
        "matched_categories": cats,
    }


def _retrieve_memory_node(state: ChatState) -> dict:
    db: Session = state["db"]
    did = state["deal_id"]
    cats = state["matched_categories"]

    obj_rows = db.execute(
        select(Objection, Interaction)
        .join(Interaction, Interaction.id == Objection.interaction_id)
        .where(Objection.deal_id == did, Objection.review_status != "rejected")
        .order_by(Interaction.interaction_date.asc())
    ).all()

    matched_objs = [(o, i) for o, i in obj_rows if o.category in cats] if cats else []
    facts: list[str] = []
    citations: list[dict] = []
    snippets: list[str] = []

    if matched_objs:
        seen_inter: set[int] = set()
        for o, inter in matched_objs:
            c_str = _cite(inter)
            facts.append(f'{o.category}: "{o.quote}" {c_str}')
            snippets.append(f"{c_str} {o.category} {o.quote}")
            if inter.id not in seen_inter:
                seen_inter.add(inter.id)
                citations.append(
                    {
                        "interaction_id": inter.id,
                        "date": inter.interaction_date.isoformat(),
                        "source_name": inter.source_name,
                        "snippet": o.quote[:240],
                    }
                )
        return {
            "confirmed_facts": facts,
            "citations": citations,
            "source_snippets": snippets,
        }

    # Lexical retrieval over ONLY this deal's interactions (never crosses deal_id!)
    qv = _tok(state["question"])
    interactions = db.scalars(
        select(Interaction).where(Interaction.deal_id == did).order_by(Interaction.interaction_date.asc())
    ).all()
    scored = sorted(
        ((_cos(qv, _tok(inter.raw_text)), inter) for inter in interactions),
        key=lambda x: -x[0],
    )[:2]
    top = [(s, inter) for s, inter in scored if s > 0.05]
    if not top:
        return {
            "confirmed_facts": [],
            "citations": [],
            "source_snippets": [],
            "data_availability_note": "No stored information found for this deal.",
        }

    for _, inter in top:
        c_str = _cite(inter)
        snippet = inter.raw_text[:300]
        facts.append(f"{c_str} {snippet}")
        snippets.append(f"{c_str} {snippet}")
        citations.append(
            {
                "interaction_id": inter.id,
                "date": inter.interaction_date.isoformat(),
                "source_name": inter.source_name,
                "snippet": snippet,
            }
        )
    return {
        "confirmed_facts": facts,
        "citations": citations,
        "source_snippets": snippets,
    }


def _gather_stats_node(state: ChatState) -> dict:
    if not state["confirmed_facts"] or not state["matched_categories"]:
        return {"recommendations": []}

    db: Session = state["db"]
    did = state["deal_id"]
    recs: list[str] = []
    # Only recommend for categories actually observed in matched facts
    seen_cats: list[str] = []
    for fact in state["confirmed_facts"]:
        cat = fact.split(":", 1)[0].strip()
        if cat in CATEGORIES and cat not in seen_cats:
            seen_cats.append(cat)

    for cat in sorted(seen_cats):
        learned = compute_learning_for_category(db, cat, exclude_deal_id=did)
        if learned:
            r = learned[0]
            recs.append(
                f"{r['strategy']} (observed in {r['closed']} closed deal(s), win rate {r['win_rate']}; {r['evidence']})"
            )
    return {"recommendations": recs}


def _draft_answer_node(state: ChatState) -> dict:
    chat_model: ChatModel = state["chat_model"]
    if not state["confirmed_facts"]:
        return {
            "answer": "No stored information found for this deal.",
            "mode": chat_model.metadata.mode,
            "provider_name": chat_model.metadata.provider_name,
            "model_name": chat_model.metadata.model_name,
            "is_fallback": chat_model.metadata.is_fallback,
            "fallback_reason": chat_model.metadata.fallback_reason,
        }

    if chat_model.metadata.provider_name == "local":
        base_answer = (
            "Confirmed from stored history; recommendations are separate and correlational."
            if state["recommendations"]
            else "Most relevant stored passages:"
        )
        return {
            "answer": base_answer,
            "mode": chat_model.metadata.mode,
            "provider_name": chat_model.metadata.provider_name,
            "model_name": chat_model.metadata.model_name,
            "is_fallback": chat_model.metadata.is_fallback,
            "fallback_reason": chat_model.metadata.fallback_reason,
        }

    # External LLM phrasing using ONLY retrieved data + Python-computed stats
    data_block = wrap_untrusted_data(
        f"deal_{state['deal_id']}",
        "\n".join(state["confirmed_facts"]),
    )
    stats_block = "\n".join(state["recommendations"]) or "No comparable closed-deal statistics."
    hist_block = "\n".join(f"{m['role']}: {m['content']}" for m in state["history"][-4:])
    prompt = (
        f"Deal: {state['customer_name']} - {state['deal_name']}\n"
        f"Recent conversation:\n{hist_block}\n"
        f"Question: {state['question']}\n\n"
        f"RETRIEVED FACTS:\n{data_block}\n\n"
        f"COMPUTED HISTORICAL STATS (preserve numbers verbatim):\n{stats_block}\n\n"
        "Write a concise, grounded answer summarizing the confirmed facts with their [date · source] citations."
    )
    llm_text = chat_model.generate_text(prompt, system_prompt=CHAT_SYSTEM_PROMPT)
    return {
        "answer": llm_text or "Confirmed from stored history; recommendations are separate and correlational.",
        "mode": chat_model.metadata.mode,
        "provider_name": chat_model.metadata.provider_name,
        "model_name": chat_model.metadata.model_name,
        "is_fallback": chat_model.metadata.is_fallback,
        "fallback_reason": chat_model.metadata.fallback_reason,
    }


def _verify_claims_node(state: ChatState) -> dict:
    if not state["confirmed_facts"]:
        return {}
    verified, _ = verify_claims_against_sources(state["confirmed_facts"], state["source_snippets"])
    return {"confirmed_facts": verified or state["confirmed_facts"]}


def _build_chat_graph():
    g = StateGraph(ChatState)
    g.add_node("resolve_context", _resolve_context_node)
    g.add_node("retrieve_memory", _retrieve_memory_node)
    g.add_node("gather_stats", _gather_stats_node)
    g.add_node("draft_answer", _draft_answer_node)
    g.add_node("verify_claims", _verify_claims_node)
    g.add_edge(START, "resolve_context")
    g.add_edge("resolve_context", "retrieve_memory")
    g.add_edge("retrieve_memory", "gather_stats")
    g.add_edge("gather_stats", "draft_answer")
    g.add_edge("draft_answer", "verify_claims")
    g.add_edge("verify_claims", END)
    return g.compile()


_CHAT_GRAPH = _build_chat_graph()


def run_chat_graph(
    *,
    db: Session,
    deal_id: int,
    question: str,
    history: list[dict] | None = None,
    chat_model: ChatModel | None = None,
) -> dict:
    if chat_model is None:
        chat_model, _ = get_ai_providers()
    out = _CHAT_GRAPH.invoke(
        {
            "db": db,
            "deal_id": deal_id,
            "question": question,
            "history": history or [],
            "chat_model": chat_model,
            "deal_name": "",
            "customer_name": "",
            "matched_categories": [],
            "confirmed_facts": [],
            "recommendations": [],
            "citations": [],
            "source_snippets": [],
            "answer": "",
            "data_availability_note": None,
            "mode": chat_model.metadata.mode,
            "provider_name": chat_model.metadata.provider_name,
            "model_name": chat_model.metadata.model_name,
            "is_fallback": chat_model.metadata.is_fallback,
            "fallback_reason": chat_model.metadata.fallback_reason,
        }
    )
    return {
        "deal_id": deal_id,
        "mode": out["mode"],
        "provider_name": out["provider_name"],
        "model_name": out["model_name"],
        "is_fallback": out["is_fallback"],
        "fallback_reason": out["fallback_reason"],
        "answer": out["answer"],
        "confirmed_facts": out["confirmed_facts"],
        "recommendations": out["recommendations"],
        "citations": out["citations"],
        "data_availability_note": out["data_availability_note"],
    }
