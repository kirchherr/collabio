"""Compare installed binaries to pinned wheels and collect hash-bound Rust source materials."""

import argparse
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

from distribution_bundle import member_name, read_notices
from distribution_sources import acquire, bind_inputs, digest, download_all, filename, python_pins, request
from image_notices import NATIVE, is_notice
from pillow_profile import REMOVED, retained


def selected_wheels(captures: dict) -> dict:
    selected = {}
    for image, capture in captures.items():
        for name, wheel in capture["native_wheels"].items():
            stem = filename(f"{name.replace('-', '_')}-{wheel['version']}-{wheel['tag']}.whl")
            item = selected.setdefault(stem, {"name": name, "images": [], "wheel": wheel})
            if item["wheel"] != wheel:
                raise ValueError(f"Inconsistent copies of {stem}")
            item["images"].append(image)
    if not selected:
        raise ValueError("No native wheel inventory")
    return selected


def fetch_wheel(path: Path, item: dict, pins: set[str]) -> None:
    name = filename(item["name"])
    version = filename(item["wheel"]["version"])
    with request(f"https://pypi.org/pypi/{name}/{version}/json") as response:
        matches = [
            entry
            for entry in json.load(response)["urls"]
            if entry["packagetype"] == "bdist_wheel" and entry["filename"].lower() == path.name.lower()
        ]
    if len(matches) != 1 or matches[0]["digests"]["sha256"] not in pins:
        raise ValueError(f"Missing unique wheel pin for {name}")
    acquire(path, [matches[0]["url"]], matches[0]["digests"]["sha256"])


def verify_wheel(path: Path, wheel: dict, pins: set[str]) -> dict:
    if path.is_symlink() or digest(path) not in pins:
        raise ValueError(f"Unpinned wheel: {path.name}")
    found = {}
    reports = {}
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 20000 or sum(entry.file_size for entry in entries) > 256 * 1024**2:
            raise ValueError("Wheel exceeds review limits")
        for entry in entries:
            name = entry.filename
            if entry.is_dir():
                continue
            if member_name(name).as_posix() != name or name in found:
                raise ValueError("Ambiguous wheel entry")
            metadata_file = ".dist-info/sboms/" in name or name.endswith(".dist-info/WHEEL")
            if NATIVE.search(name) or metadata_file or is_notice(Path(name)):
                with archive.open(entry) as stream:
                    found[name] = hashlib.file_digest(stream, "sha256").hexdigest()
                if ".dist-info/sboms/" in name:
                    if entry.file_size > 4 * 1024**2:
                        raise ValueError("Oversized wheel SBOM")
                    report = json.loads(archive.read(entry))
                    if report.get("bomFormat") != "CycloneDX" or not report.get("components"):
                        raise ValueError("Review unknown wheel SBOM")
                    reports[name] = report
    binaries = {name: sha for name, sha in found.items() if NATIVE.search(name)}
    metadata = {name: sha for name, sha in found.items() if name not in binaries}
    if path.name.startswith("pillow-") and binaries != wheel["binaries"]:
        binaries = retained(binaries)
    if not binaries or binaries != wheel["binaries"] or metadata != wheel["metadata"]:
        raise ValueError(f"Wheel contents differ from installation: {path.name}")
    return reports


def crate_inputs(reports: dict) -> dict[str, str]:
    result: dict[str, str] = {}
    for report in reports.values():
        for component in report["components"]:
            purl = component.get("purl", "")
            if not purl.startswith("pkg:cargo/"):
                continue
            name = filename(component["name"])
            version = filename(component["version"])
            if purl == f"pkg:cargo/{name}@{version}?download_url=file://{name}" and name.startswith("cryptography-"):
                continue
            hashes = [h["content"] for h in component.get("hashes", []) if h["alg"] == "SHA-256"]
            if purl != f"pkg:cargo/{name}@{version}" or len(hashes) != 1 or not re.fullmatch("[a-f0-9]{64}", hashes[0]):
                raise ValueError(f"Unbound or conflicting Rust dependency: {name}")
            if result.setdefault(f"{name}/{name}-{version}.crate", hashes[0]) != hashes[0]:
                raise ValueError(f"Conflicting Rust dependency: {name}")
    return result


def review(project: Path, scans: Path, cache: Path, output: Path | None) -> None:
    _, captures, configs = bind_inputs(scans)
    wheels = selected_wheels(captures)
    pins = python_pins(project)
    reports = {}
    if output is not None:
        output.mkdir()
        (output / "texts").mkdir()
    for stem, item in sorted(wheels.items()):
        source = cache / stem
        allowed = pins[item["name"], item["wheel"]["version"]]
        if output is None:
            fetch_wheel(source, item, allowed)
        else:
            if source.is_symlink():
                raise ValueError("Invalid cached wheel")
            source = Path(shutil.copyfile(source, output / stem))
        verified = verify_wheel(source, item["wheel"], allowed)
        if item["name"] == "pillow" and REMOVED.isdisjoint(item["wheel"]["binaries"]):
            item["removed_from_installation"] = sorted(REMOVED)
        item["sha256"] = digest(source)
        item["crate_sources"] = sorted(crate_inputs(verified))
        reports.update({f"{stem}/{key}": value for key, value in verified.items()})
    crates = crate_inputs(reports)
    if output is None:
        download_all(
            cache,
            [(Path("cargo") / key, ["https://static.crates.io/crates/" + key], sha) for key, sha in crates.items()],
        )
        return
    notices = {}
    for key, sha in sorted(crates.items()):
        source = cache / "cargo" / key
        if source.is_symlink() or not source.resolve().is_relative_to(cache.resolve()):
            raise ValueError("Invalid cached crate")
        target = output / "cargo" / key
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if digest(target) != sha:
            raise ValueError(f"Rust source mismatch: {key}")
        notices[key] = read_notices(target, output / "texts")
    report = {
        "images": configs,
        "wheels": wheels,
        "crate_sha256": crates,
        "crate_notices": notices,
        "crates_without_top_level_notice": sorted(k for k, entries in notices.items() if not entries),
        "status": "review_required",
        "on_premises": "not_authorized",
    }
    for name, data in [("native-wheels.json", report), ("vendor-sboms.json", reports)]:
        (output / name).write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    files = sorted(path for path in output.rglob("*") if path.is_file())
    with (output / "SHA256SUMS").open("x") as stream:
        for path in files:
            stream.write(f"{digest(path)}  {path.relative_to(output).as_posix()}\n")
    print(digest(output / "SHA256SUMS"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scans", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--offline-output", type=Path)
    args = parser.parse_args()
    review(Path(__file__).resolve().parents[1], args.scans, args.cache, args.offline_output)
