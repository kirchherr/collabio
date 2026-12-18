"""Round-trip synthetic documents through the three preview engines offline."""

import hashlib
import subprocess
import tempfile
from pathlib import Path

from PIL import features

if features.check("avif") or features.check("webp"):
    raise RuntimeError("Unexpected Pillow multimedia codec")

SLIDES = """<office:document
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 office:mimetype="application/vnd.oasis.opendocument.presentation" office:version="1.3">
 <office:body><office:presentation><draw:page draw:name="Preview">
 <draw:frame svg:x="2cm" svg:y="2cm" svg:width="15cm" svg:height="3cm">
 <draw:text-box><text:p>SlideCheck 2026</text:p></draw:text-box></draw:frame>
 </draw:page></office:presentation></office:body></office:document>"""


def render(work: Path, source: str, kind: str, marker: str) -> None:
    document = Path(source).with_suffix("." + kind)
    pdf = document.with_suffix(".pdf")

    def run(*args: str | Path) -> bytes:
        return subprocess.check_output(args, cwd=work, timeout=30)

    for path, target in [(source, kind), (document, "pdf")]:
        profile = f"-env:UserInstallation={(work / 'profile').as_uri()}"
        extra = ["--infilter=OpenDocument Presentation Flat XML"] if target == "pptx" else []
        run("soffice", profile, "--headless", *extra, "--convert-to", target, path)
    run("qpdf", "--check", pdf)
    content = run("pdftotext", "-layout", pdf, "-").decode()
    if marker not in content or run("qpdf", "--show-npages", pdf).strip() != b"1":
        raise RuntimeError(f"Unexpected preview for {document}")
    pixels = run("pdftoppm", "-r", "72", pdf)
    if not pixels.startswith(b"P6") or len(set(pixels[100:])) < 8:
        raise RuntimeError(f"Blank preview for {document}")
    lines = sum(bool(line.strip()) for line in content.splitlines())
    print(document, lines, hashlib.sha256(pixels).hexdigest())
    if document.name == "narrow.docx":
        fonts = run("pdffonts", pdf)
        if b"+LiberationSansNarrow " not in fonts or lines != 4:
            raise RuntimeError("Arial Narrow substitution or wrapping changed")


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        for label, font in [("normal", "Arial"), ("narrow", "Arial Narrow"), ("serif", "Cambria")]:
            source = label + ".rtf"
            (work / source).write_text(
                r"{\rtf1\ansi{\fonttbl{\f0 " + font + r";}}\f0\fs24 WriterCheck " + "Alpha 123 " * 36 + "}"
            )
            render(work, source, "docx", "WriterCheck")
        (work / "sheet.csv").write_text("SheetCheck,2026\n")
        render(work, "sheet.csv", "xlsx", "SheetCheck")
        (work / "slides.fodp").write_text(SLIDES)
        render(work, "slides.fodp", "pptx", "SlideCheck")


if __name__ == "__main__":
    main()
