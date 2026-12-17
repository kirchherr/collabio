"""Rebuild private comparison fonts from pinned SFD sources, without running upstream scripts."""

import hashlib
import io
import subprocess
import tarfile
import tempfile
from pathlib import Path


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def member(archive: tarfile.TarFile, name: str | tarfile.TarInfo, limit: int = 20 * 1024**2) -> bytes:
    info = archive.getmember(name) if isinstance(name, str) else name
    if not info.isfile() or not 0 < info.size <= limit:
        raise ValueError(f"Unexpected member: {name}")
    return archive.extractfile(info).read(limit + 1)


def metrics(data: bytes) -> dict:
    from fontTools.ttLib import TTFont

    with TTFont(io.BytesIO(data)) as font:
        units = font["head"].unitsPerEm
        glyphs = font["glyf"]
        result = {}
        for point, name in font.getBestCmap().items():
            coordinates, ends, flags = glyphs[name].getCoordinates(glyphs)
            # Ignore hinting and storage flags. Retain contour order and on-curve flags.
            shape = (units, list(coordinates), list(ends), [int(f) & 1 for f in flags])
            result[point] = (font["hmtx"][name][0] / units, sha(repr(shape).encode()))
    if not result:
        raise ValueError("Empty Unicode map")
    return result


def compare(first: dict, second: dict) -> dict:
    common = first.keys() & second.keys()
    return {
        "original_codepoints": len(first),
        "missing_codepoints": sorted(first.keys() - common),
        "extra_codepoints": sorted(second.keys() - common),
        "changed_widths": sorted(k for k in common if first[k][0] != second[k][0]),
        "changed_outlines": sum(first[k][1] != second[k][1] for k in common),
    }


def generate(name: str, design: bytes) -> bytes:
    from fontTools.ttLib import TTFont

    # Equivalent direct export flags from Liberation fontexport.pe and DejaVu generate.pe.
    if name.startswith("DejaVu"):
        extra = "Condensed" in name or "ExtraLight" in name or ("Serif" in name and "Italic" in name)
        preamble = 'SetPref("FoundryName", "DejaVu")\nSetPref("TTFFoundry", "DejaVu")\nOpen($1, 1)'
        flags = 0x860 + (8 if extra else 0)
    elif name.startswith("Liberation"):
        preamble = "Open($1)"
        flags = 0x800
    else:
        raise ValueError("Unreviewed font family")
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "design.sfd"
        target = Path(work) / "built.ttf"
        source.write_bytes(design)
        script = f'{preamble}\nGenerate($2, "", {flags})\nClose()'
        subprocess.run(
            ["fontforge", "-lang=ff", "-c", script, str(source), str(target)],
            cwd=work,
            timeout=60,
            check=True,
        )
        if name.startswith("LiberationMono"):
            # Match the post-export fixed-pitch flag in the Liberation build.
            with TTFont(target, recalcTimestamp=False) as font:
                font["post"].isFixedPitch = 1
                stream = io.BytesIO()
                font.save(stream)
                return stream.getvalue()
        return target.read_bytes()


def rebuild(sources: Path, supplement: Path, fonts: dict, destination: Path) -> dict:
    destination.mkdir()
    report = {}
    for path, item in sorted(fonts.items()):
        name = Path(path).name
        binary, design = item["binary"], item["design"]
        (original,) = sources.glob(f"apk/font-*/*/distfiles/{binary['archive']}")
        with tarfile.open(original) as archive:
            data = member(archive, binary["member"])
        if sha(data) != item["sha256"] or name in report:
            raise ValueError("Font mismatch or duplicate")
        with tarfile.open(supplement / design["archive"]) as archive:
            sfd = member(archive, design["member"])
        built = generate(name, sfd)
        (destination / name).write_bytes(built)
        report[name] = {
            "original_sha256": sha(data),
            "source_sha256": sha(sfd),
            "built_sha256": sha(built),
            **compare(metrics(data), metrics(built)),
        }
        print("Compared", name, flush=True)
    if len(report) != 38:
        raise ValueError("Review updated font inventory")
    return report
