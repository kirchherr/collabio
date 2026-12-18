"""Stored DOCX with exactly representable direct character spacing."""

from docx_paragraph_alignment_fixture import literal, paragraph
from work_e2e_docx import synthetic_docx

SOURCE_ID = "work-e2e-stored-docx-letter-spacing"
SOURCE_VERSION = "stored-docx-letter-spacing-v2"
SOURCE_TITLE = "Synthetische gespeicherte DOCX-Quelle mit Zeichenabstaenden"
ROWS = (
    ("ENG10", 10, "-4"),
    ("NORMAL10", 10, "0"),
    ("WEIT10", 10, "16"),
    ("ENG20", 20, "-8"),
    ("NORMAL20", 20, "0"),
    ("WEIT20", 20, "32"),
)


def spaced_run(text: str, value: str, size: int = 10, properties: str = "") -> str:
    return (
        f'<w:r><w:rPr><w:spacing w:val="{value}"/><w:sz w:val="{size * 2}"/>{properties}</w:rPr><w:t>{text}</w:t></w:r>'
    )


def letter_spacing_docx() -> bytes:
    mono = '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>'
    comparisons = "".join(
        paragraph(
            literal(label + " ").replace("<w:t>", '<w:t xml:space="preserve">')
            + spaced_run("MMMMMMMMMM", value, size, mono)
        )
        for label, size, value in ROWS
    )
    return synthetic_docx(
        body=paragraph(spaced_run("ZEICHENABSTAENDE", "0", 16), other_properties='<w:pStyle w:val="Heading1"/>')
        + comparisons
        + paragraph(
            spaced_run(
                "MISCHBELEG",
                "16",
                10,
                mono + '<w:color w:val="1D4ED8"/>'
                '<w:vertAlign w:val="superscript"/><w:caps/><w:shd w:val="clear" w:fill="BAE6FD"/>',
            )
        )
        + "<w:tbl><w:tr><w:trPr><w:tblHeader/></w:trPr><w:tc><w:p>"
        + spaced_run("KOPFBELEG", "32", 20, mono)
        + "</w:p></w:tc></w:tr><w:tr><w:tc><w:p>"
        + spaced_run("ZELLBELEG", "-4", 10, mono)
        + "</w:p></w:tc></w:tr></w:tbl>"
    )
