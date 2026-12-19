# DealMind AI

**DealMind AI** is a self-learning enterprise deal intelligence agent for B2B sales teams. It converts scattered call transcripts, emails, CRM notes, and documents into persistent deal memory, evidence-linked objection learning, and actionable pre-call briefings.

> Note on local runtime: This project deliberately does not use Docker; everything runs natively on a standard laptop with Python, Node.js, and PostgreSQL (or SQLite fallback).

---

## Problem & Solution

Sales teams lose institutional deal knowledge across call recordings, email threads, and CRM notes. When a rep prepares for a high-stakes call or a deal changes owners, critical context—past objections, competitor mentions, stakeholder approvals, and pricing concessions—is hard to retrieve and verify.

**DealMind AI** solves this by providing:
- **Persistent Deal Memory:** Chronological timelines and scoped semantic/lexical search per deal and customer, with strict SQL-level tenant/deal isolation.
- **Connected Customer Intelligence:** Stakeholder influence & pending approval maps, Deal DNA profiles, and cross-interaction fact review workflows (`pending` → `confirmed` / `corrected` / `rejected`).
- **Self-Learning from Won & Lost Deals:** Aggregates distinct closed-deal outcomes per objection strategy with Wilson 95% confidence intervals, point-in-time and deal-exclusion leakage prevention, and honest small-sample labels.
- **Evidence-Based Objection Recommendations:** Separates verified **Confirmed Facts** (with `[YYYY-MM-DD · source]` citations) from **Recommendations** (correlational historical observations, never causal claims).
- **Instant Pre-Call Intelligence:** 13-section Pre-Call Briefing with source references and server-side PDF export, plus Meeting Simulator scenarios and Deal Recovery warnings.
- **Explainable Risk Indicators:** Heuristic risk flags with explicit evidence citations and recommended next steps, kept separate from statistical analysis until sufficient closed-deal volume exists.

---

## Tech Stack (Exact Versions Used)

- **Backend:** Python 3.11.9, FastAPI 0.168.3, Uvicorn 0.58.0, Pydantic 2.14.4, Pydantic Settings 2.16.4
- **Database & Migrations:** SQLAlchemy 2.1.10, Alembic 1.20.1, psycopg 3.3.10, pgvector 0.5.1 (PostgreSQL 15+ primary; SQLite fallback built in)
- **AI & Orchestration:** LangGraph 1.3.4, langchain-core 1.9.5, openai 3.73.0, azure-identity 1.27.1 (with deterministic local rules + lexical hashing embeddings by default)
- **Auth & Security:** Argon2 (`argon2-cffi` 25.1.0), JWT (`PyJWT` 2.15.1), sliding-window rate limiting, `httpOnly` cookie BFF proxy
- **Document Parsing & PDF Export:** `pypdf` 7.4.1, `python-docx` 1.2.0, `reportlab` 5.1.3
- **Frontend:** Next.js 14.2.23 (App Router), React 18.3.1, TypeScript 5.7, Tailwind CSS 3.4, TanStack Query 5.62+, Recharts 2.15+, Lucide Icons
- **Testing:** pytest 9.2.0, Vitest 2.1.9, React Testing Library 16.1, Playwright 1.49+

---

## Prerequisites

- **Python 3.11+**
- **Node.js 20+ (LTS)** and npm
- **PostgreSQL 15+ with pgvector** (recommended; automatic SQLite fallback is included if PostgreSQL is not running)

---

## Quick Start

### Windows (PowerShell)

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
.\scripts\start.ps1
```

### macOS / Linux

```bash
chmod +x scripts/*.sh
./scripts/setup.sh
./scripts/start.sh
```

---

## URLs & Demo Credentials

- **Frontend UI:** `http://localhost:3000`
- **Backend API:** `http://localhost:8000`
- **OpenAPI / Swagger Docs:** `http://localhost:8000/docs`

### Fictional Demonstration Accounts (`DEMO_MODE=true`)

| Role | Email | Password | Scope |
|---|---|---|---|
| Admin | `admin@dealmind.demo` | `DemoAdmin!2026` | Full access, users, audit logs |
| Manager | `manager@dealmind.demo` | `DemoManager!2026` | Team deals (`rep1` + `rep2`) |
| Sales Rep 1 | `rep1@dealmind.demo` | `DemoRep1!2026` | Owns ABC Technologies & flagship deals |
| Sales Rep 2 | `rep2@dealmind.demo` | `DemoRep2!2026` | Isolated portfolio (cannot access ABC Technologies) |
| Viewer | `viewer@dealmind.demo` | `DemoViewer!2026` | Read-only across workspace |

---

## Operating Modes

1. **Local Deterministic Mode (`AI_PROVIDER=local`, default):** No external API keys required. Extraction, chat, briefing, risk rules, and lexical hashing vectors run deterministically on your laptop and label every output `local-deterministic`.
2. **External AI Mode (`AI_PROVIDER=azure_foundry` or `openai_compatible`):** Uses the configured model deployment with timeouts, retries, Pydantic validation, and automatic fallback to local deterministic mode if unreachable.
3. **Database Mode:** Primary PostgreSQL 15+ with `pgvector` HNSW cosine search, or SQLite fallback (`DATABASE_URL=sqlite:///./dealmind.db`) which uses TF-IDF/BM25-style lexical retrieval and visibly displays `Vector search: DISABLED (SQLite fallback, lexical retrieval in use)`.

---

## Running Tests

```powershell
# Windows
.\scripts\test.ps1

# macOS / Linux
./scripts/test.sh
```

For End-to-End Playwright tests, start the backend and frontend and run `npm run test:e2e` inside `frontend/`.

---

## Known Limitations & Responsible-AI Notes

- **Observational Learning Only:** Win rates and Wilson intervals reflect small historical samples and never imply causation.
- **No OCR:** Scanned image-only PDFs are rejected with an explicit message explaining OCR is not supported.
- **Untrusted Input Boundary:** Uploaded transcripts and documents are framed as `<UNTRUSTED_DATA>` and checked for instruction overrides; extracted quotes are verified against source text before persistence.
- **Environment Verification Note:** See [TEST_REPORT.md](TEST_REPORT.md) for exact test runs and PostgreSQL/Azure verification boundaries.
