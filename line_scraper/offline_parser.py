from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .annotations import load_ground_truth


@dataclass(frozen=True)
class BubbleBox:
    x: int
    y: int
    w: int
    h: int
    area: int

    def to_dict(self) -> dict[str, int]:
        return {"x": self.x, "y": self.y, "w": self.w, "h": self.h, "area": self.area}


class OfflineExampleParser:
    def __init__(self, annotations_path: Path) -> None:
        self.annotations_path = annotations_path
        self.truth = load_ground_truth(annotations_path)

    def parse_fixture(self, image_path: Path) -> dict[str, Any]:
        fixture = self.truth["images"].get(image_path.name)
        if fixture is None:
            raise KeyError(f"No ground truth fixture for {image_path.name}")
        return fixture

    def parse_ocr_debug(self, image_path: Path, out_dir: Path) -> dict[str, Any]:
        try:
            from PIL import Image
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                "Pillow is required for OCR/CV debug mode. "
                "Run `scripts/bootstrap_env.sh` and then use `.venv/bin/python scripts/parse_examples.py --ocr`."
            ) from exc

        from .ocr import TesseractOcr
        from .regions import default_regions_for_example

        out_dir.mkdir(parents=True, exist_ok=True)
        regions = default_regions_for_example(image_path)
        ocr = TesseractOcr()
        with Image.open(image_path).convert("RGB") as image:
            main_crop = regions.main.crop(image)
            thread_crop = regions.thread.crop(image)

            main_text = ocr.image_to_text(main_crop, psm=6).text
            thread_text = ocr.image_to_text(thread_crop, psm=6, invert=False).text
            boxes = detect_thread_bubbles(image_path)
            debug_image = draw_boxes(image, boxes)
            debug_path = out_dir / f"{image_path.stem}-thread-boxes.png"
            debug_image.save(debug_path)

        return {
            "source_image": image_path.name,
            "main_ocr_text": main_text,
            "thread_ocr_text": thread_text,
            "thread_bubble_boxes": [box.to_dict() for box in boxes],
            "debug_overlay": str(debug_path),
        }

    def write_fixture_records(self, image_paths: list[Path], out_path: Path) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        for image_path in image_paths:
            fixture = self.parse_fixture(image_path)
            records.extend(fixture.get("main_messages", []))
            records.extend(fixture.get("thread_messages", []))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return records


def detect_thread_bubbles(image_path: Path) -> list[BubbleBox]:
    try:
        import cv2
        import numpy as np
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "OpenCV/numpy are required for OCR/CV debug mode. "
            "Run `scripts/bootstrap_env.sh` and then use `.venv/bin/python scripts/parse_examples.py --ocr`."
        ) from exc

    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Could not read image: {image_path}")

    height, width = image.shape[:2]
    x1, y1, x2, y2 = 2695, 380, width, min(1950, height)
    crop = image[y1:y2, x1:x2]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)

    # LINE thread bubbles are medium gray with low saturation. This excludes the
    # dark panel background while retaining rounded bubble fills.
    mask = cv2.inRange(hsv, np.array([0, 0, 55]), np.array([180, 70, 140]))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)

    num, _labels, stats, _centroids = cv2.connectedComponentsWithStats(mask)
    boxes: list[BubbleBox] = []
    for i in range(1, num):
        x, y, w, h, area = stats[i]
        if area < 1800 or w < 45 or h < 30:
            continue
        # Drop vertical separators and huge background artifacts.
        if h > 450 or w > 650:
            continue
        boxes.append(BubbleBox(int(x + x1), int(y + y1), int(w), int(h), int(area)))

    return sorted(boxes, key=lambda box: (box.y, box.x))


def draw_boxes(image: Image.Image, boxes: list[BubbleBox]) -> Image.Image:
    from PIL import ImageDraw

    out = image.copy()
    draw = ImageDraw.Draw(out)
    for box in boxes:
        draw.rectangle((box.x, box.y, box.x + box.w, box.y + box.h), outline=(255, 0, 0), width=4)
    return out


def validate_against_truth(records: list[dict[str, Any]], truth_records: list[dict[str, Any]]) -> dict[str, Any]:
    actual = [strip_runtime_fields(record) for record in records]
    expected = [strip_runtime_fields(record) for record in truth_records]
    return {
        "ok": actual == expected,
        "actual_count": len(actual),
        "expected_count": len(expected),
        "first_difference": first_difference(actual, expected),
    }


def strip_runtime_fields(record: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if k not in {"id"}}


def first_difference(actual: list[dict[str, Any]], expected: list[dict[str, Any]]) -> dict[str, Any] | None:
    for idx, (a, e) in enumerate(zip(actual, expected)):
        if a != e:
            return {"index": idx, "actual": a, "expected": e}
    if len(actual) != len(expected):
        return {"index": min(len(actual), len(expected)), "actual_len": len(actual), "expected_len": len(expected)}
    return None
