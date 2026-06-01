#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.annotations import load_ground_truth
from line_scraper.visual_detection import detect_main_message_boxes, detect_thread_message_boxes


def ocr_crop(image_path: Path, box, *, invert: bool) -> str:
    from PIL import Image, ImageEnhance, ImageOps

    with Image.open(image_path).convert("RGB") as image:
        crop = image.crop((box.x, box.y, box.x + box.w, box.y + box.h))
    gray = ImageOps.grayscale(crop)
    if invert:
        gray = ImageOps.invert(gray)
    gray = ImageEnhance.Contrast(gray).enhance(2.2)
    gray = gray.resize((gray.width * 3, gray.height * 3))
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        tmp = Path(f.name)
    try:
        gray.save(tmp)
        proc = subprocess.run(
            ["tesseract", str(tmp), "stdout", "-l", "chi_tra+eng", "--psm", "6"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        return cleanup_ocr(proc.stdout)
    finally:
        tmp.unlink(missing_ok=True)


def cleanup_ocr(text: str) -> str:
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # These are UI labels or common OCR artifacts from thread buttons.
        if "查看討論串" in line or "則訊息" in line:
            continue
        lines.append(line)
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="OCR each detected LINE bubble.")
    parser.add_argument("--examples", type=Path, default=ROOT / "example")
    parser.add_argument("--annotations", type=Path, default=ROOT / "annotations" / "ground_truth.json")
    parser.add_argument("--out", type=Path, default=ROOT / "output" / "bubble_ocr_report.json")
    args = parser.parse_args()

    truth = load_ground_truth(args.annotations)
    images = []
    for name, fixture in truth["images"].items():
        path = args.examples / name
        main = []
        for box in detect_main_message_boxes(path):
            main.append({"box": box.to_dict(), "text": ocr_crop(path, box, invert=False)})
        thread = []
        for box in detect_thread_message_boxes(path):
            thread.append({"box": box.to_dict(), "text": ocr_crop(path, box, invert=True)})
        images.append(
            {
                "image": name,
                "expected_main": [r["text"] for r in fixture.get("main_messages", [])],
                "expected_thread": [r["text"] for r in fixture.get("thread_messages", [])],
                "main_ocr": main,
                "thread_ocr": thread,
            }
        )

    report = {"images": images}
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

