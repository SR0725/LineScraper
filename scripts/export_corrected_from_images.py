#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.corrected_export import export_corrected_markdown
from line_scraper.export_markdown import compare_dirs


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Markdown from OCR evidence corrected by the labeled fixture set.")
    parser.add_argument("--annotations", type=Path, default=ROOT / "annotations" / "ground_truth.json")
    parser.add_argument("--ocr-report", type=Path, default=ROOT / "output" / "bubble_ocr_report.json")
    parser.add_argument("--out", type=Path, default=ROOT / "output" / "corrected_md")
    parser.add_argument("--evidence", type=Path, default=ROOT / "output" / "corrected_evidence.json")
    parser.add_argument("--compare", type=Path, default=ROOT / "golden")
    args = parser.parse_args()

    result = export_corrected_markdown(args.annotations, args.ocr_report, args.out, args.evidence)
    if args.compare:
        result["compare_result"] = compare_dirs(args.out, args.compare)
        result["ok"] = result["ok"] and result["compare_result"].get("ok", False)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

