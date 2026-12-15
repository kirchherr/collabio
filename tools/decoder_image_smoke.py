"""Exercise the actual isolated decoder with generated transparent samples."""

import io
import os
import struct
import subprocess
import sys

from PIL import Image


def decode(marker: bytes, content: bytes) -> Image.Image:
    result = subprocess.run(
        [sys.executable, "-m", "suite.platform.office_image_worker", "decode"],
        input=marker + content,
        check=True,
        capture_output=True,
        timeout=15,
    ).stdout
    if result[:1] != b"O":
        raise RuntimeError("Decoder rejected synthetic input")
    return Image.frombytes("RGBA", struct.unpack(">II", result[1:9]), result[9:])


if os.getuid() != 10001:
    raise RuntimeError("Unexpected decoder identity")
pixels = Image.new("RGBA", (3, 1))
pixels.putdata([(1, 2, 3, 0), (4, 5, 6, 127), (7, 8, 9, 255)])
buf = io.BytesIO()
pixels.save(buf, format="PNG")
if decode(b"P", buf.getvalue()).tobytes() != pixels.tobytes():
    raise RuntimeError("PNG alpha changed")
for kind, sample in (
    (
        b"S",
        b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
        b'<rect x="25" y="25" width="50" height="50" fill="red"/></svg>',
    ),
    (
        b"E",
        b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 100 100\n"
        b"1 0 0 setrgbcolor 25 25 50 50 rectfill\nshowpage\n%%EOF\n",
    ),
):
    image = decode(kind, sample)
    if image.getpixel((0, 0))[3] != 0 or image.getpixel((image.width // 2, image.height // 2)) != (255, 0, 0, 255):
        raise RuntimeError("Vector transparency changed")
print("PNG exact RGBA, EPS and SVG transparency passed")
