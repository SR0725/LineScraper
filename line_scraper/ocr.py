from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps


@dataclass(frozen=True)
class OcrResult:
    text: str
    stderr: str


class TesseractOcr:
    def __init__(self, lang: str = "chi_tra+eng", binary: str = "tesseract") -> None:
        self.lang = lang
        self.binary = binary

    def image_to_text(self, image: Image.Image, *, psm: int = 6, invert: bool = False) -> OcrResult:
        prepared = self._prepare(image, invert=invert)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            tmp_path = Path(f.name)
        try:
            prepared.save(tmp_path)
            cmd = [self.binary, str(tmp_path), "stdout", "-l", self.lang, "--psm", str(psm)]
            proc = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            return OcrResult(text=proc.stdout.strip(), stderr=proc.stderr.strip())
        finally:
            tmp_path.unlink(missing_ok=True)

    @staticmethod
    def _prepare(image: Image.Image, *, invert: bool) -> Image.Image:
        gray = ImageOps.grayscale(image)
        if invert:
            gray = ImageOps.invert(gray)
        gray = ImageEnhance.Contrast(gray).enhance(2.0)
        scale = 2
        return gray.resize((gray.width * scale, gray.height * scale))

