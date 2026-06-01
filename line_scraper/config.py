from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    @property
    def x2(self) -> int:
        return self.x + self.width

    @property
    def y2(self) -> int:
        return self.y + self.height

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    @classmethod
    def from_points(cls, p1: tuple[int, int], p2: tuple[int, int]) -> "Rect":
        x1, y1 = p1
        x2, y2 = p2
        left, right = sorted((x1, x2))
        top, bottom = sorted((y1, y2))
        return cls(left, top, right - left, bottom - top)


@dataclass(frozen=True)
class Calibration:
    main_region: Rect
    thread_region: Rect
    main_scroll_height: int
    thread_scroll_height: int
    created_by: str = "LineScraper"
    version: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "created_by": self.created_by,
            "main_region": asdict(self.main_region),
            "thread_region": asdict(self.thread_region),
            "main_scroll_height": self.main_scroll_height,
            "thread_scroll_height": self.thread_scroll_height,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Calibration":
        return cls(
            main_region=Rect(**data["main_region"]),
            thread_region=Rect(**data["thread_region"]),
            main_scroll_height=int(data["main_scroll_height"]),
            thread_scroll_height=int(data["thread_scroll_height"]),
            created_by=data.get("created_by", "LineScraper"),
            version=int(data.get("version", 1)),
        )


def load_calibration(path: Path) -> Calibration:
    return Calibration.from_dict(json.loads(path.read_text(encoding="utf-8")))


def save_calibration(path: Path, calibration: Calibration) -> None:
    path.write_text(json.dumps(calibration.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

