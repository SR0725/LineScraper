from __future__ import annotations

from pathlib import Path

from .config import Calibration, Rect, save_calibration
from .window_detection import find_line_window


class CalibrationOverlay:
    def __init__(self, out_path: Path, *, target_window: bool = True) -> None:
        try:
            import tkinter as tk
        except ModuleNotFoundError as exc:
            raise RuntimeError("tkinter is required for UI calibration. Use `calibrate --terminal` as a fallback.") from exc

        self.tk = tk
        self.out_path = out_path
        self.points: list[tuple[int, int]] = []
        self.window = find_line_window() if target_window else None
        self.root = tk.Tk()
        self.root.title("LineScraper Calibration")
        self.root.attributes("-topmost", True)
        # Keep LINE visible underneath while still receiving clicks.
        self.root.attributes("-alpha", 0.72)
        self.root.configure(bg="#101418")
        self.root.bind_all("<Escape>", self._cancel)
        self.root.bind_all("<q>", self._cancel)
        self.root.bind("<Button-1>", self._click)
        self.root.bind("<Button-2>", self._cancel)
        self.root.bind("<Button-3>", self._cancel)
        self.root.bind("<Motion>", self._motion)
        self.root.protocol("WM_DELETE_WINDOW", self._cancel)

        if self.window:
            bounds = self.window.bounds
            self.origin_x = bounds.x
            self.origin_y = bounds.y
            self.width = bounds.width
            self.height = bounds.height
            self.root.geometry(f"{self.width}x{self.height}+{self.origin_x}+{self.origin_y}")
            self.root.overrideredirect(True)
        else:
            self.origin_x = 0
            self.origin_y = 0
            self.width = self.root.winfo_screenwidth()
            self.height = self.root.winfo_screenheight()
            self.root.attributes("-fullscreen", True)
        self.canvas = tk.Canvas(self.root, width=self.width, height=self.height, bg="#101418", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.mouse = (0, 0)
        self.result: Calibration | None = None
        self._draw()
        self.root.after(100, self._focus)

    def run(self) -> Calibration:
        self.root.mainloop()
        if self.result is None:
            raise RuntimeError("Calibration cancelled.")
        return self.result

    def _step_text(self) -> tuple[str, str]:
        steps = [
            ("設定主對話區", "請點擊主對話區的左上角"),
            ("設定主對話區", "請點擊主對話區的右下角"),
            ("設定討論串區", "請點擊右側討論串區的左上角"),
            ("設定討論串區", "請點擊右側討論串區的右下角"),
        ]
        if len(self.points) < len(steps):
            return steps[len(self.points)]
        return ("完成", "正在儲存設定")

    def _click(self, event) -> None:
        # Use local overlay coordinates plus the overlay origin. On macOS,
        # event.x_root/y_root can disagree with Tk geometry by roughly the menu
        # bar/titlebar height, which caused selected rectangles to jump after
        # the second click.
        self.points.append(self._event_to_abs(event))
        if len(self.points) == 4:
            main = Rect.from_points(self.points[0], self.points[1])
            thread = Rect.from_points(self.points[2], self.points[3])
            self.result = Calibration(
                main_region=main,
                thread_region=thread,
                main_scroll_height=main.height,
                thread_scroll_height=thread.height,
            )
            save_calibration(self.out_path, self.result)
            self.root.destroy()
            return
        self._draw()

    def _motion(self, event) -> None:
        self.mouse = (int(event.x), int(event.y))
        self._draw()

    def _cancel(self, _event=None) -> None:
        self.root.destroy()

    def _focus(self) -> None:
        try:
            self.root.lift()
            self.root.focus_force()
            self.canvas.focus_set()
        except Exception:
            pass

    def _draw(self) -> None:
        c = self.canvas
        c.delete("all")
        title, instruction = self._step_text()
        panel_w = 420
        c.create_rectangle(0, 0, panel_w, self.height, fill="#111820", outline="")
        c.create_text(32, 42, text="LineScraper 校準", fill="#ffffff", anchor="nw", font=("Helvetica", 28, "bold"))
        if self.window:
            window_text = f"已鎖定視窗：{self.window.owner} {self.window.name}".strip()
        else:
            window_text = "未偵測到 LINE 視窗，使用整個可用螢幕。"
        c.create_text(32, 78, text=window_text, fill="#b8c0cc", anchor="nw", width=350, font=("Helvetica", 12))
        c.create_text(32, 112, text=title, fill="#00cb42", anchor="nw", font=("Helvetica", 22, "bold"))
        c.create_text(32, 154, text=instruction, fill="#ffffff", anchor="nw", width=340, font=("Helvetica", 18))
        c.create_text(
            32,
            220,
            text="流程：\n1. 主對話區左上角\n2. 主對話區右下角\n3. 討論串區左上角\n4. 討論串區右下角\n\n按 Esc / q / 右鍵取消。",
            fill="#b8c0cc",
            anchor="nw",
            width=340,
            font=("Helvetica", 15),
        )
        c.create_text(
            32,
            self.height - 90,
            text=f"目前滑鼠：{self.mouse[0] + self.origin_x}, {self.mouse[1] + self.origin_y}",
            fill="#d6dbe4",
            anchor="nw",
            font=("Menlo", 14),
        )

        # Dim right side lightly and draw crosshair.
        mx, my = self.mouse
        c.create_line(mx, 0, mx, self.height, fill="#00cb42", width=1)
        c.create_line(0, my, self.width, my, fill="#00cb42", width=1)
        c.create_oval(mx - 5, my - 5, mx + 5, my + 5, outline="#00cb42", width=2)

        for idx, point in enumerate(self.points):
            x, y = self._to_local(point)
            color = "#4da3ff" if idx < 2 else "#ffca3a"
            c.create_oval(x - 8, y - 8, x + 8, y + 8, fill=color, outline="")
            c.create_text(x + 12, y - 12, text=str(idx + 1), fill=color, anchor="nw", font=("Helvetica", 14, "bold"))

        if len(self.points) >= 2:
            self._draw_rect(self._to_local(self.points[0]), self._to_local(self.points[1]), "#4da3ff", "主對話區")
        elif len(self.points) == 1:
            self._draw_rect(self._to_local(self.points[0]), self.mouse, "#4da3ff", "主對話區")

        if len(self.points) >= 4:
            self._draw_rect(self._to_local(self.points[2]), self._to_local(self.points[3]), "#ffca3a", "討論串區")
        elif len(self.points) == 3:
            self._draw_rect(self._to_local(self.points[2]), self.mouse, "#ffca3a", "討論串區")

    def _draw_rect(self, p1: tuple[int, int], p2: tuple[int, int], color: str, label: str) -> None:
        x1, y1 = p1
        x2, y2 = p2
        self.canvas.create_rectangle(x1, y1, x2, y2, outline=color, width=4)
        self.canvas.create_text(min(x1, x2), min(y1, y2) - 28, text=label, fill=color, anchor="nw", font=("Helvetica", 16, "bold"))

    def _to_local(self, point: tuple[int, int]) -> tuple[int, int]:
        return point[0] - self.origin_x, point[1] - self.origin_y

    def _event_to_abs(self, event) -> tuple[int, int]:
        return self.origin_x + int(event.x), self.origin_y + int(event.y)


def ui_calibrate(out_path: Path, *, target_window: bool = True) -> Calibration:
    return CalibrationOverlay(out_path, target_window=target_window).run()
