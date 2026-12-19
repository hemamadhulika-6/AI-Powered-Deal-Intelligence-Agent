"""RiskGraph: LangGraph wrapper executing Python heuristic risk analysis."""
from __future__ import annotations

from typing import Any, TypedDict
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.services.intelligence_service import compute_deal_risks


class RiskState(TypedDict):
    db: Any
    deal_id: int
    result: dict


def _evaluate_risks_node(state: RiskState) -> dict:
    return {"result": compute_deal_risks(state["db"], state["deal_id"])}


def _build_risk_graph():
    g = StateGraph(RiskState)
    g.add_node("evaluate_risks", _evaluate_risks_node)
    g.add_edge(START, "evaluate_risks")
    g.add_edge("evaluate_risks", END)
    return g.compile()


_RISK_GRAPH = _build_risk_graph()


def run_risk_graph(db: Session, deal_id: int) -> dict:
    return _RISK_GRAPH.invoke({"db": db, "deal_id": deal_id, "result": {}})["result"]
