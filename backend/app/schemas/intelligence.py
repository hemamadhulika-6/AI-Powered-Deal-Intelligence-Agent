"""Schemas for interactions, extraction (all 15 fields), chat, intelligence, and system endpoints."""
from __future__ import annotations

import datetime as dt
from typing import Any, Literal
from pydantic import BaseModel, Field


class ExtractedObjectionItem(BaseModel):
    category: str
    severity: Literal["low", "medium", "high"] = "medium"
    quote: str
    response: str | None = None
    strategy: str | None = None
    detail: str | None = None
    evidence_source: str | None = None


class ExtractedCompetitorItem(BaseModel):
    name: str
    context_quote: str
    positioning_note: str | None = None


class ExtractedPricingItem(BaseModel):
    amount: float | None = None  # Unknown MUST be None, never 0
    currency: str = "USD"
    context: str
    discount_requested: bool = False


class ExtractedStakeholderItem(BaseModel):
    name: str | None = None
    role: str
    influence: Literal["low", "medium", "high"] = "medium"
    decision_role: str = "unknown"
    concerns: list[str] = Field(default_factory=list)
    pending_approval: bool = False
    evidence_quote: str = ""


class ExtractedFollowUpItem(BaseModel):
    title: str
    owner_role: str | None = None
    due_date: str | None = None
    is_missed: bool = False
    source_quote: str = ""


class StructuredExtractionResult(BaseModel):
    """All 15 structured extraction fields."""

    objections: list[ExtractedObjectionItem] = Field(default_factory=list)
    competitors: list[ExtractedCompetitorItem] = Field(default_factory=list)
    pricing: list[ExtractedPricingItem] = Field(default_factory=list)
    budget_signals: list[str] = Field(default_factory=list)
    stakeholders: list[ExtractedStakeholderItem] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    product_preferences: list[str] = Field(default_factory=list)
    negotiation_details: list[str] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)
    promised_actions: list[str] = Field(default_factory=list)
    follow_ups: list[ExtractedFollowUpItem] = Field(default_factory=list)
    meeting_date: str | None = None
    stage_changes: list[str] = Field(default_factory=list)
    sentiment: Literal["positive", "neutral", "cautious", "negative", "unknown"] = "unknown"
    interest_level: Literal["high", "medium", "low", "unknown"] = "unknown"
    sentiment_uncertainty: str = "High uncertainty: inferred heuristically from short text without tone/audio."
    flagged_unsupported: list[str] = Field(default_factory=list)


class InteractionCreate(BaseModel):
    deal_id: int
    date: dt.date
    source_type: Literal["transcript", "email", "crm_note", "document"] = "transcript"
    source: str = Field(min_length=1, max_length=255)
    text: str = Field(min_length=1, max_length=200_000)


class FactReviewUpdate(BaseModel):
    review_status: Literal["pending", "confirmed", "corrected", "rejected"]
    payload: dict[str, Any] | None = None
    evidence_quote: str | None = None


class ChatRequest(BaseModel):
    deal_id: int
    session_id: int | None = None
    question: str = Field(min_length=1, max_length=2000)


class CitationOut(BaseModel):
    interaction_id: int
    date: str
    source_name: str
    snippet: str


class ChatResponse(BaseModel):
    session_id: int
    deal_id: int
    mode: str
    provider_name: str
    model_name: str
    is_fallback: bool = False
    fallback_reason: str | None = None
    answer: str
    confirmed_facts: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    citations: list[CitationOut] = Field(default_factory=list)
    data_availability_note: str | None = None
