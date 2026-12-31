"""Supplement the private review with matching font designs and nested license files."""

import argparse
import hashlib
import json
import subprocess
import tarfile
import zipfile
from pathlib import Path

from distribution_sources import bind_inputs, digest, filename

# Pin the peeled commits independently of the release tags.
FONTS = (
    ("liberationfonts/liberation-sans-narrow", "1.07.6", "5462920fee502b688604472e65af49af951bdd56"),
    ("liberationfonts/liberation-fonts", "2.1.5", "4b0192046158094654e865245832c66d2104219e"),
    ("dejavu-fonts/dejavu-fonts", "version_2_37", "0eda8a319c08835009849583cd090bb5b141ce25"),
)
NESTED = {
    "nspr": ("nspr-4.38.2.tar.gz", "nspr-4.38.2/nspr/LICENSE"),
    "nss": ("nss-3.133.tar.gz", "nss-3.133/nss/COPYING"),
    "sqlite": ("sqlite-src-3540100.zip", "sqlite-src-3540100/LICENSE.md"),
}
LIMIT = 2 * 1024**2


def read_member(path: Path, entry: str) -> bytes:
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive, archive.open(entry) as stream:
            data = stream.read(LIMIT + 1)
    else:
        with tarfile.open(path) as tar:
            info = tar.getmember(entry)
            if not info.isfile():
                raise ValueError("Unexpected notice type")
            data = tar.extractfile(info).read(LIMIT + 1)
    if not data.strip() or len(data) > LIMIT or b"\0" in data:
        raise ValueError("Unexpected notice content")
    return data


def designs(cache: Path, destination: Path) -> dict:
    mapping = {}
    for repo, tag, commit in FONTS:
        name = repo.split("/")[1]
        checkout = cache / name
        url = f"https://github.com/{repo}.git"
        if not checkout.exists():
            subprocess.run(
                ["git", "clone", "--no-checkout", "--depth=1", "--single-branch", "--branch", tag, url, checkout],
                check=True,
            )
        git = ["git", "-C", str(checkout)]
        if subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != commit:
            raise ValueError(f"Unexpected font revision: {repo}")
        package = destination / f"{name}-{tag}.tar"
        with package.open("xb") as stream:
            cmd = [*git, "archive", "--format=tar", f"--prefix={package.stem}/", commit]
            subprocess.run(cmd, stdout=stream, check=True)
        with tarfile.open(package) as tar:
            for entry in tar:
                if entry.isfile() and entry.name.endswith(".sfd"):
                    face = Path(entry.name).stem
                    if face in mapping:
                        raise ValueError("Ambiguous font source")
                    mapping[face] = {"repo": url, "commit": commit, "archive": package.name, "member": entry.name}
    return mapping


def indexed_archives(root: Path, inputs: dict, name: str) -> dict[str, Path]:
    """Resolve the current recipe only, even when the cache retains older revisions."""
    archives = {}
    revisions = set()
    for relative, item in inputs.items():
        if not relative.startswith(f"apk/{name}/") or "locations" not in item:
            continue
        _, _, revision, folder, file = relative.split("/")
        revisions.add(revision)
        if folder != "distfiles" or len(revisions) != 1:
            raise ValueError(f"Ambiguous source revision for {name}")
        path = root / "apk" / filename(name) / filename(revision) / folder / filename(file)
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("Invalid Alpine input")
        if digest(path, "sha512") != item["checksum"]:
            raise ValueError("Changed Alpine input")
        archives[file] = path
    if not archives:
        raise ValueError(f"Missing indexed archive for {name}")
    return archives


def supplement(cache: Path, scans: Path, index_sha256: str, output: Path) -> None:
    _, captures, configs = bind_inputs(scans)
    root = cache / "materials"
    index_path = root / "inputs.json"
    if digest(index_path) != index_sha256:
        raise ValueError("Changed source index")
    index = json.loads(index_path.read_bytes())
    if configs != index["images"]:
        raise ValueError("Mismatched image configurations")

    output.mkdir()
    nested = {}
    for name, (file, entry) in NESTED.items():
        data = read_member(indexed_archives(root, index["inputs"], name)[file], entry)
        (output / f"{name}.txt").write_bytes(data)
        nested[name] = {"archive": file, "member": entry}
    fonts = designs(cache, output)
    binaries = {}
    for name in ("font-dejavu", "font-liberation", "font-liberation-sans-narrow"):
        for package in indexed_archives(root, index["inputs"], name).values():
            with tarfile.open(package) as tar:
                for item in tar:
                    if item.isfile() and item.name.endswith(".ttf"):
                        sha = hashlib.file_digest(tar.extractfile(item), "sha256").hexdigest()
                        binaries[sha] = {"archive": package.name, "member": item.name}
    matches = {}
    for path, sha in captures["preview-renderer"]["hashes"].items():
        if path.endswith(".ttf"):
            matches[path] = {"sha256": sha, "binary": binaries[sha], "design": fonts[Path(path).stem]}
    if len(matches) != len(fonts) or not matches:
        raise ValueError("Incomplete font mapping")
    report = {
        "images": configs,
        "inputs_sha256": index_sha256,
        "fonts": matches,
        "nested_notices": nested,
        "status": "review_required",
        "rebuilt_fonts_verified": False,
    }
    (output / "supplement.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    files = sorted(output.iterdir())
    (output / "SHA256SUMS").write_text("".join(f"{digest(path)}  {path.name}\n" for path in files))
    print(digest(output / "SHA256SUMS"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("scans", type=Path)
    parser.add_argument("index_sha256")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    supplement(args.cache, args.scans, args.index_sha256, args.output)
