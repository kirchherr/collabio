"""Compare the six Mono symbols at fourteen sizes in the isolated preview container."""

import hashlib
import json
from pathlib import Path

from PIL import ImageFont, features

POINTS = (0x25D0, 0x25D1, 0x25D2, 0x25D3, 0x25D6, 0x25D7)
SIZES = (8, 9, 10, 11, 12, 14, 16, 24, 32, 48, 72, 96, 144, 256)


def raster(font: ImageFont.FreeTypeFont, point: int) -> tuple:
    mask, offset = font.getmask2(chr(point), mode="L")
    pixels = bytes(mask)
    if not any(pixels):
        raise ValueError("Empty symbol")
    return mask.size, offset, pixels


def main() -> None:
    results = {}
    for style in ("Bold", "Italic"):
        name = f"LiberationMono-{style}.ttf"
        (installed,) = Path("/usr/share/fonts").rglob(name)
        exported = Path("/fonts") / name
        hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in (installed, exported)]
        if hashes[0] == hashes[1]:
            raise ValueError("Expected distinct original and comparison fonts")
        for size in SIZES:
            first, second = (ImageFont.truetype(path, size) for path in (installed, exported))
            for point in POINTS:
                if raster(first, point) != raster(second, point):
                    raise ValueError(f"{name} U+{point:04X} at {size}px differs")
        results[name] = {"sha256": hashes, "matches": len(SIZES) * len(POINTS)}
    print(json.dumps({"freetype": features.version("freetype2"), "fonts": results}, sort_keys=True))


if __name__ == "__main__":
    main()
