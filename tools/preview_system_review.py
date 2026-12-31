"""Offline evidence for the frozen December 17 preview and font comparison."""

import json
import re
import tarfile
import zipfile
from pathlib import Path

from distribution_bundle import read_notices
from distribution_detail import elf_dependencies, verify
from distribution_fonts import contour_changes, member, metrics, mono_probe, sha

PREVIEW = "164a1efa8fac752c9cb7a79ae0e83ecbed1204e5c85184e5117b1812e78138a3"
REPORT = "e534d824aef14a4eaee302dda306edd9232bea0c4190737226469d403374e5ae"
WEBP = "e4ab7009bf0629fd11982d4c2aa83964cf244cffba7347ecd39019a9e38c4564"
SONAMES = {"libwebp.so.7", "libsharpyuv.so.0", "libtiff.so.6"}
FAMILIES = ("Adventor", "Bonum", "Chorus", "Heros", "Pagella", "Schola")


def links(path: Path, config: str) -> dict:
    """Inspect the pinned archive as data, without loading its libraries."""
    verify(path, PREVIEW)
    result = {}
    with tarfile.open(path) as image:
        (manifest,) = json.loads(member(image, "manifest.json"))
        if "sha256:" + sha(member(image, manifest["Config"])) != config:
            raise ValueError("Wrong preview configuration")
        for layer in manifest["Layers"]:
            with tarfile.open(fileobj=image.extractfile(layer), mode="r|*") as archive:
                for entry in archive:
                    if not entry.isfile() or entry.size < 4:
                        continue
                    stream = archive.extractfile(entry)
                    if stream.read(4) != b"\x7fELF":
                        continue
                    data = b"\x7fELF" + stream.read()
                    if not any(name.encode() in data for name in SONAMES):
                        continue
                    needed = sorted(SONAMES.intersection(elf_dependencies(data)))
                    if needed:
                        if entry.name in result:
                            raise ValueError("Multiple layers provide the same library")
                        result[entry.name] = {"sha256": sha(data), "needed": needed}
    if not result:
        raise ValueError("Missing WebP dependency evidence")
    return result


def gyre(archive: zipfile.ZipFile, decoder: dict, output: Path) -> dict:
    names = {Path(path).name for path in archive.namelist()}
    manifests = {}
    for family in FAMILIES:
        for kind in ("MANIFEST", "README"):
            name = f"{kind}-TeX-Gyre-{family}.txt"
            data = archive.read("tex-gyre/doc/" + name)
            (output / name).write_bytes(data)
            if kind == "MANIFEST":
                paths = re.findall(r"(?:fonts|doc|tex|source)/[^\s]+", data.decode())
                manifests[family] = {Path(path).name for path in paths}
    matches = {}
    for path, row in decoder.items():
        if row["source"] != "TeX Gyre":
            continue
        name = Path(path).name
        # The four Schola OTF entries use a capital S only in the family manifest.
        listed = name.replace("texgyreschola-", "texgyreSchola-")
        (family,) = [key for key, entries in manifests.items() if listed in entries]
        design = row["design"]
        stem = design.get("stem", Path(name).stem)
        if sha(archive.read("tex-gyre/opentype/" + name)) != row["sha256"]:
            raise ValueError("Different TeX Gyre reference")
        parts = {"sfd": "source", "fea": "source"} if "sfd" in design else {"pfb": "type1", "fea": "doc"}
        for ext, folder in parts.items():
            file = f"{stem}.{ext}"
            if file not in manifests[family] or sha(archive.read(f"tex-gyre/{folder}/{file}")) != design[ext]:
                raise ValueError("Unbound TeX Gyre file")
        matches[name] = {"family": family, "listed": listed}
    if len(matches) != 21:
        raise ValueError("Incomplete TeX Gyre coverage")
    return {"faces": matches, "unmatched_basenames": {k: sorted(v - names) for k, v in manifests.items()}}


def mono(base: Path, exports: Path, report: dict) -> dict:
    supplement = json.loads((base / "supplement/supplement.json").read_bytes())
    if supplement["images"] != report["images"]:
        raise ValueError("Different font source set")
    result = {}
    for path, item in supplement["fonts"].items():
        name = Path(path).name
        if not name.startswith("LiberationMono"):
            continue
        binary, design = item["binary"], item["design"]
        (source,) = (base / "review/sources/apk").glob(f"font-*/*/distfiles/{binary['archive']}")
        with tarfile.open(source) as archive:
            original = member(archive, binary["member"])
        with tarfile.open(base / "supplement" / design["archive"]) as archive:
            sfd = member(archive, design["member"])
        row = report["preview"][name]
        if sha(original) != row["original_sha256"] or sha(sfd) != row["source_sha256"]:
            raise ValueError("Different Mono inputs")
        verify(exports / name, row["built_sha256"])
        trial, _ = mono_probe(sfd, (exports / name).read_bytes())
        changes = contour_changes(original, trial)
        before, after = metrics(original), metrics(trial)
        if any(before[k][0] != after[k][0] for k in before) or any(not points for points in changes.values()):
            raise ValueError("Review unclassified Mono differences")
        result[name] = changes
    if len(result) != 4:
        raise ValueError("Incomplete Mono comparison")
    return result


def main() -> None:
    base = Path("/materials")
    verify(base / "fonts.json", REPORT)
    report = json.loads((base / "fonts.json").read_bytes())
    output = Path("/out/system-review")
    output.mkdir()
    (webp,) = (base / "review/sources/apk/libwebp").glob("*/distfiles/libwebp-1.6.0.tar.gz")
    verify(webp, WEBP)
    refs = json.loads(Path(__file__).with_name("materials-20261217.json").read_bytes())
    reference = base / "references/tex-gyre.zip"
    verify(reference, refs["tex-gyre.zip"]["sha256"])
    with zipfile.ZipFile(reference) as archive:
        families = gyre(archive, report["decoder"], output)
    result = {
        "status": "review_required",
        "images": report["images"],
        "links": links(Path("/preview.tar"), report["images"]["preview-renderer"]),
        "webp": read_notices(webp, output, webp=True),
        "gyre": families,
        "mono": mono(base, Path("/previous/test-fonts"), report),
    }
    (output / "review.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
