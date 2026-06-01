from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


NAME_RE = re.compile(
    r"^(?P<main_scroll>\d+)s-(?P<thread_time>\d{4})t(?:-(?P<thread_scroll>\d+)s)?$"
)


@dataclass(frozen=True)
class ExampleName:
    source_image: str
    main_scroll: int
    thread_time: str
    thread_scroll: int | None


def parse_example_name(path: Path) -> ExampleName | None:
    match = NAME_RE.match(path.stem)
    if not match:
        return None
    return ExampleName(
        source_image=path.name,
        main_scroll=int(match.group("main_scroll")),
        thread_time=match.group("thread_time"),
        thread_scroll=int(match.group("thread_scroll")) if match.group("thread_scroll") else None,
    )

