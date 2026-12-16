"""Collect verified build inputs for internal distribution review. Never execute upstream recipes."""

import argparse
import base64
import hashlib
import json
import re
import subprocess
import tarfile
import tempfile
import tomllib
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from scan_evidence import distribution_summary

PIP = ("pip", "25.0.1", "88f96547ea48b940a3a385494e181e29fb8637898f88d88737c5049780f196ea")
MIRROR = "https://distfiles.alpinelinux.org/distfiles/"
HOSTS = {
    "distfiles.alpinelinux.org",
    "dl-cdn.alpinelinux.org",
    "files.pythonhosted.org",
    "pypi.org",
    "registry.npmjs.org",
    "static.crates.io",
    "www.python.org",
}
MAX_BYTES = 2 * 1024**3


def filename(name: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_+][a-zA-Z0-9._+@~-]{0,239}", name):
        raise ValueError(f"Unexpected source name {name!r}")
    return name


def checked_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.netloc not in HOSTS or parts.query or parts.fragment:
        raise ValueError("Unexpected source host or URL")
    return url


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, checked_url(newurl))


def request(url: str):
    return urllib.request.build_opener(Redirect).open(checked_url(url), timeout=60)


def digest(path: Path, algorithm: str = "sha256") -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def acquire(path: Path, urls: list[str], checksum: str) -> None:
    algorithm = {64: "sha256", 128: "sha512"}[len(checksum)]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        for url in urls:
            try:
                with tempfile.TemporaryDirectory(dir=path.parent) as tmp, request(url) as response:
                    candidate = Path(tmp) / "download"
                    with candidate.open("wb") as stream:
                        while block := response.read(1024**2):
                            if stream.tell() + len(block) > MAX_BYTES:
                                raise ValueError("Source file too large")
                            stream.write(block)
                    if digest(candidate, algorithm) != checksum:
                        raise ValueError(f"Checksum mismatch: {path.name}")
                    candidate.replace(path)
                    break
            except OSError:
                continue
        else:
            raise OSError(f"Unavailable source: {path.name}")
    if path.is_symlink() or digest(path, algorithm) != checksum:
        raise ValueError(f"Unexpected cached file: {path.name}")


def alpine_recipe(aports: Path, root: Path, name: str, revision: str) -> list[tuple[str, str]]:
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Invalid Alpine packaging revision")
    filename(name)
    git = ["git", "-C", str(aports)]
    locations = subprocess.check_output(
        [*git, "ls-tree", "--name-only", revision, "--", f"main/{name}", f"community/{name}"], text=True
    ).splitlines()
    if len(locations) != 1:
        raise ValueError(f"Unknown Alpine recipe {name}")
    tree = f"{revision}:{locations[0]}"
    listing = subprocess.check_output([*git, "ls-tree", tree], text=True)
    root.mkdir(exist_ok=True, parents=True)
    (root / "git-tree.txt").write_text(listing)
    for line in listing.splitlines():
        details, entry = line.split("\t")
        if details.split()[0] not in {"100644", "100755", "120000"}:
            raise ValueError(f"Review non-file in {name}: {entry}")
        path = root / filename(entry)
        blob = subprocess.check_output([*git, "cat-file", "blob", details.split()[2]])
        if details.startswith("120000 "):
            # Preserve the target as data. Never follow or create an upstream symlink.
            path = path.with_name(path.name + ".link-target")
        path.write_bytes(blob)
    recipe = (root / "APKBUILD").read_text()
    block = re.search(r'(?ms)^sha512sums="([^"]*)"', recipe)
    lines = block[1].strip().splitlines() if block else []
    sums = re.findall(r"(?m)^([a-f0-9]{128})  (\S+)$", block[1] if block else "")
    if len(sums) != len(lines) or (not sums and "sha512sums=" in recipe):
        raise ValueError(f"Review checksums in {name}")
    downloads = []
    for checksum, entry in sums:
        path = root / filename(entry)
        if path.exists():
            if digest(path, "sha512") != checksum:
                raise ValueError(f"Patch mismatch in {name}")
        else:
            downloads.append((entry, checksum))
    return downloads


def alpine_inputs(packages: list[dict], aports: Path, root: Path) -> list[tuple]:
    sources = {
        (p["source"], p["revision"]) for p in packages if p["ecosystem"] == "apk" and p["name"] != ".python-rundeps"
    }
    inputs = []
    for name, revision in sorted(sources):
        folder = Path("apk") / filename(name) / revision
        downloads = alpine_recipe(aports, root / folder / "recipe", name, revision)
        for entry, checksum in downloads:
            urls = [MIRROR + branch + "/" + entry for branch in ("v3.24", "edge")]
            inputs.append((folder / "distfiles" / entry, urls, checksum))
    return inputs


def download_all(root: Path, inputs: list[tuple]) -> None:
    def fetch(item: tuple) -> str | None:
        relative, urls, checksum = item
        try:
            acquire(root / relative, urls, checksum)
        except OSError:
            return str(relative)
        return None

    with ThreadPoolExecutor(max_workers=5) as pool:
        missing = [path for path in pool.map(fetch, inputs) if path]
    print(f"{len(inputs) - len(missing)} of {len(inputs)} verified", flush=True)
    for path in missing:
        print("missing", path, flush=True)
    if missing:
        raise ValueError("Source collection incomplete")


def python_inputs(packages: list[dict], project: Path) -> list[tuple]:
    hashes: dict[tuple[str, str], set[str]] = {}
    for lock in ["requirements.lock", "requirements-preview.lock", "requirements-decoder.lock"]:
        for line in (project / lock).read_text().replace("\\\n", "").splitlines():
            if "==" in line and not line.startswith((" ", "#")):
                name, version = line.split()[0].split("==")
                hashes.setdefault((name, version), set()).update(re.findall("sha256:([a-f0-9]{64})", line))
    names = {(p["name"], p["version"]) for p in packages if p["ecosystem"] == "pypi"}

    def resolve(key: tuple[str, str]) -> tuple:
        name, version = key
        # psycopg-binary is a wheel-only distribution built from psycopg.
        source = "psycopg" if name == "psycopg-binary" else name
        url = f"https://pypi.org/pypi/{filename(source)}/{filename(version)}/json"
        with request(url) as response:
            meta = json.load(response)
        (item,) = [row for row in meta["urls"] if row["packagetype"] == "sdist"]
        sha = item["digests"]["sha256"]
        if sha not in hashes.get((source, version), set()) and (source, version, sha) != PIP:
            raise ValueError(f"Unpinned source: {name} {version}")
        return Path("pypi") / name / filename(item["filename"]), [checked_url(item["url"])], sha

    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(resolve, sorted(names)))


def npm_inputs(lock: dict) -> list[tuple]:
    items = []
    for path, entry in sorted(lock["packages"].items()):
        if not path or entry.get("dev") or entry.get("optional"):
            continue
        name = path.split("node_modules/")[-1]
        version = filename(entry["version"])
        url = entry["resolved"]
        if url != f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz":
            raise ValueError("Unexpected npm artifact")
        algorithm, data = entry["integrity"].split("-", 1)
        checksum = base64.b64decode(data, validate=True).hex()
        if algorithm != "sha512" or len(checksum) != 128:
            raise ValueError("Expected npm SHA-512")
        folder = filename(name.replace("@", "_").replace("/", "__"))
        items.append((Path("npm") / folder / filename(url.split("/")[-1]), [url], checksum))
    return items


def rust_inputs(root: Path, project: Path) -> list[tuple]:
    sha = re.search(
        r"sha256:([a-f0-9]{64}) https://static.crates.io/crates/pscat/pscat-0.8.0.crate",
        (project / "Dockerfile").read_text(),
    )
    if not sha:
        raise ValueError("Missing PSCat pin")
    base = "https://static.crates.io/crates/"
    crate = Path("cargo/pscat/pscat-0.8.0.crate")
    acquire(root / crate, [base + "pscat/" + crate.name], sha[1])
    with tarfile.open(root / crate) as archive:
        lock = tomllib.loads(archive.extractfile("pscat-0.8.0/Cargo.lock").read().decode())
    sums = {(item["name"], item["version"]): item["checksum"] for item in lock["package"] if "checksum" in item}
    sums[("pscat", "0.8.0")] = sha[1]
    result = []
    for entry in (project / "tools/pscat-runtime.txt").read_text().splitlines():
        name, version = entry.split("@")
        path = Path(filename(name)) / filename(f"{name}-{version}.crate")
        result.append((Path("cargo") / path, [base + path.as_posix()], sums[name, version]))
    return result


def bind_inputs(scans: Path) -> tuple[list[dict], dict, dict]:
    """Bind the private inputs to the already verified per-image evidence export."""
    packages = []
    captures = {}
    configs = {}
    for name in ("runtime", "preview-renderer", "office-image-decoder"):
        folder = scans / name
        sums = dict(line.split("  ", 1)[::-1] for line in (folder / "SHA256SUMS").read_text().splitlines())
        for entry in [f"{name}.config-id", f"{name}.image-id", f"{name}-licenses.json", f"collabio-{name}.cdx.json"]:
            if sums[entry] != digest(folder / entry):
                raise ValueError(f"Evidence mismatch: {entry}")
        config = (folder / f"{name}.config-id").read_text().strip()
        report = json.loads((folder / f"{name}-licenses.json").read_text())
        if report["config_id"] != config or not re.fullmatch("sha256:[a-f0-9]{64}", config):
            raise ValueError("Invalid image configuration")
        installed = json.loads((scans / f"{name}-inventory.json").read_text())
        capture = json.loads((scans / f"{name}-notices.json").read_text())
        if distribution_summary(name, capture, installed) != report["distribution"]:
            raise ValueError(f"Unbound materials: {name}")
        packages.extend(installed)
        captures[name] = capture
        configs[name] = config
    return packages, captures, configs


def source_inputs(project: Path, aports: Path, scans: Path, root: Path) -> list[tuple]:
    packages, captures, _ = bind_inputs(scans)
    versions = {(c["python_version"], c["python_sha256"]) for c in captures.values()}
    ((version, sha),) = versions
    archive = f"Python-{filename(version)}.tar.xz"
    inputs = [(Path("python") / archive, [f"https://www.python.org/ftp/python/{version}/{archive}"], sha)]
    lock = json.loads((project / "frontend/office/package-lock.json").read_text())
    built = captures["runtime"]["files"]["/opt/collabio-office/package-lock.json"]
    if json.loads(base64.b64decode(built)) != lock:
        raise ValueError("Editor lock differs from the frozen build")
    changes = captures["preview-renderer"]["files"]["/usr/share/doc/collabio-libreoffice-headless/CHANGES"]
    upstream = re.match(
        r"Alpine (libreoffice-common-[\d.]+-r\d+\.apk) SHA256 ([a-f0-9]{64})\n", base64.b64decode(changes).decode()
    )
    if not upstream:
        raise ValueError("Missing original Alpine package checksum")
    url = "https://dl-cdn.alpinelinux.org/alpine/v3.24/community/x86_64/" + upstream[1]
    inputs.append((Path("original") / filename(upstream[1]), [url], upstream[2]))
    inputs += alpine_inputs(packages, aports, root)
    inputs += npm_inputs(lock)
    inputs += python_inputs(packages, project)
    inputs += rust_inputs(root, project)
    return inputs


def collect(project: Path, aports: Path, scans: Path, cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    inputs = source_inputs(project, aports, scans, cache)
    download_all(cache, inputs)
    index = {str(path): {"locations": urls, "checksum": checksum} for path, urls, checksum in inputs}
    if len(index) != len(inputs):
        raise ValueError("Duplicate source path")
    packages, _, configs = bind_inputs(scans)
    for package in packages:
        if package["ecosystem"] != "apk" or package["name"] == ".python-rundeps":
            continue
        recipe = cache / "apk" / package["source"] / package["revision"] / "recipe"
        entries = [recipe / "git-tree.txt"]
        for line in entries[0].read_text().splitlines():
            details, entry = line.split("\t")
            entries.append(recipe / (entry + ".link-target" if details.startswith("120000 ") else entry))
        for path in entries:
            index[str(path.relative_to(cache))] = {"checksum": digest(path)}
    payload = {"images": configs, "inputs": index}
    (cache / "inputs.json").write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aports", type=Path)
    parser.add_argument("scans", type=Path)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    collect(Path(__file__).resolve().parents[1], args.aports, args.scans, args.cache)
