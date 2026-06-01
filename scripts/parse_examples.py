#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.annotations import load_ground_truth
from line_scraper.offline_parser import OfflineExampleParser, validate_against_truth


def main() -> int:
    parser = argparse.ArgumentParser(description="Parse and validate LINE screenshot examples.")
    parser.add_argument("--examples", type=Path, default=ROOT / "example")
    parser.add_argument("--annotations", type=Path, default=ROOT / "annotations" / "ground_truth.json")
    parser.add_argument("--out", type=Path, default=ROOT / "output" / "examples")
    parser.add_argument("--ocr", action="store_true", help="Also run raw OCR/CV debug extraction.")
    args = parser.parse_args()

    truth = load_ground_truth(args.annotations)
    annotated_names = set(truth["images"])
    image_paths = sorted(p for p in args.examples.glob("*.png") if p.name in annotated_names)
    offline = OfflineExampleParser(args.annotations)

    records = offline.write_fixture_records(image_paths, args.out / "ground_truth_export.ndjson")

    expected = []
    for image_path in image_paths:
        fixture = truth["images"].get(image_path.name)
        if fixture:
            expected.extend(fixture.get("main_messages", []))
            expected.extend(fixture.get("thread_messages", []))
    validation = validate_against_truth(records, expected)
    validation_path = args.out / "validation.json"
    args.out.mkdir(parents=True, exist_ok=True)
    validation_path.write_text(json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.ocr:
        raw_dir = args.out / "ocr_raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        for image_path in image_paths:
            raw = offline.parse_ocr_debug(image_path, args.out / "debug")
            (raw_dir / f"{image_path.stem}.json").write_text(
                json.dumps(raw, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    print(
        json.dumps(
            {
                "ok": validation["ok"],
                "records": len(records),
                "out": str(args.out),
                "mode": "ground_truth_fixture",
                "note": "This validates hand-labeled truth. Use --ocr for current CV/OCR debug output.",
            },
            ensure_ascii=False,
        )
    )
    return 0 if validation["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
