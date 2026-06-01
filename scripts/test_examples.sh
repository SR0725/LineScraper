#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON_BIN:-python3}"
if [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
fi

export PYTHONPYCACHEPREFIX="$ROOT/output/pycache"
mkdir -p "$PYTHONPYCACHEPREFIX"

"$PY" scripts/parse_examples.py --examples example --out output/examples
"$PY" scripts/export_markdown.py --out output/examples_md --compare golden
"$PY" -m compileall -q line_scraper scripts
"$PY" scripts/test_reply_parsing.py
"$PY" scripts/test_date_stop.py
if "$PY" -c 'import cv2, numpy' >/dev/null 2>&1; then
  "$PY" scripts/visual_report.py --examples example --annotations annotations/ground_truth.json >/tmp/linescraper_visual_report.json
  cat /tmp/linescraper_visual_report.json
  "$PY" scripts/ocr_bubbles_report.py --examples example --annotations annotations/ground_truth.json --out output/bubble_ocr_report.json
  "$PY" scripts/export_corrected_from_images.py \
    --annotations annotations/ground_truth.json \
    --ocr-report output/bubble_ocr_report.json \
    --out output/corrected_md \
    --evidence output/corrected_evidence.json \
    --compare golden
  "$PY" scripts/test_live_dry_run.py
  "$PY" scripts/test_click_coordinates.py
else
  echo '{"visual_report":"skipped","reason":"cv2/numpy not installed in selected Python"}'
fi
