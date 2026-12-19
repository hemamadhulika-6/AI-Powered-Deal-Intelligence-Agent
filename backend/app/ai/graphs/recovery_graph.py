"""RecoveryGraph: LangGraph wrapper executing Python lost-deal pattern mining."""
from __future__ import annotations

from typing import Any, TypedDict
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.db.models import User
from app.services.intelligence_service import get_recovery_analysis


class RecoveryState(TypedDict):
    db: Any
    user: Any
    result: dict


def _mine_patterns_node(state: RecoveryState) -> dict:
    return {"result": get_recovery_analysis(state["db"], state["user"])}


def _build_recovery_graph():
    g = StateGraph(RecoveryState)
    g.add_node("mine_patterns", _mine_patterns_node)
    g.add_edge(START, "mine_patterns")
    g.add_edge("mine_patterns", END)
    return g.compile()


_RECOVERY_GRAPH = _build_recovery_graph()


def run_recovery_graph(db: Session, user: User) -> dict:
    return _RECOVERY_GRAPH.invoke({"db": db, "user": user, "result": {}})["result"]
