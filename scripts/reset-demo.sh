#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
VENV_PY="$BACKEND_DIR/.venv/bin/python"

if [ "${1:-}" != "--yes" ]; then
  read -r -p "This will drop and reseed all tables. Continue? (y/N) " ans
  [[ "$ans" =~ ^[Yy]$ ]] || { echo "Cancelled."; exit 0; }
fi

(cd "$BACKEND_DIR" && "$VENV_PY" -m app.seed.seed_data --reset)
