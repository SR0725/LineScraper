#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

usage() {
  cat <<'EOF'
Usage:
  scripts/start.sh <output-dir> <earliest-time>

Example:
  scripts/start.sh runs/line-20260602 "2026/06/01 00:00"

The script will:
  1. prepare the local Python/macOS Vision environment when needed
  2. create calibration.json when missing
  3. crawl LINE until the earliest time
  4. export main.md, threads/*.md, screenshots, state.sqlite, crawl_stats.json

Optional environment variables:
  LINE_SCRAPER_CALIBRATION=path/to/calibration.json
  LINE_SCRAPER_OCR=vision|tesseract
  LINE_SCRAPER_MAX_MAIN_SCROLLS=30
  LINE_SCRAPER_MAX_THREAD_SCROLLS=12
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" || "$#" -ne 2 ]]; then
  usage
  exit 0
fi

OUT_DIR="$1"
EARLIEST="$2"
CALIBRATION="${LINE_SCRAPER_CALIBRATION:-calibration.json}"
MAX_MAIN_SCROLLS="${LINE_SCRAPER_MAX_MAIN_SCROLLS:-30}"
MAX_THREAD_SCROLLS="${LINE_SCRAPER_MAX_THREAD_SCROLLS:-12}"

needs_bootstrap=0
if [[ ! -x ".venv/bin/python" ]]; then
  needs_bootstrap=1
fi
if [[ ! -x ".venv/bin/linescraper-vision-ocr" ]]; then
  needs_bootstrap=1
fi

if [[ "$needs_bootstrap" == "1" ]]; then
  echo "[LineScraper] preparing local environment..."
  chmod +x scripts/*.sh
  scripts/bootstrap_env.sh
fi

if [[ ! -f "$CALIBRATION" ]]; then
  echo "[LineScraper] calibration not found: $CALIBRATION"
  echo "[LineScraper] LINE should be open and visible. Follow the overlay prompts."
  scripts/linescraper.sh calibrate --out "$CALIBRATION"
fi

mkdir -p "$OUT_DIR"

echo "[LineScraper] output: $OUT_DIR"
echo "[LineScraper] earliest: $EARLIEST"
echo "[LineScraper] calibration: $CALIBRATION"
echo "[LineScraper] OCR backend: ${LINE_SCRAPER_OCR:-vision}"
echo "[LineScraper] press Enter in this terminal to stop early and export."

scripts/linescraper.sh crawl \
  --calibration "$CALIBRATION" \
  --earliest "$EARLIEST" \
  --out "$OUT_DIR" \
  --max-main-scrolls "$MAX_MAIN_SCROLLS" \
  --max-thread-scrolls "$MAX_THREAD_SCROLLS"

echo "[LineScraper] done."
echo "[LineScraper] main: $OUT_DIR/main.md"
echo "[LineScraper] threads: $OUT_DIR/threads"
