"""Offline tests for the pinned, private distribution review."""

import io
import json
import runpy
import tarfile
import zipfile
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"


@pytest.fixture
def detail(monkeypatch: pytest.MonkeyPatch) -> dict:
    monkeypatch.syspath_prepend(str(TOOLS))
    return runpy.run_path(str(TOOLS / "distribution_detail.py"))


@pytest.mark.parametrize("change", ["data", "manifest", "extra", "link", "duplicate", "outside"])
def test_frozen_inventory_is_closed(detail: dict, tmp_path: Path, change: str) -> None:
    root = tmp_path / "input"
    root.mkdir()
    data = root / "file"
    data.write_bytes(b"fixture")
    manifest = root / "SHA256SUMS"
    entry = f"{detail['sha'](data.read_bytes())}  file\n"
    manifest.write_text(entry)
    expected = detail["sha"](manifest.read_bytes())
    detail["check_manifest"](root, expected)
    if change == "data":
        data.write_bytes(b"other")
    elif change == "manifest":
        manifest.write_text("")
    elif change == "extra":
        (root / "extra").write_bytes(b"other")
    elif change == "link":
        data.rename(tmp_path / "original")
        data.symlink_to(tmp_path / "original")
    else:
        manifest.write_text(entry + (entry if change == "duplicate" else entry.replace("file", "../outside")))
        expected = detail["sha"](manifest.read_bytes())
    with pytest.raises(ValueError):
        detail["check_manifest"](root, expected)


def test_source_member_cannot_be_a_link_or_oversize(detail: dict) -> None:
    with tarfile.open(fileobj=io.BytesIO(), mode="w") as archive:
        link = tarfile.TarInfo("link")
        link.type = tarfile.SYMTYPE
        link.linkname = "/etc/passwd"
        archive.addfile(link)
        regular = tarfile.TarInfo("regular")
        regular.size = 3
        archive.addfile(regular, io.BytesIO(b"abc"))
        for name in ("link", "regular"):
            with pytest.raises(ValueError, match="Unexpected member"):
                detail["member"](archive, name, 2)


def test_certificate_comparison_uses_octets(detail: dict) -> None:
    record = b"CKA_VALUE MULTILINE_OCTAL\n\\060\\000\nEND\n"
    assert detail["der_hashes"](record) == {detail["sha"](b"0\x00")}
    for data in (b"", record[:-4], record.replace(b"060", b"888")):
        with pytest.raises(ValueError):
            detail["der_hashes"](data)


def test_font_comparison_keeps_width_and_shape_separate(detail: dict) -> None:
    compare = runpy.run_path(str(TOOLS / "distribution_fonts.py"))["compare"]
    first = {10: (1, "a"), 11: (1, "b"), 12: (0, "c")}
    second = {11: (1, "d"), 12: (1, "c"), 13: (1, "e")}
    assert compare(first, second) == {
        "original_codepoints": 3,
        "missing_codepoints": [10],
        "extra_codepoints": [13],
        "changed_widths": [12],
        "changed_outlines": 1,
    }


def test_inputs_are_pinned_to_the_review(detail: dict) -> None:
    index = json.loads((TOOLS / "materials-20261217.json").read_bytes())
    for image in detail["IMAGES"]:
        assert index[image + ".json"]["sha256"] == detail["CAPTURE"]
    assert all(len(bytes.fromhex(item["sha256"])) == 32 for item in index.values())
    assert len(detail["PILLOW"]) == 21
    assert detail["PILLOW"]["libavif"] == "libavif-1.4.2.tar.gz"
    with pytest.raises(ValueError, match="ELF"):
        detail["elf_dependencies"](b"untrusted")


def test_source_width_probe_excludes_unencoded_and_nonzero_glyphs() -> None:
    probe = runpy.run_path(str(TOOLS / "distribution_fonts.py"))["zero_advances"]
    sample = b"Encoding: 1 768 2\nWidth: 0\nEncoding: 2 -1 3\nWidth: 0\nEncoding: 3 769 4\nWidth: 1229\n"
    assert probe(sample) == {768}


def test_type1_pair_needs_unique_postscript_name_and_feature_notice(detail: dict) -> None:
    with zipfile.ZipFile(io.BytesIO(), "w") as archive:
        data = b"%!PS-AdobeFont-1.0: Sample-Regular 1.0"
        archive.writestr("tex-gyre/type1/q.pfb", data)
        archive.writestr("tex-gyre/doc/q.fea", b"GUST Font License")
        pair = detail["type1_design"](archive, "Sample-Regular")
        assert pair["stem"] == "q" and pair["pfb"] == detail["sha"](data)
        archive.writestr("tex-gyre/type1/r.pfb", data)
        with pytest.raises(ValueError, match="Ambiguous"):
            detail["type1_design"](archive, "Sample-Regular")
