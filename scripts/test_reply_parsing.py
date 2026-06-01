#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from line_scraper.live_parser import split_reply_quote


def main() -> int:
    quote, body = split_reply_quote("臺大Joly\n上週收到～你想問\n哪個職缺～\n專案管理AI排程的")
    assert body == "專案管理AI排程的", body
    assert quote and "臺大Joly" in quote and "哪個職缺" in quote, quote

    quote2, body2 = split_reply_quote("上週收到～你想問哪個職缺～")
    assert quote2 is None
    assert body2 == "上週收到～你想問哪個職缺～"
    print({"ok": True, "reply_quote": quote, "body": body})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

