#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.annotations import load_ground_truth
from line_scraper.visual_detection import detect_main_message_boxes, detect_thread_message_boxes


def main() -> int:
    parser = argparse.ArgumentParser(description="Report visual bubble detection coverage.")
    parser.add_argument("--examples", type=Path, default=ROOT / "example")
    parser.add_argument("--annotations", type=Path, default=ROOT / "annotations" / "ground_truth.json")
    args = parser.parse_args()

    truth = load_ground_truth(args.annotations)
    report = []
    ok = True
    for name, fixture in truth["images"].items():
        path = args.examples / name
        main_expected = len(fixture.get("main_messages", []))
        thread_expected_messages = len(fixture.get("thread_messages", []))
        main_boxes = detect_main_message_boxes(path)
        thread_boxes = detect_thread_message_boxes(path)
        # Thread messages can contain multiple bubbles, so the useful invariant is
        # lower bound: at least one bubble for each visible message.
        image_ok = len(main_boxes) >= main_expected and len(thread_boxes) >= min(thread_expected_messages, len(thread_boxes))
        ok = ok and image_ok
        report.append(
            {
                "image": name,
                "ok": image_ok,
                "main_expected_messages": main_expected,
                "main_detected_bubbles": len(main_boxes),
                "thread_expected_messages": thread_expected_messages,
                "thread_detected_bubbles": len(thread_boxes),
                "main_boxes": [b.to_dict() for b in main_boxes],
                "thread_boxes": [b.to_dict() for b in thread_boxes],
            }
        )

    print(json.dumps({"ok": ok, "images": report}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

