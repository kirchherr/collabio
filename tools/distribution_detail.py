"""Verify the frozen 17 December review and its private source supplements offline."""

import hashlib
import io
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path

from distribution_fonts import member, rebuild, sha

MANIFESTS = {
    "review": "394d8fff7876fb90dfb253a4169ce994d4308632b189a28797e1f480eb6e72f0",
    "supplement": "37df835df8703ae599bdddb123d9c226982e94f7f0645308da99da1c1c42335d",
    "wheels": "9b1c02e79fd3037af4ca2ff20ac29cac949985422a38d14883f9ccb85b698f36",
}
CAPTURE = "5acc1649d9bca545cf65ec4f520aef0d63adf88ff7359372a29713c4166c4bbf"
IMAGES = ("runtime", "preview-renderer", "office-image-decoder")


def verify(path: Path, expected: str) -> None:
    if path.is_symlink() or not path.is_file() or path.resolve() != path:
        raise ValueError(f"Unexpected material: {path.name}")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Changed material: {path.name}")


def check_manifest(root: Path, expected: str) -> None:
    manifest = root / "SHA256SUMS"
    verify(manifest, expected)
    listed = set()
    for line in manifest.read_text().splitlines():
        digest, relative = line.split("  ", 1)
        path = root / relative
        if Path(relative).is_absolute() or not path.resolve().is_relative_to(root) or path in listed:
            raise ValueError("Invalid manifest entry")
        verify(path, digest)
        listed.add(path)
    if not listed or listed != {p for p in root.rglob("*") if p.is_file() or p.is_symlink()} - {manifest}:
        raise ValueError("Unexpected or empty material set")


def der_hashes(data: bytes) -> set[str]:
    result = set()
    for block in re.findall(rb"(?m)^CKA_VALUE MULTILINE_OCTAL\n((?:\\[0-7]{3}|\n)+)^END$", data):
        der = bytes(int(value, 8) for value in re.findall(rb"\\([0-7]{3})", block))
        result.add(sha(der))
    if not result:
        raise ValueError("Missing certificate data")
    return result


def alpine(review: Path, extra: Path, output: Path) -> dict:
    names = {"alpine-base", "alpine-baselayout", "alpine-keys", "ca-certificates", "krb5-conf"}
    captures = []
    packages = []
    for image in IMAGES:
        file = extra / f"{image}.json"
        verify(file, CAPTURE)
        captures.append(json.loads(file.read_bytes()))
        inventory = json.loads((review / "evidence" / image / "inventory.json").read_bytes())
        rows = [p for p in inventory if p["ecosystem"] == "apk" and p["source"] in names]
        packages.append(sorted(rows, key=lambda p: p["name"]))
    if any(rows != packages[0] for rows in packages) or {p["source"] for p in packages[0]} != names:
        raise ValueError("Review updated Alpine scope")
    dirs = {p["source"]: review / "sources/apk" / p["source"] / p["revision"] for p in packages[0]}
    recipes = {name: (p / "recipe/APKBUILD").read_bytes() for name, p in dirs.items()}
    for package in packages[0]:
        declaration = re.search(rb'(?m)^license="(.+)"$', recipes[package["source"]])
        if not declaration or declaration[1].decode() != package["declaration"]:
            raise ValueError("Recipe declaration mismatch")
    files = captures[0]["files"]
    release = re.search(rb"(?m)^pkgver=([0-9.]+)$", recipes["alpine-base"])[1]
    config = recipes["krb5-conf"].split(b"<<EOF\n")[1].split(b"EOF\n")[0]
    matches = {"/etc/alpine-release": sha(release + b"\n"), "/etc/krb5.conf": sha(config)}
    for path in files:
        if path.startswith("/etc/apk/keys/"):
            matches[path] = sha((dirs["alpine-keys"] / "recipe" / Path(path).name).read_bytes())
    with tarfile.open(extra / "netbase_6.4.tar.xz") as archive:
        (output / "netbase-copyright").write_bytes(member(archive, "netbase/debian/copyright"))
        for name in ("services", "protocols"):
            debian = member(archive, f"netbase/etc/{name}")
            if debian != (dirs["alpine-baselayout"] / f"distfiles/{name}-6.4").read_bytes():
                raise ValueError("Different Debian registry file")
            matches[f"/etc/{name}"] = sha(debian)
    if len(matches) != 7 or any(files[path] != digest for path, digest in matches.items()):
        raise ValueError("Alpine file comparison failed")
    (ca,) = (dirs["ca-certificates"] / "distfiles").glob("*.tar.bz2")
    with tarfile.open(ca) as archive:
        for name in ("certdata.txt", "c_rehash.c", "mk-ca-bundle.pl"):
            data = member(archive, f"ca-certificates-20261020/{name}")
            (output / name).write_bytes(data)
    certs = der_hashes((output / "certdata.txt").read_bytes())
    installed = captures[0]["certificate_der"]
    if len(installed) != 118 or len(set(installed)) != 118 or not set(installed) <= certs:
        raise ValueError("Unknown CA certificate")
    return {
        "packages": packages[0],
        "matching_files": matches,
        "bundle_sha256": files["/etc/ssl/certs/ca-certificates.crt"],
        "installed_der": installed,
        "source_certificates": len(certs),
        "review": "File origin only. Check notices, license choices and untested files separately.",
    }


def type1_design(gyre: zipfile.ZipFile, postscript: str) -> dict:
    """Match the older TeX file names by the font identity in the Type 1 header."""
    header = b"%!PS-AdobeFont-1.0: " + postscript.encode("ascii") + b" "
    matches = [path for path in gyre.namelist() if path.endswith(".pfb") and header in gyre.read(path)[:128]]
    if len(matches) != 1:
        raise ValueError("Ambiguous TeX Gyre reference")
    path = matches[0]
    stem = Path(path).stem
    features = gyre.read(f"tex-gyre/doc/{stem}.fea")
    if b"GUST Font License" not in features:
        raise ValueError("Review TeX Gyre feature notice")
    return {"postscript": postscript, "stem": stem, "pfb": sha(gyre.read(path)), "fea": sha(features)}


def decoder_fonts(sources: Path, extra: Path, preview: dict) -> dict:
    from fontTools.ttLib import TTFont

    result = {}
    with (
        tarfile.open(sources / "cargo/pscat/pscat-0.8.0.crate") as archive,
        zipfile.ZipFile(extra / "tex-gyre.zip") as gyre,
        tarfile.open(extra / "urw.tar.gz") as urw,
    ):
        for item in archive:
            if not item.name.endswith((".ttf", ".otf")) or not item.name.startswith("pscat-0.8.0/fonts/"):
                continue
            name = Path(item.name).name
            digest = sha(member(archive, item.name))
            design = {}
            if name in preview:
                match = preview[name]["original_sha256"]
                source = "Liberation"
                design["sfd"] = preview[name]["source_sha256"]
            elif name.startswith("texgyre"):
                reference = gyre.read("tex-gyre/opentype/" + name)
                match = sha(reference)
                source = "TeX Gyre"
                for suffix in ("sfd", "fea"):
                    candidate = f"tex-gyre/source/{Path(name).stem}.{suffix}"
                    if candidate in gyre.namelist():
                        design[suffix] = sha(gyre.read(candidate))
                if not design:
                    with TTFont(io.BytesIO(reference)) as font:
                        design = type1_design(gyre, font["name"].getDebugName(6))
            elif name == "TwemojiMozilla.ttf":
                match = sha((extra / "twemoji.ttf").read_bytes())
                source = "Twemoji Mozilla"
            else:
                (path,) = [p for p in urw.getnames() if p.endswith("/" + name)]
                match = sha(member(urw, path))
                source = "URW"
            result[item.name] = {
                "sha256": digest,
                "source": source,
                "reference_sha256": match,
                "identical": match == digest,
                "design": design,
            }
    if len(result) != 36 or sum("pfb" in row["design"] for row in result.values()) != 13:
        raise ValueError("Review decoder fonts")
    return result


PILLOW = {
    "libXau": "libXau-1.0.12.tar.gz",
    "libXdmcp": "libxdmcp.tar.xz",
    "libavif": "libavif-1.4.2.tar.gz",
    "libbrotlicommon": "brotli-1.2.0.tar.gz",
    "libbrotlidec": "brotli-1.2.0.tar.gz",
    "libbsd": "libbsd.tar.xz",
    "libfreetype": "freetype-2.14.3.tar.gz",
    "libharfbuzz": "harfbuzz-14.5.0.tar.xz",
    "libjpeg": "libjpeg-turbo-3.2.0.tar.gz",
    "liblcms2": "lcms2-2.19.1.tar.gz",
    "liblzma": "xz-5.8.4.tar.gz",
    "libmd": "libmd.tar.xz",
    "libopenjp2": "openjpeg-2.5.4.tar.gz",
    "libpng16": "libpng-1.6.58.tar.gz",
    "libsharpyuv": "libwebp-1.6.0.tar.gz",
    "libtiff": "tiff-4.7.2.tar.gz",
    "libwebp": "libwebp-1.6.0.tar.gz",
    "libwebpdemux": "libwebp-1.6.0.tar.gz",
    "libwebpmux": "libwebp-1.6.0.tar.gz",
    "libxcb": "libxcb-1.17.0.tar.gz",
    "libzstd": "zstd-1.5.7.tar.gz",
}


def elf_dependencies(data: bytes) -> list[str]:
    if not data.startswith(b"\x7fELF"):
        raise ValueError("Not an ELF file")
    with tempfile.NamedTemporaryFile() as temp:
        temp.write(data)
        temp.flush()
        result = subprocess.run(
            ["readelf", "--wide", "--dynamic", temp.name], capture_output=True, check=True, text=True, timeout=15
        )
    return sorted(re.findall(r"\(NEEDED\).*?\[(.*?)\]", result.stdout))


def libraries(wheels: Path, extra: Path) -> dict:
    report = json.loads((wheels / "native-wheels.json").read_bytes())
    records = {}
    seen = set()
    with tarfile.open(extra / "depends.tar") as archive:
        sources = {p.name: sha(member(archive, p.name, 64 * 1024**2)) for p in archive if p.name in PILLOW.values()}
    for stem, wheel in report["wheels"].items():
        with zipfile.ZipFile(wheels / stem) as archive:
            for path, digest in wheel["wheel"]["binaries"].items():
                data = archive.read(path)
                if sha(data) != digest or path in records:
                    raise ValueError("Unbound binary")
                row = {"wheel": stem, "sha256": digest, "needed": elf_dependencies(data)}
                if ".libs/libgcc_s-" in path:
                    (compiler,) = set(re.findall(rb"GCC: [ -~]{4,90}", data))
                    row["compiler_marker"] = compiler.decode()
                    row["candidate_source"] = f"gcc-{compiler.decode().split()[-1]}.tar.xz"
                elif path.startswith("yaml/_yaml."):
                    if b"\x000.2.6\x00" not in data:
                        raise ValueError("Check libyaml version")
                    row["candidate_source"] = "libyaml.tar.gz"
                elif path.startswith("_cffi_backend."):
                    row["candidate_source"] = "libffi.tar.gz"
                if path.startswith("pillow.libs/"):
                    lib = Path(path).name.split("-")[0]
                    source = PILLOW[lib]
                    seen.add(lib)
                    row["candidate_source"] = source
                    if lib == "libavif":
                        markers = ["AOMedia Project AV1 Encoder 3.14.1", "1.5.3-0-gb546257", "libyuv"]
                        if not all(marker.encode() in data for marker in markers):
                            raise ValueError("Review updated AVIF codec")
                        row["markers"] = markers
                        row["additional_candidates"] = ["aom.tar.gz", "dav1d.tar.xz", "libyuv.tar.gz"]
                if "candidate_source" in row:
                    source = row["candidate_source"]
                    if source in sources:
                        row["source_sha256"] = sources[source]
                    else:
                        with (extra / source).open("rb") as stream:
                            row["source_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
                records[path] = row
            if wheel["name"] == "pillow":
                (notice,) = [p for p in archive.namelist() if p.endswith("licenses/LICENSE")]
                text = archive.read(notice)
    if seen != PILLOW.keys() or len(records) != 41:
        raise ValueError("Review changed native inventory")
    with tarfile.open(extra / "pillow.tar") as archive:
        texts = {
            p.name: member(archive, p.name).strip()
            for p in archive
            if p.name.startswith("wheels/dependency_licenses/") and p.isfile()
        }
        if len(texts) != 22 or any(not v or v not in text for v in texts.values()):
            raise ValueError("Missing Pillow dependency notice")
    return {"files": records, "pillow_notices": {name: sha(data) for name, data in texts.items()}}


def additional_notices(extra: Path, output: Path) -> dict:
    """Keep upstream terms separate from the wheel's own notice inventory."""
    requested = {
        "libbsd.tar.xz": ("libbsd-0.12.2/COPYING",),
        "libmd.tar.xz": ("libmd-1.1.0/COPYING",),
        "libxdmcp.tar.xz": ("libXdmcp-1.1.5/COPYING",),
        "aom.tar.gz": ("LICENSE", "PATENTS"),
        "dav1d.tar.xz": ("dav1d-1.5.3/COPYING", "dav1d-1.5.3/doc/PATENTS"),
        "libyuv.tar.gz": ("LICENSE", "PATENTS"),
        "art.tar.gz": ("twemoji-14.0.1/LICENSE", "twemoji-14.0.1/LICENSE-GRAPHICS"),
        "twemoji.tar.gz": ("twemoji-colr-c0460fdb2654dee584e75c4913bfa9fd2f873338/LICENSE.md",),
        "urw.tar.gz": tuple(
            "urw-core35-fonts-f26e9ba646428548c7600668f073848bbcefd78f/" + name
            for name in ("LICENSE.md", "LICENSE.AGPL", "LICENSE.LPPL", "LICENSE.OFL")
        ),
        "openssl-4.1.1.tar.gz": ("openssl-4.1.1/LICENSE.txt",),
        "libffi.tar.gz": ("libffi-3.4.6/LICENSE",),
        "libyaml.tar.gz": ("libyaml-0.2.6/License",),
    }
    for version in ("12.4.0", "14.2.0"):
        requested[f"gcc-{version}.tar.xz"] = (f"gcc-{version}/COPYING3", f"gcc-{version}/COPYING.RUNTIME")
    notices = {}
    with zipfile.ZipFile(extra / "tex-gyre.zip") as gyre:
        name = "tex-gyre/doc/GUST-FONT-LICENSE.txt"
        data = gyre.read(name)
        (output / sha(data)).write_bytes(data)
        notices[name] = sha(data)
    for filename, paths in requested.items():
        remaining = set(paths)
        with tarfile.open(extra / filename, "r|*") as archive:
            for entry in archive:
                if entry.name not in remaining:
                    continue
                data = member(archive, entry)
                (output / sha(data)).write_bytes(data)
                notices[f"{filename}/{entry.name}"] = sha(data)
                remaining.remove(entry.name)
                if not remaining:
                    break
        if remaining:
            raise ValueError(f"Missing notices in {filename}")
    return notices


def embedded_sources(sources: Path, wheels: Path, extra: Path, output: Path) -> dict:
    reports = json.loads((wheels / "vendor-sboms.json").read_bytes())
    components = [c for report in reports.values() for c in report["components"]]
    (ssl,) = [c for c in components if c.get("purl", "").startswith("pkg:generic/openssl@")]
    (digest,) = [h["content"] for h in ssl["hashes"] if h["alg"] == "SHA-256"]
    verify(extra / "openssl-4.1.1.tar.gz", digest)
    local = {c["name"]: c["version"] for c in components if "?download_url=file://" in c.get("purl", "")}
    manifests = {}
    with tarfile.open(sources / "pypi/cryptography/cryptography-51.0.1.tar.gz") as archive:

        def cargo(path: str) -> dict:
            return tomllib.loads(member(archive, f"cryptography-51.0.1/{path}Cargo.toml").decode())

        workspace = cargo("")["workspace"]
        for name, version in local.items():
            path = f"src/rust/{name}"
            if path not in workspace["members"] or workspace["package"]["version"] != version:
                raise ValueError("Unexpected local crate")
            package = cargo(path + "/")["package"]
            if package["name"] != name or package["version"] != {"workspace": True}:
                raise ValueError("Unbound local crate")
            manifests[name] = {"path": path, "version": version}
    if len(manifests) != 7:
        raise ValueError("Incomplete workspace")
    notices = {}
    for package in ("uvloop", "httptools"):
        (path,) = (sources / "pypi" / package).glob("*.tar.gz")
        with tarfile.open(path) as archive:
            for item in archive:
                if item.isfile() and "/vendor/" in item.name and Path(item.name).name.startswith("LICENSE"):
                    data = member(archive, item.name)
                    (output / sha(data)).write_bytes(data)
                    notices[item.name] = sha(data)
    return {"openssl": ssl, "local_crates": manifests, "vendor_notices": notices}


def detail(root: Path, inputs: Path, destination: Path) -> None:
    for folder, digest in MANIFESTS.items():
        check_manifest(root / folder, digest)
    destination.mkdir()
    extra = destination / "sources"
    extra.mkdir()
    index = Path(__file__).with_name("materials-20261217.json")
    shutil.copyfile(index, destination / index.name)
    for name, item in json.loads(index.read_bytes()).items():
        if Path(name).name != name or not name:
            raise ValueError("Invalid source name")
        verify(inputs / name, item["sha256"])
        shutil.copyfile(inputs / name, extra / name)
        verify(extra / name, item["sha256"])
    review = root / "review"
    wheels = root / "wheels"
    supplement = root / "supplement"
    images = json.loads((review / "review.json").read_bytes())["images"]
    for path in (wheels / "native-wheels.json", supplement / "supplement.json"):
        if json.loads(path.read_bytes())["images"] != images:
            raise ValueError("Mixed image sets")
    report = {
        "images": images,
        "manifests": MANIFESTS,
        "status": "review_required",
        "on_premises": "not_authorized",
        "alpine": alpine(review, extra, destination),
        "native": libraries(wheels, extra),
        "embedded": embedded_sources(review / "sources", wheels, extra, destination),
        "additional_notices": additional_notices(extra, destination),
    }
    fonts = json.loads((supplement / "supplement.json").read_bytes())["fonts"]
    preview = rebuild(review / "sources", supplement, fonts, destination / "test-fonts")
    report["preview"] = preview
    report["decoder"] = decoder_fonts(review / "sources", extra, preview)
    (destination / "detail.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    files = sorted(path for path in destination.rglob("*") if path.is_file())
    with (destination / "SHA256SUMS").open("x") as stream:
        for path in files:
            with path.open("rb") as source:
                checksum = hashlib.file_digest(source, "sha256").hexdigest()
            stream.write(f"{checksum}  {path.relative_to(destination).as_posix()}\n")


if __name__ == "__main__":
    detail(Path("/materials"), Path("/extra"), Path("/out/detail"))
