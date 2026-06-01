#!/usr/bin/env python3
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.config import Calibration, Rect
from line_scraper.live_crawler import LiveCrawler


class FixtureDriver:
    def __init__(self, main_image: Path, thread_image: Path) -> None:
        self.main_image = main_image
        self.thread_image = thread_image
        self.calls = 0

    def screenshot(self, rect: Rect, out_path: Path) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        source = self.thread_image if rect.width < 1000 else self.main_image
        shutil.copyfile(source, out_path)
        self.calls += 1
        return out_path

    def click(self, x: int, y: int) -> None:
        return None

    def scroll(self, x: int, y: int, delta_y: int) -> None:
        return None

    def position(self) -> tuple[int, int]:
        return (0, 0)


def main() -> int:
    main_image = ROOT / "example" / "crops" / "0s-1832t-0s-main.png"
    thread_image = ROOT / "example" / "crops" / "0s-1832t-0s-thread.png"
    calibration = Calibration(
        main_region=Rect(0, 0, 1845, 1670),
        thread_region=Rect(0, 0, 761, 1850),
        main_scroll_height=1670,
        thread_scroll_height=1850,
    )
    run_dir = ROOT / "output" / "live_dry_run"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    crawler = LiveCrawler(FixtureDriver(main_image, thread_image), calibration, run_dir, dry_run=True, max_main_scrolls=1)
    stats = crawler.crawl_until(datetime(2026, 6, 1, 0, 0))
    main_md = run_dir / "main.md"
    if not main_md.exists():
        raise SystemExit("main.md was not generated")
    print({"ok": True, "stats": stats, "main_md": str(main_md)})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
