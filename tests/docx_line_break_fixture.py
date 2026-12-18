"""Stored synthetic DOCX with bounded text-wrapping line breaks."""

from docx_list_fixture import item, list_docx
from docx_paragraph_alignment_fixture import paragraph

SOURCE_ID = "work-e2e-stored-docx-line-breaks"
SOURCE_VERSION = "stored-docx-line-breaks-v1"
SOURCE_TITLE = "Synthetische gespeicherte DOCX-Quelle mit Zeilenumbruechen"


def broken_run(content: str, properties: str = "") -> str:
    return f"<w:r><w:rPr>{properties}</w:rPr>{content}</w:r>"


def line_break_docx() -> bytes:
    size = '<w:sz w:val="24"/>'
    listed = item("LISTENSTART", 0).replace(
        "<w:r><w:t>LISTENSTART</w:t></w:r>",
        broken_run("<w:t>LISTENSTART</w:t><w:br/><w:t>LISTENFOLGE</w:t>", size),
    )
    return list_docx(
        body=paragraph(
            broken_run("<w:t>ZEILENKOPF</w:t><w:br/><w:t>KOPFFOLGE</w:t>", '<w:sz w:val="32"/>'),
            other_properties='<w:pStyle w:val="Heading1"/>',
        )
        + paragraph(
            broken_run(
                "<w:t>ERSTEZEILE</w:t><w:br/><w:t>ZWEITEZEILE</w:t>"
                '<w:br w:type="textWrapping" w:clear="none"/><w:t>DRITTEZEILE</w:t>'
                "<w:cr/><w:t>VIERTEZEILE</w:t>",
                size,
            )
        )
        + paragraph(broken_run("<w:br/><w:t>RANDBELEG</w:t><w:br/><w:br/><w:t>RANDFOLGE</w:t><w:br/>", size))
        + paragraph(
            broken_run("<w:t>MISCHSTART</w:t><w:cr/><w:t>MISCHFOLGE</w:t>", size + '<w:b/><w:color w:val="1D4ED8"/>')
        )
        + listed
        + "<w:tbl><w:tr><w:trPr><w:tblHeader/></w:trPr><w:tc><w:p>"
        + broken_run("<w:t>KOPFSTART</w:t><w:br/><w:t>KOPFENDE</w:t>", size)
        + "</w:p></w:tc></w:tr><w:tr><w:tc><w:p>"
        + broken_run("<w:t>ZELLSTART</w:t><w:cr/><w:t>ZELLENDE</w:t>", size)
        + "</w:p></w:tc></w:tr></w:tbl>"
    )
