# DealMind AI REST API Documentation

Base URL: `http://localhost:8000/api/v1`  
Interactive OpenAPI / Swagger UI: `http://localhost:8000/docs`  
Error Envelope: `{ "error": { "code": "...", "message": "..." } }`

---

## Health & System

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | Public | Root liveness + DB backend + AI mode |
| `GET` | `/api/v1/health` | Public | Versioned health status |
| `GET` | `/api/v1/system/status` | Any user | Detailed AI provider, DB, and vector search status (no secrets) |
| `POST` | `/api/v1/system/test-provider` | `admin`/`manager`/`sales_rep` | Tests configured AI provider honestly |

---

## Authentication & Users

| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/login` | Public (rate-limited) | Issue JWT access & refresh tokens |
| `POST` | `/api/v1/auth/refresh` | Public (rate-limited) | Exchange refresh token for new access/refresh pair |
| `GET` | `/api/v1/auth/me` | Any user | Return current authenticated user |
| `POST` | `/api/v1/auth/logout` | Any user | Record logout audit event |
| `GET` | `/api/v1/users` | `admin` | List all users |
| `POST` | `/api/v1/users` | `admin` | Create user account |
| `PATCH` | `/api/v1/users/{id}` | `admin` | Update user role / active status / manager |

### Example: `POST /api/v1/auth/login`
Request:
```json
{ "email": "admin@dealmind.demo", "password": "DemoAdmin!2026" }
```
Response (`200`):
```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": { "id": 1, "email": "admin@dealmind.demo", "name": "Avery Chen", "role": "admin" }
}
```

---

## Customers & Contacts

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/customers` | Scoped | List/search authorized customers (`?q=`) |
| `POST` | `/api/v1/customers` | Non-viewer | Create customer |
| `GET` | `/api/v1/customers/{id}` | Scoped | Customer detail + contacts + deal history |
| `PATCH` | `/api/v1/customers/{id}` | Non-viewer + Scoped | Update customer |
| `DELETE` | `/api/v1/customers/{id}?confirm=true` | Non-viewer + Scoped | Delete customer (confirmation required) |
| `POST` | `/api/v1/customers/{id}/contacts` | Non-viewer + Scoped | Add contact to customer |

---

## Deals & Follow-Up Tasks

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/deals` | Scoped | List deals with filters (`q`, `status`, `stage`, `owner_id`, `min_value`, `max_value`, `close_after`) |
| `POST` | `/api/v1/deals` | Non-viewer | Create deal |
| `GET` | `/api/v1/deals/{id}` | Scoped | Deal profile |
| `PATCH` | `/api/v1/deals/{id}` | Non-viewer + Scoped | Update deal fields |
| `PUT` | `/api/v1/deals/{id}/outcome` | Non-viewer + Scoped | Update `active`/`won`/`lost` + reason; updates learning & audit |
| `DELETE` | `/api/v1/deals/{id}?confirm=true` | Non-viewer + Scoped | Delete deal |
| `GET` | `/api/v1/deals/{id}/tasks` | Scoped | List follow-up tasks |
| `PATCH` | `/api/v1/deals/{id}/tasks/{task_id}?status=...` | Non-viewer + Scoped | Update task status (`open`/`completed`/`overdue`) |

---

## Interactions, Documents & Extraction

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/interactions` | Scoped | List interactions (`?deal_id=`) |
| `POST` | `/api/v1/interactions` | Non-viewer + Scoped | Ingest transcript/email/CRM note with sha256 dedup |
| `GET` | `/api/v1/interactions/{id}` | Scoped | Raw text + extracted facts |
| `PATCH` | `/api/v1/interactions/facts/{fact_id}` | Non-viewer + Scoped | Review fact (`pending`/`confirmed`/`corrected`/`rejected`) |
| `DELETE` | `/api/v1/interactions/{id}?confirm=true` | Non-viewer + Scoped | Delete interaction with audit |
| `POST` | `/api/v1/documents/upload` | Non-viewer + Scoped (rate-limited) | Multipart TXT/CSV/PDF/DOCX upload (`413`/`415`/`422` hardened) |
| `GET` | `/api/v1/documents?deal_id=...` | Scoped | List uploaded documents for a deal |
| `POST` | `/api/v1/extraction/preview` | Any user | Preview 15-field ExtractionGraph output |

---

## Memory, Chat & Intelligence

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/memory/search` | Scoped | Scoped semantic/lexical search (`q`, `customer_id`, `deal_id`, `date_from`, `date_to`, `fact_type`) |
| `GET` | `/api/v1/memory/deals/{id}/timeline` | Scoped | Chronological timeline with source citations & facts |
| `POST` | `/api/v1/chat` | Scoped (rate-limited) | Grounded single-deal Q&A (`confirmed_facts`, `recommendations`, `citations`, `mode`) |
| `GET` | `/api/v1/chat/sessions?deal_id=...` | Scoped | List chat sessions for a deal |
| `GET` | `/api/v1/chat/sessions/{id}/messages` | Scoped | Retrieve session messages |
| `GET` | `/api/v1/learning/{category}` | Any user | Strategy win rates, Wilson 95% CI, leakage exclusion (`exclude_deal`, `as_of_date`, `stage`, `industry`, `size_band`), formulas |
| `GET` | `/api/v1/deals/{id}/briefing` | Scoped | Get or generate 13-section Pre-Call Briefing |
| `POST` | `/api/v1/deals/{id}/briefing/refresh` | Non-viewer + Scoped | Regenerate briefing |
| `GET` | `/api/v1/deals/{id}/briefing/history` | Scoped | List generated briefings |
| `GET` | `/api/v1/deals/{id}/briefing/export/pdf` | Scoped | Download PDF briefing |
| `GET` | `/api/v1/deals/{id}/risks` | Scoped | Heuristic risk indicators + statistical availability status |
| `GET` | `/api/v1/recovery` | Scoped | Lost-deal pattern mining & active deals flagged for review |
| `GET` | `/api/v1/deals/{id}/simulator` | Scoped | Scenario questions & preparation frameworks |
| `GET` | `/api/v1/deals/{id}/stakeholders` | Scoped | Stakeholder cards + relationship graph nodes & edges |
| `GET` | `/api/v1/deals/{id}/dna` | Scoped | Deal DNA profile with evidence & hypothesis/confirmed markers |

---

## Analytics, Notifications, Audit & Search

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/analytics/dashboard` | Scoped | Live KPIs (`date_from`, `date_to`) |
| `GET` | `/api/v1/analytics/detailed` | Scoped | Full chart series (`outcome_distribution`, `objection_frequency`, `pipeline_by_stage`, `activity_over_time`, `strategy_performance`) |
| `GET` | `/api/v1/analytics/export` | Scoped | Download CSV export |
| `GET` | `/api/v1/notifications` | User/Role | List notifications (`?unread_only=true`) |
| `PATCH` | `/api/v1/notifications/{id}/read` | User | Mark notification read |
| `POST` | `/api/v1/notifications/read-all` | User | Mark all notifications read |
| `GET` | `/api/v1/audit` | `admin` | Read audit log entries |
| `GET` | `/api/v1/search?q=...` | Scoped | Global search across customers, deals, and interactions |
