"""Capture redistribution materials inside a frozen networkless image, without importing its packages."""

import base64
import hashlib
import json
import os
import re
import sys
from importlib.metadata import distributions
from pathlib import Path

NOTICE = re.compile(r"^(licen[cs]e|copying|notice|copyright|authors|third.party|provenance)", re.IGNORECASE)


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
            if ".dist-info/" in str(file) and ("/licenses/" in str(file) or NOTICE.match(file.name)):
                add(Path(dist.locate_file(file)), Path("/usr/local/lib"))
        if len(files) == count:
            missing.append(name)
    for path in Path("/usr/local/lib").glob("python*/LICENSE.txt"):
        add(path, Path("/usr/local/lib"))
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
        "files": files,
        "hashes": hashes,
        "missing_wheel_notices": sorted(missing),
        "python_version": os.environ["PYTHON_VERSION"],
        "python_sha256": os.environ["PYTHON_SHA256"],
    }


if __name__ == "__main__":
    print(json.dumps(capture(sys.argv[1]), sort_keys=True))
