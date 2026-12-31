"""Assemble an offline, private review directory. Never publish or authorize distribution."""

import argparse
import base64
import hashlib
import json
import re
import shutil
import tarfile
from pathlib import Path, PurePosixPath

from distribution_sources import bind_inputs, digest

NOTICE = re.compile(r"(license|licence|copying|notice|copyright|authors|third.party)([._-].*)?", re.IGNORECASE)
LIMIT = 2 * 1024**2


def member_name(value: str) -> Path:
    path = PurePosixPath(value)
    if not path.parts or path.is_absolute() or ".." in path.parts or "\\" in value or any(ord(c) < 32 for c in value):
        raise ValueError("Unsafe bundle path")
    return Path(*path.parts)


def write_notice(root: Path, data: bytes) -> str:
    sha = hashlib.sha256(data).hexdigest()
    (root / sha).write_bytes(data)
    return sha


def read_notices(archive: Path, store: Path, *, webp: bool = False) -> dict[str, str]:
    """Bounded top-level text candidates only. Do not unpack paths or follow links."""
    result = {}
    if not archive.name.endswith((".tar.gz", ".tgz", ".tar.bz2", ".tar.xz", ".crate")):
        if webp:
            raise ValueError("Unexpected WebP archive")
        return result
    with tarfile.open(archive, "r|*") as members:
        for i, member in enumerate(members):
            if i > 300_000 or member.offset > 6 * 1024**3 or len(result) > 100:
                raise ValueError(f"Archive review limit exceeded: {archive.name}")
            path = PurePosixPath(member.name)
            if not member.isfile() or not 0 < member.size <= LIMIT or len(path.parts) > 2:
                continue
            if NOTICE.fullmatch(path.name) or (webp and path.name == "PATENTS"):
                member_name(member.name)
                stream = members.extractfile(member)
                data = stream.read(LIMIT + 1)
                if data.strip() and b"\0" not in data:
                    result[member.name] = write_notice(store, data)
    if webp:
        expected = {"AUTHORS", "COPYING", "PATENTS"}
        roots = {Path(key).parent for key in result if Path(key).name in expected}
        if len(roots) != 1 or not expected.issubset(Path(key).name for key in result):
            raise ValueError("Missing WebP attribution or patent text")
    return result


def copy_inputs(cache: Path, output: Path, index: dict) -> tuple[dict, list[str]]:
    notices = {}
    recipes = set()
    for relative, item in sorted(index.items()):
        source = cache / member_name(relative)
        if source.is_symlink() or not source.resolve().is_relative_to(cache.resolve()) or not source.is_file():
            raise ValueError("Invalid input path")
        target = output / "sources" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        algorithm = {64: "sha256", 128: "sha512"}[len(item["checksum"])]
        if digest(target, algorithm) != item["checksum"]:
            raise ValueError(f"Changed input: {relative}")
        if relative.startswith("apk/"):
            recipes.add(relative.split("/")[1])
        if "locations" in item and relative.startswith("apk/"):
            webp = relative.startswith("apk/libwebp/") and target.name.startswith("libwebp-")
            matches = read_notices(target, output / "texts", webp=webp)
            if matches:
                notices[relative] = matches
    missing = recipes - {path.split("/")[1] for path in notices}
    return notices, sorted(missing)


def assemble(project: Path, scans: Path, cache: Path, output: Path, index_sha256: str) -> None:
    _, captures, configs = bind_inputs(scans)
    index_path = cache / "inputs.json"
    if digest(index_path) != index_sha256:
        raise ValueError("Source index checksum mismatch")
    index = json.loads(index_path.read_bytes())
    if configs != index["images"] or not index["inputs"]:
        raise ValueError("Sources belong to a different build")
    output.mkdir()
    store = output / "texts"
    store.mkdir()
    notices, missing = copy_inputs(cache, output, index["inputs"])
    shutil.copyfile(index_path, output / "inputs.json")
    for name, capture in captures.items():
        evidence = output / "evidence" / name
        evidence.mkdir(parents=True)
        for file in (
            "SHA256SUMS",
            f"{name}.config-id",
            f"{name}.image-id",
            f"{name}-licenses.json",
            f"collabio-{name}.cdx.json",
        ):
            shutil.copyfile(scans / name / file, evidence / file)
        for file in [f"{name}-security.json"] + (["repository-security.json"] if name == "runtime" else []):
            shutil.copyfile(scans / name / file, evidence / file)
        shutil.copyfile(scans / f"{name}-inventory.json", evidence / "inventory.json")
        notices[name] = {}
        for path, encoded in capture["files"].items():
            data = base64.b64decode(encoded, validate=True)
            notices[name][path] = write_notice(store, data)
            if name == "runtime" and path == "/opt/collabio-office/THIRD_PARTY_NOTICES.txt":
                (output / "EDITOR_NOTICES.txt").write_bytes(data)
    for entry in (
        "Dockerfile",
        "tools/build_headless_office.py",
        "tools/bind_system_libpq.py",
        "tools/pillow_profile.py",
        "tools/pscat-runtime.txt",
        "requirements.lock",
        "requirements-preview.lock",
        "requirements-decoder.lock",
        "frontend/office/build.mjs",
        "frontend/office/package-lock.json",
    ):
        target = output / "build" / entry
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(project / entry, target)
    report = {
        "images": configs,
        "hosted": "review_required",
        "on_premises": "not_authorized",
        "apk_without_top_level_notice": missing,
        "wheel_notices_missing": {name: data["missing_wheel_notices"] for name, data in captures.items()},
        "manual_review": [
            "Delivery scope and owners, service infrastructure and separately installed components",
            "Editor notices and rights to generated documents and embedded assets",
            "Alpine recipes, build scripts, toolchain, font sources and local LibreOffice modifications",
            "Compare the separate native wheel report, Pillow libraries and system libpq sources",
            "Source completeness, license choices, relinking and downstream terms",
        ],
    }
    for file, payload in (("review.json", report), ("notices.json", notices)):
        (output / file).write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n")
    (output / "README.txt").write_text(
        "PRIVATE REVIEW COPY. No publication or customer delivery authorized.\n"
        "Start with review.json. EDITOR_NOTICES.txt is the browser notice at /office/licenses.\n"
        "notices.json maps image paths and source archives to the original bytes in texts/<SHA-256>.\n"
        "Source text detection is partial. Check each upstream archive and embedded component manually.\n"
        "inputs.json lists build inputs. Keep the corresponding evidence and local build changes together.\n"
        "Alpine git-tree.txt lists original modes. Files ending .link-target store symlink targets as text.\n"
        "Verify SHA256SUMS and its independently stored digest before review.\n"
    )
    files = sorted(path for path in output.rglob("*") if path.is_file())
    with (output / "SHA256SUMS").open("x") as stream:
        for path in files:
            stream.write(f"{digest(path)}  {path.relative_to(output).as_posix()}\n")
    print(digest(output / "SHA256SUMS"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("scans", "cache", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("index_sha256")
    args = parser.parse_args()
    assemble(Path(__file__).resolve().parents[1], args.scans, args.cache, args.output, args.index_sha256)
