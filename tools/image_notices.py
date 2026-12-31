"""Capture redistribution materials inside a frozen networkless image, without importing its packages."""

import base64
import hashlib
import json
import os
import re
import sys
from importlib.metadata import distributions
from pathlib import Path
from sysconfig import get_path

NOTICE = re.compile(r"^(licen[cs]e|copying|notice|copyright|authors|third.party|provenance)", re.IGNORECASE)
NATIVE = re.compile(r"\.(?:so(?:\.[^/]+)?|a)$")


def is_notice(path: Path) -> bool:
    return ".dist-info/" in str(path) and ("/licenses/" in str(path) or bool(NOTICE.match(path.name)))


def native_wheels(root: Path) -> dict:
    """Reconcile the filesystem with RECORD without loading any native code."""
    wheels = {}
    seen: set[str] = set()
    for dist in distributions(path=[str(root)]):
        name = re.sub(r"[-_.]+", "-", dist.metadata["Name"]).lower()
        binaries = {}
        metadata = {}
        for entry in dist.files or []:
            relative = str(entry)
            native = NATIVE.search(relative)
            metadata_file = ".dist-info/sboms/" in relative or relative.endswith(".dist-info/WHEEL")
            if not (native or metadata_file or is_notice(Path(relative))):
                continue
            path = root / relative
            if path.resolve() != path or not path.is_relative_to(root) or not path.is_file():
                raise ValueError(f"Unexpected wheel path in {name}")
            with path.open("rb") as stream:
                sha = hashlib.file_digest(stream, "sha256")
            value = base64.urlsafe_b64encode(sha.digest()).decode().rstrip("=")
            if not entry.hash or entry.hash.mode != "sha256" or entry.hash.value != value:
                raise ValueError(f"Wheel RECORD mismatch in {name}")
            if relative in seen:
                raise ValueError("Ambiguous wheel ownership")
            seen.add(relative)
            (binaries if native else metadata)[relative] = sha.hexdigest()
        if binaries:
            tags = re.findall(r"^Tag: (\S+)", dist.read_text("WHEEL") or "", re.MULTILINE)
            if name in wheels or len(tags) != 1 or not re.fullmatch(r"[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+){2}", tags[0]):
                raise ValueError(f"Review native wheel tags in {name}")
            wheels[name] = {"version": dist.version, "tag": tags[0], "binaries": binaries, "metadata": metadata}
    for path in root.rglob("*"):
        if NATIVE.search(path.name) and path.relative_to(root).as_posix() not in seen:
            raise ValueError("Unowned native file")
    return wheels


def capture(target: str) -> dict:
    files: dict[str, str] = {}
    hashes: dict[str, str] = {}
    missing = []
    total = 0

    def add(path: Path, root: Path) -> None:
        nonlocal total
        if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink() or not path.is_file():
            raise ValueError(f"Invalid notice: {path.name}")
        total += path.stat().st_size
        if total > 24 * 1024**2:
            raise ValueError("Unexpected notice volume")
        data = path.read_bytes()
        if not data.strip():
            raise ValueError(f"Empty notice: {path.name}")
        files[path.as_posix()] = base64.b64encode(data).decode("ascii")

    for dist in distributions():
        name = re.sub(r"[-_.]+", "-", dist.metadata["Name"]).lower()
        count = len(files)
        for file in dist.files or []:
            if is_notice(Path(file)):
                add(Path(dist.locate_file(file)), Path("/usr/local/lib"))
        if len(files) == count:
            missing.append(name)
    for path in Path("/usr/local/lib").glob("python*/LICENSE.txt"):
        add(path, Path("/usr/local/lib"))
    if target in {"office-image-decoder", "preview-renderer"}:
        root = Path(get_path("platlib"))
        add(root / "PILLOW-CHANGES.txt", root)
    if target in {"runtime", "preview-renderer"}:
        changes = Path("/usr/share/doc/collabio-psycopg")
        add(changes / "CHANGES", changes)
        loader = Path(get_path("platlib")) / "psycopg/pq/misc.py"
        hashes["psycopg/pq/misc.py"] = hashlib.sha256(loader.read_bytes()).hexdigest()
    if target == "runtime":
        office = Path("/opt/collabio-office")
        for name in ("THIRD_PARTY_NOTICES.txt", "package-lock.json"):
            add(office / name, office)
        for path in office.glob("*.LEGAL.txt"):
            add(path, office)
        bundle = office / "office.bundle.js"
        hashes[bundle.name] = hashlib.sha256(bundle.read_bytes()).hexdigest()
    elif target == "preview-renderer":
        changes = Path("/usr/share/doc/collabio-libreoffice-headless")
        for name in ("CHANGES", "upstream.PKGINFO"):
            add(changes / name, changes)
        for path in Path("/usr/share/fonts").rglob("*.ttf"):
            hashes[path.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    elif target == "office-image-decoder":
        notices = Path("/usr/share/licenses/pscat")
        for path in notices.rglob("*"):
            if path.is_file():
                add(path, notices)
        hashes["pscat"] = hashlib.sha256(Path("/usr/local/bin/pscat").read_bytes()).hexdigest()
    else:
        raise ValueError("Unknown image")
    return {
        "target": target,
        "native_wheels": native_wheels(Path(get_path("platlib"))),
        "files": files,
        "hashes": hashes,
        "missing_wheel_notices": sorted(missing),
        "python_version": os.environ["PYTHON_VERSION"],
        "python_sha256": os.environ["PYTHON_SHA256"],
    }


if __name__ == "__main__":
    print(json.dumps(capture(sys.argv[1]), sort_keys=True))
