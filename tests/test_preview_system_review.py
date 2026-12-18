"""Synthetic cases for the private preview dependency review."""

import io
import runpy
import tarfile
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"


@pytest.mark.parametrize("change", ["none", "missing", "link", "empty", "wrong_root"])
def test_webp_needs_original_license_authors_and_patents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    monkeypatch.syspath_prepend(str(TOOLS))
    read = runpy.run_path(str(TOOLS / "distribution_bundle.py"))["read_notices"]
    path = tmp_path / "libwebp-1.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name in ("AUTHORS", "COPYING", "PATENTS"):
            if name == "PATENTS" and change == "missing":
                continue
            root = "other" if name == "PATENTS" and change == "wrong_root" else "libwebp"
            entry = tarfile.TarInfo(f"{root}/{name}")
            data = name.encode()
            if name == "PATENTS" and change == "link":
                entry.type = tarfile.SYMTYPE
                entry.linkname = "COPYING"
                data = b""
            if name == "PATENTS" and change == "empty":
                data = b" "
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
    if change != "none":
        with pytest.raises(ValueError, match="WebP"):
            read(path, tmp_path, webp=True)
    else:
        files = read(path, tmp_path, webp=True)
        assert (tmp_path / files["libwebp/PATENTS"]).read_bytes() == b"PATENTS"
        assert "libwebp/PATENTS" not in read(path, tmp_path)


def test_two_point_mono_comparison_preserves_other_differences() -> None:
    classify = runpy.run_path(str(TOOLS / "distribution_fonts.py"))["isolated_points"]
    original = ([(3, 4), (0, 0)], [1], [1, 0])
    export = ([(3, 4), (3, 4)], [1], [1, 0])
    assert classify(original, export) == [1]
    assert classify(original, original) == []
    assert classify(original, (export[0], [1], [1, 1])) is None
    assert classify(original, ([(3, 4), (3, 5)], [1], [1, 0])) is None
    assert classify(original, (export[0], [0, 1], [1, 0])) is None
    assert classify((original[0] + [(0, 1)], [2], [1, 0, 1]), (export[0] + [(0, 1)], [2], [1, 0, 1])) is None
