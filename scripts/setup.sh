#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
ENV_FILE="$ROOT_DIR/.env"
ENV_EXAMPLE="$ROOT_DIR/.env.example"

echo "=== DealMind AI Local Setup ==="

command -v python3 >/dev/null 2>&1 || { echo "Python 3.11+ is required."; exit 1; }
command -v node >/dev/null 2>&1 || { echo "Node.js 20+ is required."; exit 1; }

echo "Python: $(python3 --version)"
echo "Node:   $(node --version)"

if [ ! -f "$ENV_FILE" ]; then
  cp "$ENV_EXAMPLE" "$ENV_FILE"
  echo "Created .env from .env.example"
fi

VENV_DIR="$BACKEND_DIR/.venv"
if [ ! -x "$VENV_DIR/bin/python" ]; then
  echo "Creating Python virtual environment in backend/.venv..."
  python3 -m venv "$VENV_DIR"
fi

echo "Installing backend Python dependencies..."
"$VENV_DIR/bin/python" -m pip install --upgrade pip --quiet
"$VENV_DIR/bin/python" -m pip install -r "$BACKEND_DIR/requirements.txt" --quiet

if grep -q "^DATABASE_URL=postgresql" "$ENV_FILE"; then
  if ! (echo > /dev/tcp/127.0.0.1/5432) >/dev/null 2>&1; then
    echo "WARNING: PostgreSQL on localhost:5432 is unreachable. Switching .env to SQLite fallback."
    sed -i.bak 's|^DATABASE_URL=postgresql.*|DATABASE_URL=sqlite:///./dealmind.db|' "$ENV_FILE"
    rm -f "$ENV_FILE.bak"
  fi
fi

(
  cd "$BACKEND_DIR"
  echo "Running Alembic database migrations..."
  "$VENV_DIR/bin/python" -m alembic upgrade head
  echo "Seeding demonstration data (idempotent)..."
  "$VENV_DIR/bin/python" -m app.seed.seed_data
)

(
  cd "$FRONTEND_DIR"
  echo "Installing frontend Node.js dependencies..."
  npm install --no-audit --no-fund
)

echo ""
echo "=== Setup Complete ==="
grep "^DATABASE_URL=" "$ENV_FILE" || true
grep "^AI_PROVIDER=" "$ENV_FILE" || true
echo "Next step: ./scripts/start.sh"
