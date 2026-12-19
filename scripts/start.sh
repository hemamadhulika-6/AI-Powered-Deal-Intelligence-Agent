#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_PY="$BACKEND_DIR/.venv/bin/python"

if [ ! -x "$VENV_PY" ]; then
  echo "Backend virtual environment not found. Run ./scripts/setup.sh first."
  exit 1
fi

BACKEND_PORT=8000
FRONTEND_PORT=3000
if [ -f "$ROOT_DIR/.env" ]; then
  set -a
  source "$ROOT_DIR/.env"
  set +a
  BACKEND_PORT="${BACKEND_PORT:-8000}"
  FRONTEND_PORT="${FRONTEND_PORT:-3000}"
fi

cleanup() {
  echo "Stopping DealMind AI processes..."
  kill "${BE_PID:-}" "${FE_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Starting Backend on port $BACKEND_PORT..."
(cd "$BACKEND_DIR" && "$VENV_PY" -m uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT") &
BE_PID=$!

echo "Starting Frontend on port $FRONTEND_PORT..."
(cd "$FRONTEND_DIR" && npm run dev -- -p "$FRONTEND_PORT") &
FE_PID=$!

echo "Waiting for health checks..."
for i in $(seq 1 30); do
  if curl -sf "http://127.0.0.1:$BACKEND_PORT/health" >/dev/null 2>&1; then break; fi
  sleep 1
done
for i in $(seq 1 45); do
  if curl -sf "http://127.0.0.1:$FRONTEND_PORT/login" >/dev/null 2>&1; then break; fi
  sleep 1
done

echo ""
echo "=== DealMind AI is Running ==="
echo "Frontend UI: http://localhost:$FRONTEND_PORT"
echo "Backend API: http://localhost:$BACKEND_PORT"
echo "API Docs:    http://localhost:$BACKEND_PORT/docs"
echo "Demo Login:  admin@dealmind.demo / DemoAdmin!2026"
echo "Press Ctrl+C to stop."
wait
