"""ExtractionGraph: validate -> extract -> verify quotes -> normalize."""
from __future__ import annotations

from typing import Any, TypedDict
from langgraph.graph import END, START, StateGraph

from app.ai.local_provider import extract_structured_deterministic
from app.ai.prompts import EXTRACTION_SYSTEM_PROMPT
from app.ai.provider import ChatModel, get_ai_providers
from app.ai.sanitizer import verify_evidence_quote, wrap_untrusted_data
from app.schemas.intelligence import StructuredExtractionResult


class ExtractionState(TypedDict):
    raw_text: str
    source_name: str
    default_date: str
    chat_model: Any
    sanitized_prompt: str
    extracted: StructuredExtractionResult | None
    mode_used: str
    flagged_unsupported: list[str]


def _validate_and_sanitize_node(state: ExtractionState) -> dict:
    wrapped = wrap_untrusted_data(state["source_name"], state["raw_text"])
    return {
        "sanitized_prompt": (
            f"Meeting Date (if unspecified): {state['default_date']}\n"
            f"Source: {state['source_name']}\n"
            f"Extract all 15 structured deal intelligence fields from the following data block:\n{wrapped}"
        )
    }


def _extract_node(state: ExtractionState) -> dict:
    chat_model: ChatModel = state["chat_model"]
    if chat_model.metadata.provider_name == "local":
        res = extract_structured_deterministic(
            state["raw_text"],
            source_name=state["source_name"],
            default_date=state["default_date"],
        )
        return {"extracted": res, "mode_used": chat_model.metadata.mode}

    res = chat_model.generate_structured(
        prompt=state["sanitized_prompt"],
        schema_cls=StructuredExtractionResult,
        system_prompt=EXTRACTION_SYSTEM_PROMPT,
    )
    if chat_model.metadata.is_fallback:
        res = extract_structured_deterministic(
            state["raw_text"],
            source_name=state["source_name"],
            default_date=state["default_date"],
        )
    return {"extracted": res, "mode_used": chat_model.metadata.mode}


def _verify_quotes_node(state: ExtractionState) -> dict:
    ext = state["extracted"]
    raw_text = state["raw_text"]
    if ext is None:
        return {"extracted": StructuredExtractionResult(), "flagged_unsupported": []}

    flagged: list[str] = list(ext.flagged_unsupported)
    verified_objs = []
    for obj in ext.objections:
        if verify_evidence_quote(obj.quote, raw_text):
            verified_objs.append(obj)
        else:
            flagged.append(f"Dropped unverified objection quote: {obj.quote[:80]}")

    verified_comps = [
        c for c in ext.competitors if verify_evidence_quote(c.context_quote, raw_text)
    ]
    verified_pricing = []
    for p in ext.pricing:
        if verify_evidence_quote(p.context, raw_text):
            verified_pricing.append(p)
        else:
            flagged.append(f"Dropped unverified pricing context: {p.context[:80]}")

    ext.objections = verified_objs
    ext.competitors = verified_comps
    ext.pricing = verified_pricing
    ext.flagged_unsupported = flagged
    return {"extracted": ext, "flagged_unsupported": flagged}


def _build_extraction_graph():
    g = StateGraph(ExtractionState)
    g.add_node("validate_and_sanitize", _validate_and_sanitize_node)
    g.add_node("extract", _extract_node)
    g.add_node("verify_quotes", _verify_quotes_node)
    g.add_edge(START, "validate_and_sanitize")
    g.add_edge("validate_and_sanitize", "extract")
    g.add_edge("extract", "verify_quotes")
    g.add_edge("verify_quotes", END)
    return g.compile()


_EXTRACTION_GRAPH = _build_extraction_graph()


def run_extraction_graph(
    *,
    raw_text: str,
    source_name: str,
    default_date: str,
    chat_model: ChatModel | None = None,
) -> tuple[StructuredExtractionResult, str]:
    if chat_model is None:
        chat_model, _ = get_ai_providers()
    out = _EXTRACTION_GRAPH.invoke(
        {
            "raw_text": raw_text,
            "source_name": source_name,
            "default_date": default_date,
            "chat_model": chat_model,
            "sanitized_prompt": "",
            "extracted": None,
            "mode_used": chat_model.metadata.mode,
            "flagged_unsupported": [],
        }
    )
    return out["extracted"] or StructuredExtractionResult(), out["mode_used"]
