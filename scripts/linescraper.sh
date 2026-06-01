#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
else
  PY="${PYTHON_BIN:-python3}"
fi

export PYTHONPYCACHEPREFIX="$ROOT/output/pycache"
mkdir -p "$PYTHONPYCACHEPREFIX"

exec "$PY" -m line_scraper.cli "$@"
