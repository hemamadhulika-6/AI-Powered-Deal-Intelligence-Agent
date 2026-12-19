# Local Installation & Setup Guide

This guide walks through installing and running DealMind AI natively on Windows, macOS, or Linux.

---

## 1. Prerequisites

1. **Python 3.11 or newer** (`python --version` / `python3 --version`)
2. **Node.js 20 LTS or newer** (`node --version`) and `npm`
3. **PostgreSQL 15+ with `pgvector`** *(optional — SQLite fallback works out of the box)*

---

## 2. Option A: Quick Local Setup (SQLite Fallback)

If you do not have PostgreSQL + `pgvector` running locally, `.env.example` defaults to `DATABASE_URL=sqlite:///./dealmind.db` (and `scripts/setup.ps1` / `scripts/setup.sh` also fall back automatically if PostgreSQL on `localhost:5432` is unreachable).

1. Run setup:
   - **Windows PowerShell:**
     ```powershell
     Set-ExecutionPolicy -Scope Process Bypass
     .\scripts\setup.ps1
     ```
   - **macOS / Linux:**
     ```bash
     ./scripts/setup.sh
     ```
2. Start both servers:
   - **Windows:** `.\scripts\start.ps1`
   - **macOS / Linux:** `./scripts/start.sh`
3. Open `http://localhost:3000` in your browser.

In SQLite fallback mode, the Settings page and `/api/v1/system/status` honestly report:
`Vector search: DISABLED (SQLite fallback, lexical retrieval in use)`.

---

## 3. Option B: PostgreSQL 15+ with pgvector Setup

### Windows
1. Install PostgreSQL 15+ from the official EnterpriseDB installer (`https://www.postgresql.org/download/windows/`).
2. Install `pgvector`:
   - Download or build `pgvector` binaries matching your PostgreSQL major version (`15`, `16`, `17`, or `18`), copying `vector.dll` into `C:\Program Files\PostgreSQL\<ver>\lib\` and `vector.control` + `vector--*.sql` into `C:\Program Files\PostgreSQL\<ver>\share\extension\`.
3. Run `.\scripts\db-setup.ps1` (or execute `CREATE DATABASE dealmind;` and `CREATE EXTENSION IF NOT EXISTS vector;` in `psql`).
4. Update `.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://dealmind:dealmind_local_dev@localhost:5432/dealmind
   ```
5. Re-run `.\scripts\setup.ps1` to apply Alembic migrations (`alembic upgrade head`) and seed demo data.

### macOS (Homebrew)
```bash
brew install postgresql@16 pgvector
brew services start postgresql@16
./scripts/db-setup.sh
```
Update `.env` with `DATABASE_URL=postgresql+psycopg://dealmind:dealmind_local_dev@localhost:5432/dealmind` and run `./scripts/setup.sh`.

### Linux (Ubuntu / Debian)
```bash
sudo apt update && sudo apt install -y postgresql postgresql-16-pgvector
sudo systemctl enable --now postgresql
sudo -u postgres ./scripts/db-setup.sh postgres
```

---

## 4. Environment Variables (`.env`)

Copy `.env.example` to `.env`. Key settings:
- `SECRET_KEY`: Replace placeholder before any non-local deployment.
- `DATABASE_URL`: PostgreSQL (`postgresql+psycopg://...`) or SQLite (`sqlite:///./dealmind.db`).
- `BACKEND_PORT` / `FRONTEND_PORT`: Default `8000` and `3000`.
- `AI_PROVIDER`: `local` (default), `azure_foundry`, or `openai_compatible`.
- `EMBEDDING_DIM`: Default `1536`.
- `MAX_UPLOAD_MB`: Default `10`.
- `DEMO_MODE`: `true` seeds fictional demo accounts and 32 interactions on startup.

---

## 5. Resetting Demo Data

```powershell
# Windows
.\scripts\reset-demo.ps1

# macOS / Linux
./scripts/reset-demo.sh
```

---

## 6. Common Errors & Fixes

| Symptom | Cause | Fix |
|---|---|---|
| `CREATE EXTENSION vector` permission denied | Database user lacks superuser/extension privileges | Run `CREATE EXTENSION IF NOT EXISTS vector;` as `postgres` superuser inside the `dealmind` database. |
| `Vector search: DISABLED` shown in Settings | Using SQLite or Postgres without `vector` extension | Expected in SQLite fallback; install `pgvector` and point `DATABASE_URL` to PostgreSQL to enable HNSW vector search. |
| PowerShell `running scripts is disabled` | ExecutionPolicy restriction | Run `Set-ExecutionPolicy -Scope Process Bypass`. |
| Port `3000` or `8000` already in use | Another dev server running | Change `BACKEND_PORT` / `FRONTEND_PORT` in `.env` or stop the conflicting process. |
