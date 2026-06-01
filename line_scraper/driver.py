from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Protocol

from .config import Rect


class ScreenDriver(Protocol):
    def screenshot(self, rect: Rect, out_path: Path) -> Path:
        ...

    def click(self, x: int, y: int) -> None:
        ...

    def scroll(self, x: int, y: int, delta_y: int) -> None:
        ...

    def position(self) -> tuple[int, int]:
        ...


class MacScreenDriver:
    """Portable macOS screen driver.

    Screenshot order:
    1. mss if installed.
    2. macOS screencapture CLI fallback.

    Input control uses pyautogui. The bootstrap installs it, and macOS must grant
    Accessibility permission to the terminal/Codex host.
    """

    def screenshot(self, rect: Rect, out_path: Path) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if self._screenshot_with_mss(rect, out_path):
            return out_path
        # screencapture can return Retina-resolution images, but on multi-window
        # desktop layouts it has proven less reliable for exact region capture.
        # Keep it as a fallback only.
        if self._screenshot_with_screencapture(rect, out_path):
            return out_path
        raise RuntimeError("Could not capture screen region.")

    def click(self, x: int, y: int) -> None:
        pyautogui = self._pyautogui()
        pyautogui.click(x=x, y=y)

    def scroll(self, x: int, y: int, delta_y: int) -> None:
        if self._scroll_with_quartz(x, y, delta_y):
            return
        pyautogui = self._pyautogui()
        pyautogui.moveTo(x, y)
        # pyautogui uses wheel "clicks", not pixels. This fallback is less
        # precise than Quartz but intentionally sends repeated chunks so LINE
        # does not collapse the event into a tiny movement.
        direction = 1 if delta_y >= 0 else -1
        remaining = abs(delta_y)
        while remaining > 0:
            chunk = min(remaining, 240)
            pyautogui.scroll(direction * max(1, chunk // 24))
            remaining -= chunk
            time.sleep(0.02)

    def position(self) -> tuple[int, int]:
        pyautogui = self._pyautogui()
        pos = pyautogui.position()
        return int(pos.x), int(pos.y)

    @staticmethod
    def _pyautogui():
        try:
            import pyautogui
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                "pyautogui is required for live clicking/scrolling. "
                "Run `scripts/bootstrap_env.sh`, then execute via `scripts/linescraper.sh ...` "
                "or `.venv/bin/python -m line_scraper.cli ...`."
            ) from exc
        pyautogui.PAUSE = 0.08
        return pyautogui

    @staticmethod
    def _screenshot_with_mss(rect: Rect, out_path: Path) -> bool:
        try:
            import mss
            import mss.tools
        except ModuleNotFoundError:
            return False
        with mss.mss() as sct:
            monitor = {"left": rect.x, "top": rect.y, "width": rect.width, "height": rect.height}
            img = sct.grab(monitor)
            mss.tools.to_png(img.rgb, img.size, output=str(out_path))
        return True

    @staticmethod
    def _screenshot_with_screencapture(rect: Rect, out_path: Path) -> bool:
        cmd = ["screencapture", "-x", "-R", f"{rect.x},{rect.y},{rect.width},{rect.height}", str(out_path)]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        return proc.returncode == 0 and out_path.exists() and out_path.stat().st_size > 0

    @staticmethod
    def _scroll_with_quartz(x: int, y: int, delta_y: int) -> bool:
        try:
            import Quartz
        except ModuleNotFoundError:
            return False

        # Quartz pixel scroll events are the closest match to "scroll exactly one
        # container height". Large single events are often damped by apps, so send
        # bounded chunks that sum to the requested pixel distance.
        remaining = int(delta_y)
        if remaining == 0:
            return True

        Quartz.CGWarpMouseCursorPosition((x, y))
        time.sleep(0.02)

        while remaining != 0:
            if remaining > 0:
                chunk = min(remaining, 420)
            else:
                chunk = max(remaining, -420)
            event = Quartz.CGEventCreateScrollWheelEvent(
                None,
                Quartz.kCGScrollEventUnitPixel,
                2,
                int(chunk),
                0,
            )
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            remaining -= chunk
            time.sleep(0.025)
        return True
