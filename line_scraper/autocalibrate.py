from __future__ import annotations

from pathlib import Path

from .config import Calibration, Rect, save_calibration
from .driver import MacScreenDriver


def auto_calibrate(out_path: Path, screenshot_path: Path | None = None) -> Calibration:
    """Best-effort LINE region detection.

    This is intentionally conservative. It works well for the current full-size
    LINE layout and produces a calibration file that the user can verify with a
    dry run. If the LINE window is moved/resized significantly, use interactive
    calibration.
    """

    if screenshot_path is None:
        screenshot_path = out_path.with_suffix(".screen.png")
        # Broad 6k x 4k capture works for the current desktop and is clipped by
        # screencapture/mss to the actual display.
        MacScreenDriver().screenshot(Rect(0, 0, 6000, 4000), screenshot_path)

    width, height = image_size(screenshot_path)
    if width >= 3000:
        # Ratios learned from the current LINE desktop layout. They are stored
        # as ratios so moving from 2x to another high-DPI Mac has a chance to
        # remain usable.
        main_x = int(width * 0.246)
        main_y = int(height * 0.083)
        thread_x = int(width * 0.780)
        bottom = int(height * 0.885)
        main = Rect(main_x, main_y, thread_x - main_x, bottom - main_y)
        thread = Rect(thread_x, main_y, width - thread_x, bottom - main_y)
    else:
        # Cropped-window fallback.
        main = Rect(int(width * 0.25), int(height * 0.10), int(width * 0.53), int(height * 0.78))
        thread = Rect(int(width * 0.78), int(height * 0.10), int(width * 0.22), int(height * 0.78))

    calibration = Calibration(
        main_region=main,
        thread_region=thread,
        main_scroll_height=main.height,
        thread_scroll_height=thread.height,
    )
    save_calibration(out_path, calibration)
    return calibration


def image_size(path: Path) -> tuple[int, int]:
    try:
        from PIL import Image
    except ModuleNotFoundError as exc:
        raise RuntimeError("Pillow is required for auto-calibration. Run scripts/bootstrap_env.sh.") from exc
    with Image.open(path) as image:
        return image.size

