#!/usr/bin/env python3
from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.live_crawler import filter_messages_for_earliest, should_stop_for_earliest
from line_scraper.live_parser import detect_screen_date_from_text


def main() -> int:
    today = date(2026, 6, 2)
    assert detect_screen_date_from_text("昨天", today) == date(2026, 6, 1)
    assert detect_screen_date_from_text("今天", today) == date(2026, 6, 2)
    assert detect_screen_date_from_text("5月30日(六)", today) == date(2026, 5, 30)

    earliest = datetime(2026, 6, 1, 0, 0)
    assert not should_stop_for_earliest([{"date": "2026-06-01", "time": "18:32"}], earliest)
    assert should_stop_for_earliest([{"date": "2026-05-30", "time": "18:32"}], earliest)
    assert should_stop_for_earliest([{"date": "2026-05-31", "time": "00:00"}], earliest)
    assert not should_stop_for_earliest([{"date": "2026-06-01", "time": "00:00"}], earliest)
    assert should_stop_for_earliest(
        [{"date": "2026-06-01", "time": "09:35"}],
        earliest,
        screen_dates=[date(2026, 6, 1), date(2026, 5, 30)],
    )
    assert filter_messages_for_earliest(
        [
            {"date": "2026-06-01", "time": "00:00", "text": "keep inferred cutoff day"},
            {"date": "2026-06-01", "time": "09:35", "text": "keep cutoff day"},
            {"date": "2026-05-30", "time": "12:00", "text": "drop older"},
        ],
        earliest,
    ) == [
        {"date": "2026-06-01", "time": "00:00", "text": "keep inferred cutoff day"},
        {"date": "2026-06-01", "time": "09:35", "text": "keep cutoff day"},
    ]

    print({"ok": True})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
