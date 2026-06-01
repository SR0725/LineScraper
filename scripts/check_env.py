#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import sys


def has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def main() -> int:
    report = {
        "python": sys.executable,
        "version": sys.version.split()[0],
        "modules": {
            "PIL": has_module("PIL"),
            "cv2": has_module("cv2"),
            "numpy": has_module("numpy"),
        },
        "binaries": {
            "vision_ocr": str(Path(__file__).resolve().parents[1] / ".venv" / "bin" / "linescraper-vision-ocr")
            if (Path(__file__).resolve().parents[1] / ".venv" / "bin" / "linescraper-vision-ocr").exists()
            else None,
            "tesseract": shutil.which("tesseract"),
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    required = [report["modules"]["PIL"]]
    return 0 if all(required) else 1


if __name__ == "__main__":
    raise SystemExit(main())
