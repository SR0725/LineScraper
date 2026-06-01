from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from .calibrator import interactive_calibrate
from .autocalibrate import auto_calibrate
from .config import load_calibration
from .driver import MacScreenDriver
from .live_crawler import LiveCrawler
from .calibration_ui import ui_calibrate


def parse_datetime(value: str) -> datetime:
    for fmt in ("%Y/%m/%d %H:%M", "%Y-%m-%d %H:%M", "%Y/%m/%d", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(value, fmt)
            if "%H" not in fmt:
                return dt.replace(hour=0, minute=0)
            return dt
        except ValueError:
            pass
    raise argparse.ArgumentTypeError(f"Unsupported datetime: {value}")


def main() -> int:
    parser = argparse.ArgumentParser(prog="linescraper", description="LINE community screenshot crawler")
    sub = parser.add_subparsers(dest="cmd", required=True)

    calibrate = sub.add_parser("calibrate", help="Select main and thread regions with a fullscreen UI")
    calibrate.add_argument("--out", type=Path, default=Path("calibration.json"))
    calibrate.add_argument("--terminal", action="store_true", help="Use terminal prompts instead of the fullscreen overlay")
    calibrate.add_argument("--screen", action="store_true", help="Cover the whole screen instead of the detected LINE window")

    auto = sub.add_parser("auto-calibrate", help="Best-effort calibration from a full screenshot")
    auto.add_argument("--out", type=Path, default=Path("calibration.json"))
    auto.add_argument("--screenshot", type=Path, help="Use an existing screenshot instead of capturing the screen")

    crawl = sub.add_parser("crawl", help="Crawl the live LINE window")
    crawl.add_argument("--calibration", type=Path, required=True)
    crawl.add_argument("--earliest", type=parse_datetime, required=True)
    crawl.add_argument("--out", type=Path, required=True)
    crawl.add_argument("--dry-run", action="store_true")
    crawl.add_argument("--no-enter-stop", action="store_true", help="Disable press-Enter-to-stop behavior")
    crawl.add_argument("--max-main-scrolls", type=int, default=30)
    crawl.add_argument("--max-thread-scrolls", type=int, default=12)

    args = parser.parse_args()
    if args.cmd == "calibrate":
        calibration = interactive_calibrate(args.out) if args.terminal else ui_calibrate(args.out, target_window=not args.screen)
        print(json.dumps(calibration.to_dict(), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "auto-calibrate":
        calibration = auto_calibrate(args.out, args.screenshot)
        print(json.dumps(calibration.to_dict(), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "crawl":
        calibration = load_calibration(args.calibration)
        crawler = LiveCrawler(
            MacScreenDriver(),
            calibration,
            args.out,
            dry_run=args.dry_run,
            max_main_scrolls=args.max_main_scrolls,
            max_thread_scrolls=args.max_thread_scrolls,
            allow_enter_stop=not args.no_enter_stop,
        )
        stats = crawler.crawl_until(args.earliest)
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
