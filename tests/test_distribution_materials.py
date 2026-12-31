"""Review the private distribution pipeline without fetching external materials."""

import base64
import hashlib
import io
import json
import runpy
import tarfile
from pathlib import Path
from unittest.mock import patch

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"


@pytest.fixture
def collector(monkeypatch: pytest.MonkeyPatch) -> dict:
    monkeypatch.syspath_prepend(str(TOOLS))
    return runpy.run_path(str(TOOLS / "distribution_sources.py"))


@pytest.fixture
def bundle(monkeypatch: pytest.MonkeyPatch) -> dict:
    monkeypatch.syspath_prepend(str(TOOLS))
    return runpy.run_path(str(TOOLS / "distribution_bundle.py"))


def test_hosted_editor_requires_attribution_without_exporting_text(collector: dict) -> None:
    lock = {"packages": {"node_modules/demo": {"version": "1", "license": "MIT"}}}
    files = {
        "/opt/collabio-office/package-lock.json": base64.b64encode(json.dumps(lock).encode()).decode(),
        "/opt/collabio-office/THIRD_PARTY_NOTICES.txt": base64.b64encode(b"demo@1 (MIT)\nprivate-text").decode(),
    }
    captured: dict = {
        "target": "runtime",
        "files": files,
        "hashes": {"office.bundle.js": "a" * 64},
        "missing_wheel_notices": [],
        "native_wheels": {},
        "python_version": "3.12.16",
        "python_sha256": "f" * 64,
    }
    summary = collector["distribution_summary"]
    result = summary("runtime", captured, [])
    assert result["editor_packages"] == ["demo@1"]
    assert result["hosted"] == "review_required" and result["on_premises"] == "not_authorized"
    assert "private-text" not in json.dumps(result)
    packages = [
        {"name": "psycopg", "ecosystem": "pypi", "version": "3.3.10"},
        {"name": "libpq", "ecosystem": "apk", "version": "18.7-r0"},
    ]
    with pytest.raises(ValueError, match="change notice"):
        summary("runtime", captured, packages)
    captured["hashes"]["psycopg/pq/misc.py"] = "b" * 64
    change = "/usr/share/doc/collabio-psycopg/CHANGES"
    files[change] = base64.b64encode(b"Installed SHA256 " + b"b" * 64).decode()
    assert change in summary("runtime", captured, packages)["notices_sha256"]
    captured["hashes"]["psycopg/pq/misc.py"] = "c" * 64
    with pytest.raises(ValueError, match="change notice"):
        summary("runtime", captured, packages)
    with pytest.raises(ValueError, match="mismatched"):
        summary("office-image-decoder", captured, [])
    files["/opt/collabio-office/THIRD_PARTY_NOTICES.txt"] = base64.b64encode(b"demo@2 (MIT)").decode()
    with pytest.raises(ValueError, match="attribution"):
        summary("runtime", captured, [])


@pytest.mark.parametrize("url", ["http://pypi.org/a", "https://pypi.org@invalid.test/a", "https://other.invalid/a"])
def test_source_location_must_remain_on_approved_origin(collector: dict, url: str) -> None:
    with pytest.raises(ValueError):
        collector["checked_url"](url)


def test_source_download_and_cache_both_require_digest(collector: dict, tmp_path: Path) -> None:
    target = tmp_path / "source.tar.gz"
    fetch = collector["acquire"]
    checksum = hashlib.sha256(b"original").hexdigest()
    with patch.dict(fetch.__globals__, request=lambda _: io.BytesIO(b"changed")), pytest.raises(ValueError):
        fetch(target, ["https://pypi.org/source"], checksum)
    assert not target.exists()
    target.write_bytes(b"original")
    fetch(target, [], checksum)
    target.write_bytes(b"changed")
    with pytest.raises(ValueError):
        fetch(target, [], checksum)


@pytest.mark.parametrize("path", ["../secret", "/etc/passwd", "dir/../../a", "foo\\bar", "item\nextra"])
def test_unsafe_bundle_member_rejected(bundle: dict, path: str) -> None:
    with pytest.raises(ValueError, match="Unsafe"):
        bundle["member_name"](path)


def test_source_notice_is_data_and_links_are_ignored(bundle: dict, tmp_path: Path) -> None:
    archive = tmp_path / "package.tar.gz"
    with tarfile.open(archive, "w:gz") as stream:
        link = tarfile.TarInfo("package/LICENSE")
        link.type = tarfile.SYMTYPE
        link.linkname = "/etc/passwd"
        stream.addfile(link)
        info = tarfile.TarInfo("package/COPYING")
        info.size = 6
        stream.addfile(info, io.BytesIO(b"notice"))
    sha = hashlib.sha256(b"notice").hexdigest()
    assert bundle["read_notices"](archive, tmp_path) == {"package/COPYING": sha}
    assert (tmp_path / sha).read_bytes() == b"notice"
    assert not (tmp_path / "package").exists()


def test_index_must_belong_to_same_images(bundle: dict, tmp_path: Path) -> None:
    path = tmp_path / "inputs.json"
    path.write_text('{"images":{"runtime":"different"},"inputs":{"file":{}}}')
    output = tmp_path / "out"
    assemble = bundle["assemble"]
    with patch.dict(assemble.__globals__, bind_inputs=lambda _: ([], {}, {"runtime": "expected"})):
        with pytest.raises(ValueError, match="checksum"):
            assemble(tmp_path, tmp_path, tmp_path, output, "false")
        with pytest.raises(ValueError, match="different build"):
            assemble(tmp_path, tmp_path, tmp_path, output, hashlib.sha256(path.read_bytes()).hexdigest())
    assert not output.exists()


def test_checked_in_workflows_collect_only_private_notices() -> None:
    helper = (TOOLS / "image_evidence.sh").read_text()
    assert "tools/image_notices.py" in helper and "$RUNNER_TEMP/$target-notices.json" in helper
    assert "distribution_summary(target, captured, installed)" in (TOOLS / "scan_evidence.py").read_text()
    assert 'href="/office/licenses"' in (TOOLS.parent / "app/suite/ui/office/index.html").read_text()


def test_nested_license_requires_regular_text(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.syspath_prepend(str(TOOLS))
    read = runpy.run_path(str(TOOLS / "distribution_supplement.py"))["read_member"]
    path = tmp_path / "source.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name, payload in [("COPYING", b"text"), ("binary", b"text\x00")]:
            item = tarfile.TarInfo(name)
            item.size = len(payload)
            archive.addfile(item, io.BytesIO(payload))
        link = tarfile.TarInfo("LICENSE")
        link.type = tarfile.SYMTYPE
        link.linkname = "COPYING"
        archive.addfile(link)
    assert read(path, "COPYING") == b"text"
    for entry in ("LICENSE", "binary"):
        with pytest.raises(ValueError, match="Unexpected notice"):
            read(path, entry)


def test_supplement_uses_only_indexed_recipe(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.syspath_prepend(str(TOOLS))
    select = runpy.run_path(str(TOOLS / "distribution_supplement.py"))["indexed_archives"]
    paths = ["apk/sqlite/old/distfiles/src.zip", "apk/sqlite/current/distfiles/src.zip"]
    for path in paths:
        (tmp_path / path).parent.mkdir(parents=True)
        (tmp_path / path).write_bytes(path.encode())
    item = {"locations": ["unused"], "checksum": hashlib.sha512(paths[1].encode()).hexdigest()}
    inputs = {paths[1]: item}
    assert select(tmp_path, inputs, "sqlite") == {"src.zip": tmp_path / paths[1]}
    with pytest.raises(ValueError, match="Ambiguous"):
        select(tmp_path, {**inputs, paths[0]: item}, "sqlite")
    (tmp_path / paths[1]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="Changed"):
        select(tmp_path, inputs, "sqlite")
    with pytest.raises(ValueError, match="Missing"):
        select(tmp_path, {}, "sqlite")
