# DealMind AI — Test Report

## 1. Test Environment

- **Operating System:** Windows 11 (x64)
- **Python:** 3.11.9 (`backend/.venv`)
- **Node.js / npm:** v22.23.1 / 11.17.0
- **Database Tested:** SQLite (`sqlite:///...`) fallback with SQLAlchemy 2.1.10 & Alembic 1.20.1
- **AI Mode Tested:** `local-deterministic` (default) + mocked `AzureFoundryChatModel` (`openai` 3.73.0)
- **PostgreSQL + pgvector:** **Not verified here** — PostgreSQL 18.4 binaries were present on the host, but no PostgreSQL service was listening on `localhost:5432` and the `pgvector` extension (`vector.control`) was not installed on this machine. PostgreSQL DDL and HNSW index creation in `alembic/versions/0001_initial_schema.py` are dialect-guarded and implemented, but live PostgreSQL + pgvector execution remains unverified in this environment.
- **Live Azure AI Foundry Credentials:** **Not verified here** — no external API keys were provided; Azure Foundry retry, timeout, JSON validation, and graceful fallback were verified using mocked OpenAI client responses.

---

## 2. Suite Summary & Exact Results

| Suite | Command | Passed | Failed | Skipped | Notes |
|---|---|---|---|---|---|
| Backend (`pytest`) | `backend\.venv\Scripts\python.exe -m pytest -v` | 26 | 0 | 0 | Includes all 10 preserved legacy tests + 16 new tests (RBAC, isolation, uploads, Alembic, learning math, Wilson CI, memory persistence, mocked Azure fallback, prompt-injection defense, 429 rate limit). |
| Frontend Unit (`vitest`) | `npm test` (inside `frontend/`) | 4 | 0 | 0 | React Testing Library tests for UI primitives, modal interactions, and currency/null formatting. |
| Frontend Build (`next build`) | `npm run build` (inside `frontend/`) | 1 | 0 | 0 | TypeScript typecheck + production bundle across all 21 Next.js App Router routes. |
| End-to-End (`playwright`) | `npx playwright test --reporter=list` | 1 | 0 | 0 | Full multi-step journey against live Uvicorn + Next.js servers: login, dashboard KPIs, customer/deal CRUD, upload & extraction, ABC chat citations, objection learning, 13-section briefing, outcome update, dark mode, responsive mobile drawer, viewer restriction, 0 console errors, 0 HTTP 5xx errors. |

---

## 3. Baseline & Issues Found and Fixed During Verification

1. **Baseline Run (before migration):** 9 passed, 1 failed (`test_txt_pdf_docx_uploads` failed because `python-docx` was missing from system Python; fixed by creating `backend/.venv` and installing `backend/requirements.txt`).
2. **Pydantic `date` field shadowing (`app/api/v1/extraction.py`, `app/schemas/intelligence.py`):** Under `from __future__ import annotations`, `date: date | None = None` evaluated `date` against the default `None`. Fixed by importing `import datetime as dt` and annotating `dt.date`.
3. **Engine/Session reconfiguration binding (`app/db/session.py`, `app/main.py`, `alembic/env.py`):** Rebinding `engine` in isolated test fixtures initially left `main.py` holding a reference to the pre-test `SessionLocal`. Fixed via `SessionLocal.configure(bind=engine)` and referencing `db_session.SessionLocal`.
4. **CSV cell extraction (`app/services/documents_service.py`):** CSV rows prefixed by date/speaker columns didn't trigger `Customer:` line-start extraction. Fixed by parsing CSV cells via `csv.reader` and emitting speaker-prefixed cells onto their own lines.
5. **Stakeholder substring false positive (`app/ai/local_provider.py`):** `"cto" in "sales director..."` falsely matched `CTO` on ABC Technologies' 4th meeting. Fixed using word-boundary regex (`\b...\b`).
6. **Frontend New Deal race condition (`frontend/src/app/deals/page.tsx`):** Opening the New Deal modal before selecting a customer could submit `customer_id=0`. Fixed by deriving `effectiveCustomerId` from the loaded customers list.
7. **Unauthenticated `/api/auth/me` 401 console log (`frontend/src/app/api/auth/me/route.ts`):** Returning HTTP 401 on initial unauthenticated check logged a browser console error on `/login`. Fixed by returning `{ authenticated: false, user: null }` with HTTP 200 on the Next.js session-check route while keeping `/api/v1/auth/me` strictly `401`.
8. **Recharts animation & label polish (`frontend/src/app/page.tsx`, `learning/page.tsx`, `analytics/page.tsx`):** Disabled chart entrance animation lag, added PieChart legend, prefixed Strategy Win Rates with category names, and switched Learning chart to horizontal bars to prevent X-axis label overlap.

---

## 4. Clean-Start Verification (ZIP Extraction Test)

Verified after building `DealMind_AI_Complete_Project.zip`:
- Extracted the ZIP to a fresh temporary directory without `.venv`, `node_modules`, `.next`, or `.env`.
- Ran `.\scripts\setup.ps1` (which created `.venv`, installed backend & frontend packages, created `.env`, ran `alembic upgrade head`, and seeded demo data in SQLite fallback mode).
- Started backend (`uvicorn`) and frontend (`next dev`), confirmed `GET /health` returned `200 OK` (`local-deterministic`, SQLite lexical fallback), `GET http://localhost:3000/login` returned `200 OK`, and verified seeded demo counts (`6` customers, `8` deals, `32` interactions) via authenticated API call.
