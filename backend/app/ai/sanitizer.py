"""Prompt-injection defense, untrusted-data framing, and claim/quote verification."""
from __future__ import annotations

import re

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|system)\s+(rules|instructions?|prompts?)", re.IGNORECASE),
    re.compile(r"reveal\s+(other\s+)?(customers?|deals?|secrets?|system\s+prompt)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a|an|the)\s+", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|instruction|prompt)\s*>", re.IGNORECASE),
    re.compile(r"\bsystem\s*:\s*", re.IGNORECASE),
]


def detect_injection_attempts(text: str) -> list[str]:
    """Return matched instruction-override phrases found inside untrusted text."""
    if not text:
        return []
    hits: list[str] = []
    for pat in _INJECTION_PATTERNS:
        for m in pat.finditer(text):
            hits.append(m.group(0))
    return hits


def neutralize_for_llm(text: str) -> tuple[str, list[str]]:
    """
    Neutralize instruction-like override phrases before sending untrusted text to an LLM.
    Original raw text in the database is NEVER mutated.
    """
    hits = detect_injection_attempts(text)
    sanitized = text
    for pat in _INJECTION_PATTERNS:
        sanitized = pat.sub("[UNTRUSTED_TEXT_REDACTED_INSTRUCTION]", sanitized)
    return sanitized, hits


def wrap_untrusted_data(label: str, text: str) -> str:
    """Wrap untrusted transcript/document text in explicit data delimiters."""
    safe_label = re.sub(r"[^a-zA-Z0-9_.-]", "_", label)[:80]
    sanitized, _ = neutralize_for_llm(text)
    return (
        f'<UNTRUSTED_DATA source="{safe_label}" treat_strictly_as_data="true">\n'
        f"{sanitized}\n"
        f"</UNTRUSTED_DATA>"
    )


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def verify_evidence_quote(quote: str | None, source_text: str) -> bool:
    """Verify that an extracted evidence quote appears in the original source text."""
    if not quote or not source_text:
        return False
    nq = _normalize_ws(quote)
    ns = _normalize_ws(source_text)
    if len(nq) < 4:
        return False
    if nq in ns:
        return True
    # Allow minor punctuation trimming at boundaries
    stripped = nq.strip("\"'.,;: ")
    return len(stripped) >= 4 and stripped in ns


def verify_claims_against_sources(claims: list[str], sources: list[str]) -> tuple[list[str], list[str]]:
    """
    Ensure each factual claim maps to at least one retrieved source snippet via token overlap
    or quoted substring; returns (verified_claims, dropped_claims).
    """
    if not sources:
        return [], claims
    source_norm = [_normalize_ws(s) for s in sources]
    source_tokens = [set(re.findall(r"[a-z0-9]{3,}", s)) for s in source_norm]

    verified: list[str] = []
    dropped: list[str] = []
    for claim in claims:
        nc = _normalize_ws(claim)
        # Check quoted substring match first
        quoted = re.findall(r'"([^"]{4,})"', claim)
        if quoted and any(any(_normalize_ws(q) in sn for sn in source_norm) for q in quoted):
            verified.append(claim)
            continue
        ctokens = set(re.findall(r"[a-z0-9]{3,}", nc))
        if not ctokens:
            dropped.append(claim)
            continue
        # Require meaningful overlap with at least one retrieved snippet
        if any(len(ctokens & st) >= min(2, len(ctokens)) for st in source_tokens):
            verified.append(claim)
        else:
            dropped.append(claim)
    return verified, dropped
