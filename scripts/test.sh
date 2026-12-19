#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_PY="$BACKEND_DIR/.venv/bin/python"

echo "=== Running Backend Pytest Suite ==="
(cd "$BACKEND_DIR" && "$VENV_PY" -m pytest -v)

echo "=== Running Frontend Unit Tests ==="
(cd "$FRONTEND_DIR" && npm test)
