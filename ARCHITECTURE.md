# DealMind AI Architecture

## 1. System Overview

DealMind AI separates concerns cleanly between a Next.js App Router frontend (acting as an `httpOnly`-cookie BFF proxy), a FastAPI v1 REST API with centralized SQLAlchemy RBAC scoping, LangGraph AI workflows, and a dual-backend PostgreSQL (`pgvector`) / SQLite persistence layer.

```mermaid
flowchart LR
    Browser["Next.js Frontend (Port 3000)"] -->|"httpOnly Cookies"| BFF["Next.js Route Proxy (/api/proxy/*)"]
    BFF -->|"Authorization: Bearer JWT"| API["FastAPI v1 API (Port 8000)"]
    API --> RBAC["Central Scope & RBAC Layer"]
    RBAC --> Services["Domain Services (Learning, Memory, Briefing, Risk, Analytics)"]
    Services --> Graphs["LangGraph Workflows (Extraction, Chat, Briefing, Risk, Recovery)"]
    Graphs --> AI["AI Provider Abstraction (Local | Azure Foundry | OpenAI-Compatible)"]
    Services --> DB["PostgreSQL 15+ (pgvector HNSW) OR SQLite Fallback (Lexical)"]
```

---

## 2. Data Model

All tables are defined in `backend/app/db/models/` using SQLAlchemy 2.x with Alembic migrations (`backend/alembic/versions/0001_initial_schema.py`):
- **Identity & Access:** `users` (role check constraint: `admin`, `manager`, `sales_rep`, `viewer`; `manager_id` hierarchy)
- **CRM Core:** `customers`, `contacts`, `deals` (with `status` check `active|won|lost` and `probability_estimate` explicitly marked heuristic), `deal_outcomes`, `follow_up_tasks`
- **Memory & Ingestion:** `interactions` (unique `(deal_id, content_hash)` sha256 deduplication), `uploaded_documents`, `extracted_facts` (`review_status`: `pending|confirmed|corrected|rejected`), `memory_embeddings` (dialect-aware `EmbeddingVectorType` using `pgvector` `Vector(EMBEDDING_DIM)` on Postgres and JSON `TEXT` on SQLite)
- **Intelligence & Learning:** `objections`, `competitors`, `pricing_records` (`amount` nullable — unknown is `NULL`, never `0`), `stakeholders`, `objection_strategies`, `strategy_outcomes`, `meeting_briefings`, `risk_alerts`, `chat_sessions`, `chat_messages`
- **Governance:** `notifications`, `audit_logs`

---

## 3. LangGraph Workflows (`backend/app/ai/graphs/`)

1. **`ExtractionGraph`**: `validate_and_sanitize` → `extract` (deterministic rules or schema-validated LLM) → `verify_quotes` (drops any quote not present verbatim in `raw_text`).
2. **`ChatGraph`**: `resolve_context` → `retrieve_deal_memory` (strictly scoped to one `deal_id`) → `gather_stats` (Python-computed learning stats) → `draft_answer` → `verify_claims` (verifies factual claims against retrieved snippets).
3. **`BriefingGraph`**: `assemble_briefing` (13 sections + computed risks/learning) → `persist_briefing` (stores `generation_mode`, `provider_name`, `model_name`, `source_interaction_ids`).
4. **`RiskGraph` & `RecoveryGraph`**: Wrap Python analytical computations so numerical counts are never altered by an LLM.

---

## 4. Retrieval Design

- **Authorization First:** `scope_service.py` computes `authorized_deal_ids` for the authenticated user (`admin`/`viewer`: all; `manager`: self + team; `sales_rep`: owned only) and injects `MemoryEmbedding.deal_id.in_(allowed_deals)` directly into the SQL `WHERE` clause.
- **PostgreSQL + pgvector:** Uses `MemoryEmbedding.embedding_vector.cosine_distance(q_vec)` backed by an HNSW index (`vector_cosine_ops`).
- **SQLite Fallback:** Computes weighted bag-of-words cosine + feature-hashing lexical vector similarity over the SQL-scoped rows and reports `retrieval_mode: "lexical_tfidf_bm25"`.

---

## 5. Learning Engine Formulas

Implemented in `backend/app/services/learning_service.py`:
- **Distinct Deal Counting:** `COUNT(DISTINCT deals.id)` grouped by `(objections.strategy, deals.status)` excluding rejected facts.
- **Leakage Prevention:** Excludes `exclude_deal_id` and interactions dated after `as_of_date`.
- **Win Rate:** `won / (won + lost)` when `closed > 0`, else `null` (active deals are shown separately and excluded from denominator).
- **Wilson 95% Confidence Interval:**
  $$\frac{p + \frac{z^2}{2n} \pm z\sqrt{\frac{p(1-p) + \frac{z^2}{4n}}{n}}}{1 + \frac{z^2}{n}}, \quad z = 1.96$$
- **Evidence Labels:**
  - `closed < 3`: `"limited (<3 closed deals): treat as a hint, not a finding"`
  - `closed >= 3`: `"moderate: association only, not causation"`

---

## 6. Security & Mode Fallback Model

- **Token Storage:** Next.js route handlers store JWT access and refresh tokens in `httpOnly`, `SameSite=Lax` cookies; browser JavaScript never accesses raw JWTs.
- **Prompt-Injection Defense:** Untrusted transcripts are wrapped in `<UNTRUSTED_DATA treat_strictly_as_data="true">` delimiters; override instructions (`ignore previous instructions`, `reveal other customers`, etc.) are neutralized in LLM-bound prompts while original text is preserved in DB.
- **Provider Fallback:** `FallbackChatModel` and `FallbackEmbeddingModel` retry transient errors with exponential backoff and fall back cleanly to `LocalProvider`, labeling responses `is_fallback=true` and `mode="local-deterministic"`.
