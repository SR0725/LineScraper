#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.export_markdown import compare_dirs, export_markdown, load_records_from_truth


def main() -> int:
    parser = argparse.ArgumentParser(description="Export LINE fixtures to Markdown files.")
    parser.add_argument("--annotations", type=Path, default=ROOT / "annotations" / "ground_truth.json")
    parser.add_argument("--out", type=Path, default=ROOT / "output" / "examples_md")
    parser.add_argument("--compare", type=Path, help="Compare generated Markdown against a golden directory.")
    args = parser.parse_args()

    records = load_records_from_truth(args.annotations)
    export_markdown(records, args.out)

    result = {"ok": True, "out": str(args.out)}
    if args.compare:
        result = compare_dirs(args.out, args.compare)
        result["out"] = str(args.out)
        result["compare"] = str(args.compare)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())

