from __future__ import annotations

from pathlib import Path

from .config import Calibration, Rect, save_calibration
from .driver import MacScreenDriver, ScreenDriver


def prompt_point(driver: ScreenDriver, label: str) -> tuple[int, int]:
    print(f"\nMove the mouse to {label}, then press Enter.")
    input("> ")
    try:
        point = driver.position()
        print(f"{label}: {point}")
        return point
    except RuntimeError:
        raw = input(f"pyautogui unavailable. Enter {label} as x,y: ").strip()
        x, y = raw.split(",", 1)
        return int(x), int(y)


def interactive_calibrate(out_path: Path) -> Calibration:
    driver = MacScreenDriver()
    print("LINE calibration")
    print("Keep the LINE window visible. You will mark two rectangles.")

    main_tl = prompt_point(driver, "main chat top-left")
    main_br = prompt_point(driver, "main chat bottom-right")
    thread_tl = prompt_point(driver, "thread panel top-left")
    thread_br = prompt_point(driver, "thread panel bottom-right")

    main = Rect.from_points(main_tl, main_br)
    thread = Rect.from_points(thread_tl, thread_br)
    calibration = Calibration(
        main_region=main,
        thread_region=thread,
        main_scroll_height=main.height,
        thread_scroll_height=thread.height,
    )
    save_calibration(out_path, calibration)
    print(f"Saved calibration: {out_path}")
    return calibration

