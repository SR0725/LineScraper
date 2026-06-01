from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Calibration:
    main_region: Rect
    thread_region: Rect
    main_scroll_height: int
    thread_scroll_height: int


class ScreenDriver(Protocol):
    def screenshot(self, rect: Rect, out_path: Path) -> Path:
        ...

    def click(self, x: int, y: int) -> None:
        ...

    def scroll(self, x: int, y: int, delta_y: int) -> None:
        ...


class LiveCrawler:
    """Orchestrates the future fully automatic LINE crawl.

    The concrete driver is intentionally injected. That keeps the parsing code
    testable with screenshots and allows the live layer to use pyautogui,
    pynput, Quartz, or another macOS automation backend later.
    """

    def __init__(self, driver: ScreenDriver, calibration: Calibration, run_dir: Path) -> None:
        self.driver = driver
        self.calibration = calibration
        self.run_dir = run_dir

    def crawl_until(self, earliest: datetime) -> None:
        raise NotImplementedError(
            "Live crawling is designed but not enabled in this offline prototype. "
            "Next step: add a macOS ScreenDriver and wire detector output to clicks."
        )

