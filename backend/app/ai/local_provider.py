"""Local deterministic AI provider: rule-based extraction + lexical hashing embeddings."""
from __future__ import annotations

import hashlib
import math
import re
from typing import TypeVar

from pydantic import BaseModel

from app.ai.provider import ChatModel, EmbeddingModel, ProviderMetadata
from app.core.config import settings
from app.schemas.intelligence import (
    ExtractedCompetitorItem,
    ExtractedFollowUpItem,
    ExtractedPricingItem,
    ExtractedStakeholderItem,
    StructuredExtractionResult,
)

T = TypeVar("T", bound=BaseModel)

# Preserved exact category and strategy definitions from original app.py, plus phased pricing
CATEGORIES: dict[str, list[str]] = {
    "pricing": ["expensive", "price", "budget", "discount", "cost", "pricing", "fee", "rate"],
    "security": ["security", "compliance", "data protection", "soc 2", "iso 27001", "gdpr", "residency", "encryption"],
    "competitor": ["competitor", "comparing", "alternative", "evaluating", "versus", "vs "],
    "approval": ["approval", "sign-off", "pending", "sign off", "board", "committee"],
}

STRATEGIES: list[tuple[str, list[str]]] = [
    ("discount", ["discount", "lower price", "price cut", "rebate"]),
    ("phased pricing", ["phased", "phase", "installment", "milestone", "pilot tier", "staged"]),
    ("long-term value", ["value", "roi", "tco", "return on investment", "payback"]),
    ("competitor comparison", ["compare", "comparison", "differentiator", "matrix", "alternative"]),
    ("security documentation", ["certif", "documentation", "soc 2", "iso", "whitepaper", "audit report"]),
    ("involve decision-maker", ["director", "decision-maker", "executive", "cfo", "cto", "sponsor"]),
]

STRATEGY_RECOMMENDATIONS: dict[str, str] = {
    "long-term value": "Explain long-term business value and ROI",
    "security documentation": "Prepare verified security documentation (SOC 2 / ISO / data residency)",
    "competitor comparison": "Compare capabilities fairly against the evaluated alternative",
    "involve decision-maker": "Arrange a meeting with the decision-maker",
    "phased pricing": "Propose phased pricing or milestone-based rollout",
    "discount": "Evaluate discount impact carefully (historically lower win rate in small sample)",
}

KNOWN_ROLES = [
    "IT Manager",
    "Sales Director",
    "CFO",
    "CTO",
    "CEO",
    "CISO",
    "VP Engineering",
    "VP Sales",
    "Procurement Manager",
    "Security Officer",
    "Legal Counsel",
]

_COMPETITOR_RE = re.compile(
    r"(?:comparing with|using|evaluating|looking at|versus|vs\.?)\s+([A-Z][A-Za-z0-9]*(?:\s+[A-Z][A-Za-z0-9]*){0,2})"
)
_AMOUNT_RE = re.compile(
    r"(?:\$|USD\s*|EUR\s*|GBP\s*)(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)(\s*[kKmM])?"
)
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


def extract_structured_deterministic(
    text: str,
    source_name: str = "transcript",
    default_date: str | None = None,
) -> StructuredExtractionResult:
    """
    Deterministic rule-based extraction covering all 15 required fields.
    Preserves exact legacy behavior for Customer:/Rep: lines while adding richer fields.
    """
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    objections = []
    competitors: list[ExtractedCompetitorItem] = []
    pricing_records: list[ExtractedPricingItem] = []
    budget_signals: list[str] = []
    stakeholders_map: dict[str, ExtractedStakeholderItem] = {}
    requirements: list[str] = []
    product_preferences: list[str] = []
    negotiation_details: list[str] = []
    decisions: list[str] = []
    promised_actions: list[str] = []
    follow_ups: list[ExtractedFollowUpItem] = []
    stage_changes: list[str] = []

    seen_competitors: set[str] = set()
    meeting_date = default_date
    dm = _DATE_RE.search(text)
    if dm and not meeting_date:
        meeting_date = dm.group(1)

    for idx, line in enumerate(lines):
        low = line.lower()

        # Stakeholders across all lines (word-boundary match so 'cto' never matches 'director')
        for role in KNOWN_ROLES:
            if re.search(rf"\b{re.escape(role.lower())}\b", low):
                existing = stakeholders_map.get(role)
                concerns = [
                    cat
                    for cat, kws in CATEGORIES.items()
                    if cat != "approval" and any(k in low for k in kws)
                ]
                pending = "approval" in low and ("pending" in low or "need" in low or "wait" in low)
                influence = "high" if role in ("CFO", "CTO", "CEO", "CISO", "Sales Director", "VP Engineering", "VP Sales") else "medium"
                decision_role = (
                    "decision_maker"
                    if role in ("CFO", "CTO", "CEO", "Sales Director", "VP Sales")
                    else ("evaluator" if role in ("IT Manager", "Security Officer", "CISO") else "influencer")
                )
                if existing is None:
                    stakeholders_map[role] = ExtractedStakeholderItem(
                        role=role,
                        influence=influence,
                        decision_role=decision_role,
                        concerns=sorted(set(concerns)),
                        pending_approval=pending,
                        evidence_quote=line[:240],
                    )
                else:
                    existing.concerns = sorted(set(existing.concerns) | set(concerns))
                    existing.pending_approval = existing.pending_approval or pending

        # Legacy-compatible Customer:/Rep: extraction
        if low.startswith("customer:"):
            quote_body = line[9:].strip()
            resp = next(
                (x[4:].strip() for x in lines[idx + 1 : idx + 2] if x.lower().startswith("rep:")),
                None,
            )
            strat = None
            if resp:
                rl = resp.lower()
                strat = next((s for s, ks in STRATEGIES if any(k in rl for k in ks)), None)

            for cat, kws in CATEGORIES.items():
                if any(k in low for k in kws):
                    comp_name = None
                    if cat == "competitor":
                        m = _COMPETITOR_RE.search(line)
                        if m:
                            comp_name = m.group(1).strip()
                            if comp_name not in seen_competitors:
                                seen_competitors.add(comp_name)
                                competitors.append(
                                    ExtractedCompetitorItem(
                                        name=comp_name,
                                        context_quote=quote_body,
                                        positioning_note="Mentioned in customer comparison",
                                    )
                                )
                    severity = "high" if ("pending" in low or "blocker" in low or "exceeds" in low) else "medium"
                    objections.append(
                        {
                            "category": cat,
                            "severity": severity,
                            "quote": quote_body,
                            "response": resp,
                            "strategy": strat,
                            "detail": comp_name,
                            "evidence_source": source_name,
                        }
                    )

            # Pricing & budget signals (unknown amount stays None, never 0)
            if any(k in low for k in CATEGORIES["pricing"]):
                amt_match = _AMOUNT_RE.search(line)
                parsed_amt: float | None = None
                if amt_match:
                    raw_num = float(amt_match.group(1).replace(",", ""))
                    suffix = (amt_match.group(2) or "").strip().lower()
                    if suffix == "k":
                        raw_num *= 1000.0
                    elif suffix == "m":
                        raw_num *= 1_000_000.0
                    parsed_amt = raw_num
                pricing_records.append(
                    ExtractedPricingItem(
                        amount=parsed_amt,
                        currency="USD",
                        context=quote_body,
                        discount_requested=("discount" in low),
                    )
                )
                if "budget" in low:
                    budget_signals.append(quote_body)

            if any(w in low for w in ("require", "need ", "must have", "integration", "sso", "audit")):
                requirements.append(quote_body)
            if any(w in low for w in ("prefer", "like the", "cloud", "on-prem", "deployment")):
                product_preferences.append(quote_body)
            if any(w in low for w in ("contract", "term", "discount", "annual", "payment", "msa")):
                negotiation_details.append(quote_body)

        # Rep commitments / follow-ups
        if low.startswith("rep:") or low.startswith("action:") or low.startswith("follow-up:"):
            body = line.split(":", 1)[1].strip() if ":" in line else line
            if any(w in low for w in ("will send", "i will", "follow up", "schedule", "share ", "prepare", "action:")):
                promised_actions.append(body)
                is_missed = "overdue" in low or "missed" in low
                dm_line = _DATE_RE.search(line)
                follow_ups.append(
                    ExtractedFollowUpItem(
                        title=body[:240],
                        owner_role="Sales Rep",
                        due_date=dm_line.group(1) if dm_line else None,
                        is_missed=is_missed,
                        source_quote=line[:240],
                    )
                )

        if any(w in low for w in ("decided", "agreed", "approved", "sign-off granted")):
            decisions.append(line)
        if any(w in low for w in ("moved to", "stage:", "advancing to", "shortlisted", "procurement")):
            stage_changes.append(line)

    # Heuristic sentiment & interest level with explicit uncertainty
    full_low = text.lower()
    pos_hits = sum(full_low.count(w) for w in ("great", "excited", "good fit", "approved", "interested", "aligned"))
    neg_hits = sum(full_low.count(w) for w in ("expensive", "concern", "blocker", "delayed", "worried", "stalled", "cancelled"))
    if pos_hits > neg_hits + 1:
        sentiment = "positive"
        interest = "high"
    elif neg_hits > pos_hits + 1:
        sentiment = "cautious" if "approved" in full_low or "value" in full_low else "negative"
        interest = "low" if "cancelled" in full_low or "walk away" in full_low else "medium"
    elif pos_hits or neg_hits:
        sentiment = "cautious"
        interest = "medium"
    else:
        sentiment = "unknown"
        interest = "unknown"

    return StructuredExtractionResult(
        objections=objections,
        competitors=competitors,
        pricing=pricing_records,
        budget_signals=budget_signals[:10],
        stakeholders=list(stakeholders_map.values()),
        requirements=requirements[:10],
        product_preferences=product_preferences[:10],
        negotiation_details=negotiation_details[:10],
        decisions=decisions[:10],
        promised_actions=promised_actions[:10],
        follow_ups=follow_ups[:10],
        meeting_date=meeting_date,
        stage_changes=stage_changes[:10],
        sentiment=sentiment,
        interest_level=interest,
        sentiment_uncertainty="Heuristic keyword estimate only; no tone/prosody data available.",
    )


class LocalChatModel(ChatModel):
    metadata = ProviderMetadata(
        mode="local-deterministic",
        provider_name="local",
        model_name="deterministic-rules-v1",
        embedding_model="local-lexical-hashing",
        is_fallback=False,
    )

    def generate_structured(
        self,
        prompt: str,
        schema_cls: type[T],
        system_prompt: str = "",
    ) -> T:
        if schema_cls is StructuredExtractionResult:
            return extract_structured_deterministic(prompt)  # type: ignore[return-value]
        raise NotImplementedError(f"LocalChatModel does not synthesize schema {schema_cls.__name__}")

    def generate_text(self, prompt: str, system_prompt: str = "") -> str:
        return "Local deterministic mode active: output generated from verified rules and stored records."


class LocalEmbeddingModel(EmbeddingModel):
    """Deterministic feature-hashing lexical vector of configurable dimension."""

    def __init__(self, dim: int | None = None) -> None:
        self.dim = dim or settings.EMBEDDING_DIM
        self.model_name = "local-lexical-hashing"
        self.is_lexical = True

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = re.findall(r"[a-z0-9]{2,}", text.lower())
        if not tokens:
            return vec
        # Unigrams + bigrams via signed feature hashing
        features = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            val = int.from_bytes(digest, "big")
            idx = val % self.dim
            sign = 1.0 if ((val >> 63) & 1) == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            inv = 1.0 / norm
            vec = [round(v * inv, 6) for v in vec]
        return vec

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_one(text)
