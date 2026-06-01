#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"

if [ ! -d ".venv" ]; then
  "$PYTHON_BIN" -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

if command -v swiftc >/dev/null 2>&1; then
  mkdir -p /private/tmp/linescraper-clang-cache
  CLANG_MODULE_CACHE_PATH=/private/tmp/linescraper-clang-cache \
    swiftc scripts/vision_ocr.swift -o .venv/bin/linescraper-vision-ocr
  echo "vision_ocr: $ROOT/.venv/bin/linescraper-vision-ocr"
else
  echo "warning: swiftc was not found. macOS Vision OCR helper will not be built."
fi

if command -v tesseract >/dev/null 2>&1; then
  echo "tesseract: $(command -v tesseract)"
else
  echo "warning: tesseract was not found. Install it with Homebrew: brew install tesseract tesseract-lang"
fi

echo "ready: $ROOT/.venv/bin/python"
