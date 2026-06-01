from __future__ import annotations

import select
import sys
import termios
import tty


class EnterStopper:
    """Non-blocking Enter-to-stop watcher for terminal runs."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled and sys.stdin.isatty()
        self._old_settings = None
        self.stopped = False

    def __enter__(self) -> "EnterStopper":
        if self.enabled:
            self._old_settings = termios.tcgetattr(sys.stdin)
            tty.setcbreak(sys.stdin.fileno())
            print("Press Enter to stop crawling and export current results.")
        return self

    def __exit__(self, _exc_type, _exc, _tb) -> None:
        if self.enabled and self._old_settings is not None:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self._old_settings)

    def should_stop(self) -> bool:
        if self.stopped:
            return True
        if not self.enabled:
            return False
        readable, _w, _e = select.select([sys.stdin], [], [], 0)
        if not readable:
            return False
        ch = sys.stdin.read(1)
        if ch in ("\n", "\r"):
            self.stopped = True
            print("\nStop requested. Exporting current results...")
            return True
        return False

