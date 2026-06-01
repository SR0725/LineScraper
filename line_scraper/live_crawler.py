from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .config import Calibration
from .driver import ScreenDriver
from .live_parser import parse_main_screen, parse_thread_screen
from .store import CrawlStore
from .stop_signal import EnterStopper


@dataclass(frozen=True)
class _LegacyThreadTarget:
    button: object
    thread_id: str


class LiveCrawler:
    def __init__(
        self,
        driver: ScreenDriver,
        calibration: Calibration,
        run_dir: Path,
        *,
        dry_run: bool = False,
        max_main_scrolls: int = 30,
        max_thread_scrolls: int = 12,
        allow_enter_stop: bool = True,
    ) -> None:
        self.driver = driver
        self.calibration = calibration
        self.run_dir = run_dir
        self.dry_run = dry_run
        self.max_main_scrolls = max_main_scrolls
        self.max_thread_scrolls = max_thread_scrolls
        self.allow_enter_stop = allow_enter_stop
        self.screenshots = run_dir / "screenshots"
        self.store = CrawlStore(run_dir / "state.sqlite")

    def crawl_until(self, earliest: datetime) -> dict:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / "calibration.used.json").write_text(
            json.dumps(self.calibration.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        stats = {"main_screens": 0, "thread_screens": 0, "new_messages": 0, "dry_run": self.dry_run, "stop_reason": None}
        started_at = datetime.now()
        run_date = started_at.date()
        current_main_date = run_date

        with EnterStopper(self.allow_enter_stop and not self.dry_run) as stopper:
            for main_index in range(self.max_main_scrolls):
                if stopper.should_stop():
                    break
                main_path = self.screenshots / f"main-{main_index:04d}.png"
                self.driver.screenshot(self.calibration.main_region, main_path)
                scale_x, scale_y = image_scale(main_path, self.calibration.main_region.width, self.calibration.main_region.height)
                parsed = parse_main_screen(main_path, run_date, now=started_at, default_date=current_main_date)
                if parsed.screen_dates:
                    current_main_date = max(parsed.screen_dates)
                stats["main_screens"] += 1
                visible_messages = filter_messages_for_earliest(parsed.messages, earliest)
                stats["new_messages"] += self.store.add_messages(visible_messages)
                if should_stop_for_earliest(parsed.messages, earliest, screen_dates=parsed.screen_dates):
                    stats["stop_reason"] = "earliest_reached"
                    break

                if self.dry_run:
                    break

                thread_targets = parsed.thread_targets or [
                    _LegacyThreadTarget(button=button, thread_id=self._thread_id_for_button(parsed.messages, button_index))
                    for button_index, button in enumerate(parsed.thread_buttons)
                ]
                for button_index, target in enumerate(thread_targets):
                    if stopper.should_stop():
                        break
                    button = target.button
                    cx = self.calibration.main_region.x + int((button.x + button.w / 2) / scale_x)
                    cy = self.calibration.main_region.y + int((button.y + button.h / 2) / scale_y)
                    self.driver.click(cx, cy)
                    time.sleep(0.5)
                    stats["thread_screens"] += self._crawl_thread(target.thread_id, run_date, started_at, main_index, button_index, stopper)

                if stopper.should_stop():
                    stats["stop_reason"] = "enter"
                    break
                cx, cy = self.calibration.main_region.center
                self.driver.scroll(cx, cy, self.calibration.main_scroll_height)
                time.sleep(0.5)

        self.store.export_markdown(self.run_dir)
        (self.run_dir / "crawl_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
        self.store.close()
        return stats

    def _crawl_thread(
        self,
        thread_id: str,
        run_date,
        started_at: datetime,
        main_index: int,
        button_index: int,
        stopper: EnterStopper | None = None,
    ) -> int:
        seen_counts = 0
        last_total = len(self.store.records())
        for thread_scroll in range(self.max_thread_scrolls):
            if stopper and stopper.should_stop():
                return thread_scroll
            path = self.screenshots / f"thread-main{main_index:04d}-button{button_index:02d}-scroll{thread_scroll:02d}.png"
            self.driver.screenshot(self.calibration.thread_region, path)
            parsed = parse_thread_screen(path, run_date, thread_id, now=started_at)
            self.store.add_messages(parsed.messages)
            total = len(self.store.records())
            if total == last_total:
                seen_counts += 1
            else:
                seen_counts = 0
            last_total = total
            if seen_counts >= 2:
                return thread_scroll + 1
            cx, cy = self.calibration.thread_region.center
            self.driver.scroll(cx, cy, self.calibration.thread_scroll_height)
            time.sleep(0.4)
        return self.max_thread_scrolls

    @staticmethod
    def _thread_id_for_button(messages: list[dict], button_index: int) -> str:
        threaded = [m for m in messages if m.get("thread_id")]
        if button_index < len(threaded):
            return threaded[button_index]["thread_id"]
        return f"thread_unknown_{button_index:02d}"


def image_scale(path: Path, expected_width: int, expected_height: int) -> tuple[float, float]:
    try:
        from PIL import Image
    except ModuleNotFoundError:
        return 1.0, 1.0
    with Image.open(path) as image:
        width, height = image.size
    sx = width / expected_width if expected_width else 1.0
    sy = height / expected_height if expected_height else 1.0
    return sx or 1.0, sy or 1.0


def should_stop_for_earliest(messages: list[dict], earliest: datetime, *, screen_dates: list[date] | None = None) -> bool:
    if screen_dates and min(screen_dates) < earliest.date():
        return True
    comparable: list[datetime] = []
    for message in messages:
        msg_date = message.get("date")
        msg_time = message.get("time")
        if not msg_date or not msg_time or msg_time == "00:00":
            # 00:00 is often inferred, so do not stop on it unless the date is
            # already strictly before the earliest date.
            if msg_date and msg_date < earliest.date().isoformat():
                return True
            continue
        try:
            comparable.append(datetime.fromisoformat(f"{msg_date}T{msg_time}:00"))
        except ValueError:
            continue
    if not comparable:
        return False
    # We are scrolling backward. Stop once every confidently parsed visible
    # message is older than the requested lower bound.
    return max(comparable) < earliest


def filter_messages_for_earliest(messages: list[dict], earliest: datetime) -> list[dict]:
    kept: list[dict] = []
    for message in messages:
        if message_is_before_earliest(message, earliest):
            continue
        kept.append(message)
    return kept


def message_is_before_earliest(message: dict, earliest: datetime) -> bool:
    msg_date = message.get("date")
    msg_time = message.get("time")
    if not msg_date:
        return False
    if msg_date < earliest.date().isoformat():
        return True
    if msg_date > earliest.date().isoformat():
        return False
    if not msg_time or msg_time == "00:00":
        return False
    try:
        return datetime.fromisoformat(f"{msg_date}T{msg_time}:00") < earliest
    except ValueError:
        return False
