#!/usr/bin/env python3
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.config import Calibration, Rect
from line_scraper.live_crawler import LiveCrawler, image_scale


class RecordingDriver:
    def __init__(self, main_image: Path, thread_image: Path) -> None:
        self.main_image = main_image
        self.thread_image = thread_image
        self.clicks: list[tuple[int, int]] = []
        self.scrolls: list[tuple[int, int, int]] = []
        self.screenshots = 0
        self.scale_main = False

    def screenshot(self, rect: Rect, out_path: Path) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        source = self.thread_image if rect.width < 1000 else self.main_image
        shutil.copyfile(source, out_path)
        self.screenshots += 1
        return out_path

    def click(self, x: int, y: int) -> None:
        self.clicks.append((x, y))

    def scroll(self, x: int, y: int, delta_y: int) -> None:
        self.scrolls.append((x, y, delta_y))

    def position(self) -> tuple[int, int]:
        return (0, 0)


def main() -> int:
    main_image = ROOT / "example" / "crops" / "0s-1832t-0s-main.png"
    thread_image = ROOT / "example" / "crops" / "0s-1832t-0s-thread.png"
    calibration = Calibration(
        main_region=Rect(850, 185, 1845, 1670),
        thread_region=Rect(2695, 185, 761, 1850),
        main_scroll_height=1670,
        thread_scroll_height=1850,
    )
    sx, sy = image_scale(main_image, calibration.main_region.width, calibration.main_region.height)
    if round(sx, 3) != 1.0 or round(sy, 3) != 1.0:
        raise SystemExit(f"Unexpected fixture scale: {(sx, sy)}")
    run_dir = ROOT / "output" / "click_coordinate_test"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    driver = RecordingDriver(main_image, thread_image)
    crawler = LiveCrawler(
        driver,
        calibration,
        run_dir,
        dry_run=False,
        max_main_scrolls=1,
        max_thread_scrolls=1,
    )
    crawler.crawl_until(datetime(2026, 6, 1, 0, 0))
    if not driver.clicks:
        raise SystemExit("No thread button clicks were recorded")
    for x, y in driver.clicks:
        if not (calibration.main_region.x <= x <= calibration.main_region.x2):
            raise SystemExit(f"Click x is outside main region: {(x, y)}")
        if not (calibration.main_region.y <= y <= calibration.main_region.y2):
            raise SystemExit(f"Click y is outside main region: {(x, y)}")
    if not driver.scrolls:
        raise SystemExit("No scrolls were recorded")
    expected_deltas = {calibration.main_scroll_height, calibration.thread_scroll_height}
    for _x, _y, delta in driver.scrolls:
        if delta not in expected_deltas:
            raise SystemExit(f"Unexpected scroll delta: {delta}")
    print(
        {
            "ok": True,
            "clicks": driver.clicks[:5],
            "click_count": len(driver.clicks),
            "scrolls": driver.scrolls[:5],
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
