"""Install only the reviewed subset of Pillow 13.0.0 for CPython 3.12 on musl x86_64."""

import csv
import hashlib
import sys
from pathlib import Path

ORIGINAL = "8d094df314ee0487e2bfec69a778aa63de073066b8d2cf57903aab2825bdf3dc"
INSTALLED = "e78aa2b4ee097584cbb446087e2bbe135b27521adb00007e06724335cb37631d"
REMOVED = frozenset(
    {
        "PIL/_avif.cpython-312-x86_64-linux-musl.so",
        "PIL/_webp.cpython-312-x86_64-linux-musl.so",
        "pillow.libs/libavif-2048687b.so.16.4.2",
        "pillow.libs/libsharpyuv-164fe318.so.0.1.2",
        "pillow.libs/libwebp-0dc00d06.so.7.2.0",
        "pillow.libs/libwebpdemux-e10a4821.so.2.0.17",
        "pillow.libs/libwebpmux-05454c9b.so.3.1.2",
    }
)


def fingerprint(files: dict[str, str]) -> str:
    rows = "".join(f"{digest}  {name}\n" for name, digest in sorted(files.items()))
    return hashlib.sha256(rows.encode()).hexdigest()


def retained(files: dict[str, str]) -> dict[str, str]:
    if fingerprint(files) != ORIGINAL or not REMOVED.issubset(files):
        raise ValueError("Review updated Pillow wheel")
    kept = {name: digest for name, digest in files.items() if name not in REMOVED}
    if fingerprint(kept) != INSTALLED:
        raise ValueError("Unexpected Pillow subset")
    return kept


def inventory(root: Path) -> dict[str, str]:
    files = {}
    for folder in ("PIL", "pillow.libs"):
        for path in (root / folder).rglob("*.so*"):
            if path.resolve() != path or not path.is_file():
                raise ValueError("Invalid Pillow library")
            files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def change_notice() -> str:
    return (
        "Collabio 2026-12-17: Removed optional AVIF and WebP binaries from Pillow 13.0.0.\n"
        "The original license and vendor SBOM cover the upstream wheel. Removed files:\n"
        + "".join(name + "\n" for name in sorted(REMOVED))
    )


def reduce_installation(root: Path) -> None:
    kept = retained(inventory(root))
    record = root / "pillow-13.0.0.dist-info/RECORD"
    with record.open(newline="") as stream:
        rows = list(csv.reader(stream))
    names = [row[0] for row in rows]
    if len(set(names)) != len(names) or not (kept.keys() | REMOVED) <= set(names):
        raise ValueError("Unexpected Pillow RECORD")
    for name in REMOVED:
        (root / name).unlink()
    with record.open("w", newline="") as stream:
        csv.writer(stream).writerows(row for row in rows if row[0] not in REMOVED)
    if inventory(root) != kept:
        raise ValueError("Unexpected remaining Pillow libraries")
    (root / "PILLOW-CHANGES.txt").write_text(change_notice())


if __name__ == "__main__":
    reduce_installation(Path(sys.argv[1]))
