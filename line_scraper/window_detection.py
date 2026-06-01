from __future__ import annotations

from dataclasses import dataclass

from .config import Rect


@dataclass(frozen=True)
class WindowInfo:
    owner: str
    name: str
    bounds: Rect


def find_line_window() -> WindowInfo | None:
    try:
        import Quartz
    except ModuleNotFoundError:
        return None

    options = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
    windows = Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID)
    if not windows:
        return None
    candidates: list[WindowInfo] = []
    for window in windows:
        owner = str(window.get("kCGWindowOwnerName", ""))
        title = str(window.get("kCGWindowName", ""))
        bounds = window.get("kCGWindowBounds", {})
        if "LINE" not in owner.upper() and "LINE" not in title.upper():
            continue
        width = int(bounds.get("Width", 0))
        height = int(bounds.get("Height", 0))
        if width < 600 or height < 400:
            continue
        candidates.append(
            WindowInfo(
                owner=owner,
                name=title,
                bounds=Rect(int(bounds.get("X", 0)), int(bounds.get("Y", 0)), width, height),
            )
        )

    if not candidates:
        return None
    return max(candidates, key=lambda w: w.bounds.width * w.bounds.height)
