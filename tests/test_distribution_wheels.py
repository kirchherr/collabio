"""Synthetic wheel and installed file checks. No external requests."""

import base64
import hashlib
import json
import runpy
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"


@pytest.fixture
def wheels(monkeypatch: pytest.MonkeyPatch) -> dict:
    monkeypatch.syspath_prepend(str(TOOLS))
    return runpy.run_path(str(TOOLS / "distribution_wheels.py"))


@pytest.fixture
def installed(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    info = root / "example-1.dist-info"
    (info / "sboms").mkdir(parents=True)
    (info / "licenses").mkdir()
    (info / "METADATA").write_text("Name: example\nVersion: 1\n")
    (info / "WHEEL").write_text("Tag: cp312-abi3-linux_x86_64\n")
    (info / "licenses/LICENSE").write_text("Private notice")
    (info / "sboms/embedded.json").write_text('{"bomFormat":"CycloneDX","components":[{"name":"example"}]}')
    (root / "example.libs").mkdir()
    (root / "example.libs/libdemo.so.1").write_bytes(b"fixture")
    lines = []
    for path in root.rglob("*"):
        if path.is_file():
            sha = base64.urlsafe_b64encode(hashlib.sha256(path.read_bytes()).digest()).decode().rstrip("=")
            lines.append(f"{path.relative_to(root)},sha256={sha},{path.stat().st_size}\n")
    (info / "RECORD").write_text("".join(lines))
    return root


def capture(root: Path) -> dict:
    result: dict = runpy.run_path(str(TOOLS / "image_notices.py"))["native_wheels"](root)
    return result


@pytest.mark.parametrize("filename", ["example.libs/libdemo.so.1", "extra.so", "example-1.dist-info/licenses/LICENSE"])
def test_unowned_or_altered_native_installation_fails(installed: Path, filename: str) -> None:
    (installed / filename).write_bytes(b"modified")
    with pytest.raises(ValueError, match=r"RECORD|Unowned"):
        capture(installed)


def test_native_summary_binds_versions_and_private_evidence(installed: Path) -> None:
    summary = runpy.run_path(str(TOOLS / "scan_evidence.py"))["wheel_summary"]
    packages = [{"name": "example", "version": "1", "ecosystem": "pypi"}]
    evidence = capture(installed)
    result = summary(evidence, packages)
    assert result["packages"] == result["native_files"] == 1
    assert "libdemo" not in json.dumps(result)
    evidence["example"]["binaries"]["example.libs/libdemo.so.1"] = "0" * 64
    assert result["sha256"] != summary(evidence, packages)["sha256"]
    packages[0]["version"] = "2"
    with pytest.raises(ValueError, match="Unexpected"):
        summary(evidence, packages)
    packages[0]["name"] = "pillow"
    with pytest.raises(ValueError, match="Missing"):
        summary({}, packages)


def test_wheel_and_installed_bytes_need_independent_match(wheels: dict, installed: Path, tmp_path: Path) -> None:
    wheel = capture(installed)["example"]
    path = tmp_path / "example.whl"
    with zipfile.ZipFile(path, "w") as archive:
        for entry in installed.rglob("*"):
            if entry.is_file():
                archive.write(entry, entry.relative_to(installed))
    verify = wheels["verify_wheel"]
    pins = {hashlib.sha256(path.read_bytes()).hexdigest()}
    assert list(verify(path, wheel, pins)) == ["example-1.dist-info/sboms/embedded.json"]
    with pytest.raises(ValueError, match="Unpinned"):
        verify(path, wheel, {"0" * 64})
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("surprise.so", b"additional")
    with pytest.raises(ValueError, match="differ"):
        verify(path, wheel, {hashlib.sha256(path.read_bytes()).hexdigest()})


def test_cross_image_disagreement_rejected(wheels: dict, installed: Path) -> None:
    inputs = {image: {"native_wheels": capture(installed)} for image in ("runtime", "preview-renderer")}
    assert len(wheels["selected_wheels"](inputs)) == 1
    inputs["runtime"]["native_wheels"]["example"]["metadata"].clear()
    with pytest.raises(ValueError, match="Inconsistent"):
        wheels["selected_wheels"](inputs)


@pytest.mark.parametrize("change", ["none", "altered", "extra", "record", "different_subset"])
def test_pillow_removes_only_reviewed_binaries(tmp_path: Path, change: str) -> None:
    profile = runpy.run_path(str(TOOLS / "pillow_profile.py"))
    remove = profile["reduce_installation"]
    root = tmp_path / "site"
    info = root / "pillow-13.0.0.dist-info"
    info.mkdir(parents=True)
    record = info / "RECORD"
    keep = "PIL/_imaging.so"
    removed = sorted(profile["REMOVED"])
    assert len(removed) == 7
    for name in [keep, *removed]:
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_bytes(name.encode())
    record.write_text("".join(f"{name},,\n" for name in [keep, *removed]))
    before = profile["inventory"](root)
    after = {keep: before[keep]}
    if change == "altered":
        (root / removed[0]).write_bytes(b"unknown")
    elif change == "extra":
        (root / "PIL/other.so").write_bytes(b"other")
    elif change == "record":
        record.write_text(f"{keep},,\n")
    elif change == "different_subset":
        after = {}
    with patch.dict(
        remove.__globals__,
        ORIGINAL=profile["fingerprint"](before),
        INSTALLED=profile["fingerprint"](after),
    ):
        if change != "none":
            with pytest.raises(ValueError):
                remove(root)
            assert all((root / name).is_file() for name in removed)
            return
        remove(root)
        assert profile["inventory"](root) == after
        assert record.read_text() == f"{keep},,\n"
        notice = (root / "PILLOW-CHANGES.txt").read_text()
        assert all(name in notice for name in removed)


def test_image_scan_rejects_restored_pillow_codecs(wheels: dict) -> None:
    scan = runpy.run_path(str(TOOLS / "scan_evidence.py"))
    packages = [{"name": "pillow", "version": "13.0.0", "ecosystem": "pypi"}]
    wheel = {
        "version": "13.0.0",
        "metadata": {"pillow.dist-info/sboms/vendor.json": "1" * 64},
        "binaries": {name: "2" * 64 for name in wheels["REMOVED"]},
    }
    with pytest.raises(ValueError, match="Pillow native"):
        scan["wheel_summary"]({"pillow": wheel}, packages)
    capture = {"target": "preview-renderer", "files": {"other": "YWJj"}, "hashes": {}}
    with pytest.raises(ValueError, match="Pillow change"):
        scan["distribution_summary"]("preview-renderer", capture, packages)


def test_psycopg_requires_system_client_without_bundled_libraries() -> None:
    summary = runpy.run_path(str(TOOLS / "scan_evidence.py"))["wheel_summary"]
    packages = [{"name": "psycopg", "version": "3.3.10", "ecosystem": "pypi"}]
    with pytest.raises(ValueError, match="system libpq"):
        summary({}, packages)
    packages.append({"name": "libpq", "version": "18.7-r0", "ecosystem": "apk"})
    assert summary({}, packages)["packages"] == 0
    for name in ("psycopg-binary", "psycopg-c"):
        with pytest.raises(ValueError, match="native Psycopg"):
            summary({}, [*packages, {"name": name, "version": "3.3.10", "ecosystem": "pypi"}])


def test_psycopg_loader_change_requires_reviewed_source() -> None:
    bind = runpy.run_path(str(TOOLS / "bind_system_libpq.py"))["bind"]
    original = b'        libname = ctypes.util.find_library("pq")'
    with patch.dict(bind.__globals__, ORIGINAL=hashlib.sha256(original).hexdigest()):
        changed = bind(original)
        assert b"/usr/lib/libpq.so.5" in changed and b"Collabio" in changed
        for invalid in (changed, original + b"\n", original + original):
            with pytest.raises(ValueError, match="loader"):
                bind(invalid)


def test_registry_crate_needs_unique_digest_and_matching_identity(wheels: dict) -> None:
    sha = "a" * 64
    crate = {"purl": "pkg:cargo/test@1", "name": "test", "version": "1", "hashes": [{"alg": "SHA-256", "content": sha}]}
    collect = wheels["crate_inputs"]
    assert collect({"a": {"components": [crate, crate]}}) == {"test/test-1.crate": sha}
    conflict = {"hashes": [{"alg": "SHA-256", "content": "b" * 64}]}
    changes: list[dict] = [{"hashes": []}, {"name": "../x"}, {"version": "2"}, conflict]
    for other in changes:
        with pytest.raises(ValueError):
            collect({"a": {"components": [crate]}, "b": {"components": [crate | other]}})


def test_offline_review_rechecks_sources_before_manifest(wheels: dict, tmp_path: Path) -> None:
    review = wheels["review"]
    cache = tmp_path / "cache"
    source = cache / "cargo/test/test-1.crate"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"tamper")
    (cache / "example-1-cp312-abi3-linux.whl").write_bytes(b"fixture")
    inputs = {"runtime": {"native_wheels": {"example": {"tag": "cp312-abi3-linux", "version": "1"}}}}
    output = tmp_path / "out"
    with (
        patch.dict(
            review.__globals__,
            bind_inputs=lambda _: ([], inputs, {}),
            python_pins=lambda _: {("example", "1"): set()},
            verify_wheel=lambda *_: {},
            crate_inputs=lambda _: {"test/test-1.crate": "0" * 64},
        ),
        pytest.raises(ValueError, match="Rust source mismatch"),
    ):
        review(tmp_path, tmp_path, cache, output)
    assert not (output / "SHA256SUMS").exists()
