from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DetectedBox:
    x: int
    y: int
    w: int
    h: int
    area: int
    region: str

    def to_dict(self) -> dict[str, int | str]:
        return {
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "area": self.area,
            "region": self.region,
        }


def detect_main_message_boxes(image_path: Path) -> list[DetectedBox]:
    try:
        import cv2
        import numpy as np
    except ModuleNotFoundError as exc:
        raise RuntimeError("OpenCV/numpy are required for visual detection.") from exc

    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Could not read image: {image_path}")

    height, width = image.shape[:2]
    if width < 2200:
        x1, y1, x2, y2 = 0, 0, width, height
    else:
        x1, y1, x2, y2 = 850, 220, min(2695, width), min(1865, height)
    crop = image[y1:y2, x1:x2]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)

    # Main LINE message bubbles are near-white. The threshold is intentionally
    # wide enough for antialiasing and screenshot scaling.
    mask = cv2.inRange(hsv, np.array([0, 0, 212]), np.array([180, 65, 255]))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 11))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)

    num, _labels, stats, _centroids = cv2.connectedComponentsWithStats(mask)
    boxes: list[DetectedBox] = []
    for i in range(1, num):
        x, y, w, h, area = stats[i]
        if area < 2500 or w < 90 or h < 35:
            continue
        if h > 260 or w > 1700:
            continue
        # Ignore standalone thread buttons; they are useful later but should not
        # count as message bubbles.
        if h < 65 and w < 360:
            continue
        boxes.append(DetectedBox(int(x + x1), int(y + y1), int(w), int(h), int(area), "main"))
    return sorted(boxes, key=lambda b: (b.y, b.x))


def detect_thread_message_boxes(image_path: Path) -> list[DetectedBox]:
    try:
        import cv2
        import numpy as np
    except ModuleNotFoundError as exc:
        raise RuntimeError("OpenCV/numpy are required for visual detection.") from exc

    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Could not read image: {image_path}")

    height, width = image.shape[:2]
    if width < 1200:
        x1, y1, x2, y2 = 0, 0, width, height
    else:
        x1, y1, x2, y2 = 2695, 380, width, min(1950, height)
    crop = image[y1:y2, x1:x2]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([0, 0, 55]), np.array([180, 70, 140]))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)

    num, _labels, stats, _centroids = cv2.connectedComponentsWithStats(mask)
    boxes: list[DetectedBox] = []
    for i in range(1, num):
        x, y, w, h, area = stats[i]
        if area < 1800 or w < 45 or h < 30:
            continue
        if h > 450 or w > 650:
            continue
        # Drop scroll-down floating button.
        if 60 <= w <= 90 and 60 <= h <= 90 and x + x1 > width - 130:
            continue
        boxes.append(DetectedBox(int(x + x1), int(y + y1), int(w), int(h), int(area), "thread"))
    return sorted(boxes, key=lambda b: (b.y, b.x))


def detect_main_thread_buttons(image_path: Path) -> list[DetectedBox]:
    try:
        import cv2
        import numpy as np
    except ModuleNotFoundError as exc:
        raise RuntimeError("OpenCV/numpy are required for thread button detection.") from exc

    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Could not read image: {image_path}")
    height, width = image.shape[:2]
    if width < 2200:
        x1, y1, x2, y2 = 0, 0, width, height
    else:
        x1, y1, x2, y2 = 850, 220, min(2695, width), min(1865, height)
    crop = image[y1:y2, x1:x2]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)

    # LINE thread buttons/icons are green. HSV range allows screenshot scaling
    # and slight antialiasing around #00cb42.
    mask = cv2.inRange(hsv, np.array([45, 90, 90]), np.array([95, 255, 255]))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)
    num, _labels, stats, _centroids = cv2.connectedComponentsWithStats(mask)
    boxes: list[DetectedBox] = []
    for i in range(1, num):
        x, y, w, h, area = stats[i]
        if area < 80 or w < 10 or h < 10:
            continue
        if w > 90 or h > 90:
            continue
        boxes.append(DetectedBox(int(x + x1), int(y + y1), int(w), int(h), int(area), "thread_button"))
    return sorted(boxes, key=lambda b: (b.y, b.x))
