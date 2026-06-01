from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image


@dataclass(frozen=True)
class Region:
    x1: int
    y1: int
    x2: int
    y2: int

    def crop(self, image: Image.Image) -> Image.Image:
        return image.crop((self.x1, self.y1, self.x2, self.y2))


@dataclass(frozen=True)
class RegionSet:
    main: Region
    thread: Region


def default_regions_for_example(image_path: Path) -> RegionSet:
    with Image.open(image_path) as im:
        width, height = im.size

    # These examples are full-window macOS screenshots. The values intentionally
    # avoid the chat list and macOS dock while retaining message rows.
    return RegionSet(
        main=Region(850, 180, min(2695, width), min(1850, height)),
        thread=Region(2695, 200, width, min(2050, height)),
    )

