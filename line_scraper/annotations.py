from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_ground_truth(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def iter_fixture_records(truth: dict[str, Any]):
    for image_name, fixture in truth["images"].items():
        for record in fixture.get("main_messages", []):
            yield image_name, record
        for record in fixture.get("thread_messages", []):
            yield image_name, record

