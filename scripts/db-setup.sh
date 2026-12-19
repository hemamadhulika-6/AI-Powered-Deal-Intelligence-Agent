#!/usr/bin/env bash
set -euo pipefail

PG_USER="${1:-postgres}"
DB_NAME="${2:-dealmind}"
APP_USER="${3:-dealmind}"
APP_PASS="${4:-dealmind_local_dev}"

if ! command -v psql >/dev/null 2>&1; then
  echo "psql not found. Install PostgreSQL 15+ with pgvector:"
  echo "  macOS (Homebrew): brew install postgresql@16 pgvector"
  echo "  Ubuntu/Debian:    sudo apt install postgresql postgresql-16-pgvector"
  echo "Or use SQLite fallback in .env: DATABASE_URL=sqlite:///./dealmind.db"
  exit 1
fi

psql -U "$PG_USER" -h localhost <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '$APP_USER') THEN
    CREATE ROLE $APP_USER WITH LOGIN PASSWORD '$APP_PASS';
  END IF;
END \$\$;
SELECT 'CREATE DATABASE $DB_NAME OWNER $APP_USER' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$DB_NAME')\gexec
\c $DB_NAME
CREATE EXTENSION IF NOT EXISTS vector;
SQL

echo "Done. Set DATABASE_URL=postgresql+psycopg://$APP_USER:$APP_PASS@localhost:5432/$DB_NAME in .env"
