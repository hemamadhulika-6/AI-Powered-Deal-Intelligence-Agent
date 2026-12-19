"""Scoped memory retrieval: pgvector cosine on PostgreSQL, TF-IDF/BM25 lexical on SQLite fallback."""
from __future__ import annotations

import collections
import json
import math
import re
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.provider import EmbeddingModel, get_ai_providers
from app.db.models import Customer, Deal, ExtractedFact, Interaction, MemoryEmbedding, User
from app.db.session import detect_vector_support
from app.services.scope_service import authorized_deal_ids


def chunk_text(text: str, chunk_size: int = 700, overlap: int = 100) -> list[str]:
    clean = text.strip()
    if not clean:
        return []
    if len(clean) <= chunk_size:
        return [clean]
    chunks: list[str] = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        chunks.append(clean[start:end])
        if end == len(clean):
            break
        start = max(0, end - overlap)
    return chunks


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]{2,}", text.lower())


def _cosine_dense(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def _bow_cosine(q_tokens: collections.Counter, doc_tokens: collections.Counter) -> float:
    if not q_tokens or not doc_tokens:
        return 0.0
    dot = sum(q_tokens[k] * doc_tokens[k] for k in q_tokens)
    na = math.sqrt(sum(v * v for v in q_tokens.values()))
    nb = math.sqrt(sum(v * v for v in doc_tokens.values()))
    return dot / (na * nb) if na and nb else 0.0


def index_interaction_embeddings(
    db: Session,
    interaction: Interaction,
    embed_model: EmbeddingModel | None = None,
) -> int:
    if embed_model is None:
        _, embed_model = get_ai_providers()

    chunks = chunk_text(interaction.raw_text)
    if not chunks:
        return 0
    vectors = embed_model.embed_texts(chunks)
    for idx, (chunk, vec) in enumerate(zip(chunks, vectors)):
        db.add(
            MemoryEmbedding(
                interaction_id=interaction.id,
                deal_id=interaction.deal_id,
                customer_id=interaction.customer_id,
                chunk_index=idx,
                text_chunk=chunk,
                embedding_json=json.dumps(vec),
                embedding_vector=vec,
                embedding_model=embed_model.model_name,
                is_lexical=embed_model.is_lexical,
            )
        )
    return len(chunks)


def search_memory(
    db: Session,
    user: User,
    query: str,
    *,
    customer_id: int | None = None,
    deal_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    fact_type: str | None = None,
    limit: int = 8,
    embed_model: EmbeddingModel | None = None,
) -> dict:
    """
    Search interaction memory strictly within the user's authorized scope.
    Metadata filters (customer_id, deal_id, date_from, date_to, fact_type) are enforced in SQL.
    """
    allowed_deals = authorized_deal_ids(db, user)
    if not allowed_deals:
        return {"retrieval_mode": "none", "results": []}

    stmt = (
        select(MemoryEmbedding, Interaction, Deal, Customer)
        .join(Interaction, Interaction.id == MemoryEmbedding.interaction_id)
        .join(Deal, Deal.id == MemoryEmbedding.deal_id)
        .join(Customer, Customer.id == MemoryEmbedding.customer_id)
        .where(MemoryEmbedding.deal_id.in_(allowed_deals))
    )

    if customer_id is not None:
        stmt = stmt.where(MemoryEmbedding.customer_id == customer_id)
    if deal_id is not None:
        stmt = stmt.where(MemoryEmbedding.deal_id == deal_id)
    if date_from is not None:
        stmt = stmt.where(Interaction.interaction_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Interaction.interaction_date <= date_to)
    if fact_type:
        fact_interaction_ids = select(ExtractedFact.interaction_id).where(
            ExtractedFact.fact_type == fact_type,
            ExtractedFact.review_status != "rejected",
        )
        stmt = stmt.where(Interaction.id.in_(fact_interaction_ids))

    vec_status = detect_vector_support(db)
    if embed_model is None:
        _, embed_model = get_ai_providers()
    q_vec = embed_model.embed_query(query)

    # PostgreSQL pgvector native cosine distance path
    if vec_status.get("vector_search_enabled"):
        rows = db.execute(
            stmt.order_by(MemoryEmbedding.embedding_vector.cosine_distance(q_vec)).limit(limit)
        ).all()
        results = []
        for emb, inter, deal, cust in rows:
            stored_vec = json.loads(emb.embedding_json) if emb.embedding_json else []
            score = round(max(0.0, _cosine_dense(q_vec, stored_vec)), 4)
            results.append(
                {
                    "interaction_id": inter.id,
                    "deal_id": deal.id,
                    "deal_name": deal.name,
                    "customer_id": cust.id,
                    "customer_name": cust.name,
                    "date": inter.interaction_date.isoformat(),
                    "source_type": inter.source_type,
                    "source_name": inter.source_name,
                    "snippet": emb.text_chunk[:400],
                    "score": score,
                    "embedding_model": emb.embedding_model,
                }
            )
        return {"retrieval_mode": vec_status["retrieval_mode"], "results": results}

    # Lexical TF-IDF/BM25 + BoW cosine + hashing vector hybrid on SQLite fallback
    rows = db.execute(stmt.order_by(Interaction.interaction_date.desc())).all()
    q_toks = collections.Counter(_tokenize(query))
    scored: list[tuple[float, MemoryEmbedding, Interaction, Deal, Customer]] = []
    for emb, inter, deal, cust in rows:
        d_toks = collections.Counter(_tokenize(emb.text_chunk))
        bow = _bow_cosine(q_toks, d_toks)
        stored_vec = json.loads(emb.embedding_json) if emb.embedding_json else []
        lex_cos = max(0.0, _cosine_dense(q_vec, stored_vec)) if stored_vec else 0.0
        score = round(0.75 * bow + 0.25 * lex_cos, 4)
        if score > 0.03:
            scored.append((score, emb, inter, deal, cust))

    scored.sort(key=lambda x: (-x[0], x[2].interaction_date))
    results = []
    for score, emb, inter, deal, cust in scored[:limit]:
        results.append(
            {
                "interaction_id": inter.id,
                "deal_id": deal.id,
                "deal_name": deal.name,
                "customer_id": cust.id,
                "customer_name": cust.name,
                "date": inter.interaction_date.isoformat(),
                "source_type": inter.source_type,
                "source_name": inter.source_name,
                "snippet": emb.text_chunk[:400],
                "score": score,
                "embedding_model": emb.embedding_model,
            }
        )
    return {"retrieval_mode": vec_status["retrieval_mode"], "results": results}
