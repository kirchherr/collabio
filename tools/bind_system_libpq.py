"""Bind the pinned Psycopg Python client to Alpine libpq in a networkless build step."""

import base64
import csv
import hashlib
from importlib.metadata import distribution
from pathlib import Path

ORIGINAL = "80c2adbfd6dca2c4e28c2a00744f883e740dd70140173f40a54e722ef42db054"
MODULE = "psycopg/pq/misc.py"
LIBRARY = "/usr/lib/libpq.so.5"
CHANGE = "Collabio 2026-12-17: use Alpine libpq directly on Linux."


def bind(original: bytes) -> bytes:
    lookup = b'        libname = ctypes.util.find_library("pq")'
    if hashlib.sha256(original).hexdigest() != ORIGINAL or original.count(lookup) != 1:
        raise ValueError("Review updated Psycopg loader")
    return original.replace(lookup, f'        # {CHANGE}\n        libname = "{LIBRARY}"'.encode())


def record(data: bytes) -> list[str]:
    value = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
    return [MODULE, f"sha256={value}", str(len(data))]


def main() -> None:
    dist = distribution("psycopg")
    if dist.version != "3.3.10" or not Path(LIBRARY).is_file():
        raise ValueError("Unexpected Psycopg or missing system libpq")
    path = Path(dist.locate_file(MODULE))
    manifest = Path(dist.locate_file(f"psycopg-{dist.version}.dist-info/RECORD"))
    original = path.read_bytes()
    updated = bind(original)
    with manifest.open(newline="") as stream:
        entries = list(csv.reader(stream))
    if [row for row in entries if row[0] == MODULE] != [record(original)]:
        raise ValueError("Unexpected Psycopg RECORD")
    entries[entries.index(record(original))] = record(updated)
    path.write_bytes(updated)
    with manifest.open("w", newline="") as stream:
        csv.writer(stream).writerows(entries)
    notice = Path("/usr/share/doc/collabio-psycopg/CHANGES")
    notice.parent.mkdir(parents=True)
    notice.write_text(
        f"{CHANGE}\nPsycopg {dist.version} {MODULE}\n"
        f"Original SHA256 {ORIGINAL}\nInstalled SHA256 {hashlib.sha256(updated).hexdigest()}\n"
    )


if __name__ == "__main__":
    main()
