"""Exercise the actual isolated decoder with generated transparent samples."""

import io
import os
import shutil
import struct
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

from PIL import Image, features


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
if features.check("avif") or features.check("webp"):
    raise RuntimeError("Unexpected Pillow multimedia codec")
if shutil.which("gs") or not shutil.which("pscat"):
    raise RuntimeError("Unexpected EPS backend")
if Path("/usr/bin/python3").exists() or any(find_spec(name) for name in ("fastapi", "psycopg", "boto3")):
    raise RuntimeError("Unexpected application or second Python stack in the decoder")
notices = Path("/usr/share/licenses/pscat")
for entry in (notices / "pscat-runtime.txt").read_text().splitlines():
    if not entry.startswith("pscat@") and not any((notices / "crates" / entry.replace("@", "-")).iterdir()):
        raise RuntimeError("Missing crate notices")
for notice in ("LICENSE-MIT", "LICENSE-APACHE", "THIRD_PARTY_NOTICES.md", "fonts/LICENSE", "fonts/emoji/LICENSE.md"):
    if not (notices / notice).stat().st_size:
        raise RuntimeError("Missing renderer notices")
pixels = Image.new("RGBA", (3, 1))
pixels.putdata([(1, 2, 3, 0), (4, 5, 6, 127), (7, 8, 9, 255)])
buf = io.BytesIO()
pixels.save(buf, format="PNG")
if decode(b"P", buf.getvalue()).tobytes() != pixels.tobytes():
    raise RuntimeError("PNG alpha changed")
buf = io.BytesIO()
photo = Image.new("RGB", (4, 2), (64, 128, 192))
orientation = Image.Exif()
orientation[274] = 6
photo.save(buf, format="JPEG", exif=orientation)
rotated = decode(b"J", buf.getvalue())
if rotated.size != (2, 4) or rotated.getchannel("A").getextrema() != (255, 255):
    raise RuntimeError("JPEG orientation or opacity changed")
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
eps = b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: -20 10 180 110\n%%EndComments\n"
art = decode(b"E", eps + b"1 0 0 setrgbcolor -20 10 100 100 rectfill showpage\n")
if art.size != (800, 400) or art.getpixel((200, 200)) != (255, 0, 0, 255) or art.getpixel((600, 200))[3] != 0:
    raise RuntimeError("Incorrect EPS crop or alpha")
glyphs = set()
for font in (b"Helvetica", b"Palatino-Roman", b"Symbol", b"ZapfDingbats"):
    sample = eps + b"/" + font + b" findfont 32 scalefont setfont 0 42 moveto (ABC) show showpage\n"
    alpha = decode(b"E", sample).getchannel("A")
    if alpha.getextrema() != (0, 255) or alpha.tobytes() in glyphs:
        raise RuntimeError(f"Missing or indistinguishable EPS glyphs for {font!r}")
    glyphs.add(alpha.tobytes())
for program in (
    b"showpage showpage",
    b"{} loop",
    b"(/etc/os-release) (r) file closefile showpage",
    b"(/tmp/disallowed) (w) file closefile showpage",
):
    try:
        decode(b"E", eps + program + b"\n")
    except subprocess.CalledProcessError:
        continue
    raise RuntimeError("Invalid or unbounded EPS accepted")
print("JPEG orientation, PNG, SVG and EPS transparency, crop, page, file access and step limits passed")
