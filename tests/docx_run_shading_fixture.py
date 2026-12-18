"""Stored synthetic DOCX with exact native-palette direct run shading."""

from docx_paragraph_alignment_fixture import literal, paragraph
from work_e2e_docx import synthetic_docx

SOURCE_ID = "work-e2e-stored-docx-run-shading"
SOURCE_VERSION = "stored-docx-run-shading-v1"
SOURCE_TITLE = "Synthetische gespeicherte DOCX-Quelle mit Textschattierungen"
PALETTE = (
    ("FEF08A", "yellow", "GELBBELEG"),
    ("D9F99D", "lime", "LIMETTENBELEG"),
    ("BAE6FD", "cyan", "CYANBELEG"),
    ("FBCFE8", "pink", "ROSABELEG"),
    ("DDD6FE", "lavender", "LAVENDELBELEG"),
    ("E5E7EB", "gray", "GRAUBELEG"),
)


def shaded_run(text: str, fill: str | None, properties: str = "") -> str:
    marker = '<w:shd w:val="nil"/>' if fill is None else f'<w:shd w:val="clear" w:fill="{fill}"/>'
    return f"<w:r><w:rPr>{marker}{properties}</w:rPr><w:t>{text}</w:t></w:r>"


def run_shading_docx() -> bytes:
    size = '<w:sz w:val="24"/>'
    colored = "".join(
        paragraph(shaded_run(label, fill.lower() if index % 2 else fill, size + ("<w:b/>" if index == 0 else "")))
        for index, (fill, _color, label) in enumerate(PALETTE)
    )
    return synthetic_docx(
        body=paragraph(literal("SCHATTIERUNGEN"), other_properties='<w:pStyle w:val="Heading1"/>')
        + colored
        + paragraph(shaded_run("OHNEBELEG", None, size))
        + paragraph(
            shaded_run(
                "MISCHBELEG",
                "BAE6FD",
                '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/><w:sz w:val="28"/>'
                '<w:color w:val="1D4ED8"/><w:vertAlign w:val="superscript"/><w:caps/>',
            )
        )
        + "<w:tbl><w:tr><w:trPr><w:tblHeader/></w:trPr><w:tc><w:p>"
        + shaded_run("KOPFBELEG", "FEF08A", size)
        + "</w:p></w:tc></w:tr><w:tr><w:tc><w:p>"
        + shaded_run("ZELLBELEG", "E5E7EB", size)
        + "</w:p></w:tc></w:tr></w:tbl>"
    )
