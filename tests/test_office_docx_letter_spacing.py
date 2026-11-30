from __future__ import annotations

from dataclasses import replace

import pytest

from docx_letter_spacing_fixture import letter_spacing_docx, spaced_run
from docx_list_fixture import item, list_docx
from docx_navigation_fixture import TARGET_END, TARGET_START
from docx_paragraph_alignment_fixture import literal, paragraph
from suite.ai_control_plane.audit import InMemoryAuditLogger
from suite.platform.office_import_preview import OfficeImportPreviewInvalid, OfficeImportPreviewService
from suite.rag.parser_worker import ParsedTextArtifact, ParserWorkerRequest, hash_document_blocks
from suite.rag.rich_document_parser import RichDocumentParserWorker
from suite.storage.source_objects import InMemorySourceObjectRepository
from test_office_docx_table_spans import _artifact, _preview
from test_office_import_preview import command, source_record, user
from work_e2e_docx import synthetic_docx

MAPPINGS = [(10, "-4", "tight"), (10, "16", "wide"), (20, "-8", "tight"), (20, "32", "wide")]


@pytest.mark.parametrize(("size", "twips", "native"), MAPPINGS)
def test_nonzero_spacing_maps_exactly_with_a_direct_size(size: int, twips: str, native: str) -> None:
    source = synthetic_docx(body=paragraph(spaced_run("Mixed Text", twips, size)))
    artifact = _artifact(source)
    assert artifact.text == "Mixed Text"
    run = artifact.document_blocks[0]["runs"][0]
    assert run["font_size"] == size
    assert run["letter_spacing"] == native
    assert artifact.document_blocks_hash == hash_document_blocks(artifact.document_blocks)
    assert _preview(source)["content"][0]["content"][0]["marks"] == [
        {"type": "textStyle", "attrs": {"fontSize": size, "letterSpacing": native}},
    ]


@pytest.mark.parametrize("size", [None, 10, 12, 20])
def test_explicit_zero_does_not_require_a_nonzero_size_basis(size: int | None) -> None:
    properties = "" if size is None else f'<w:sz w:val="{size * 2}"/>'
    source = synthetic_docx(
        body=paragraph(
            f'<w:r><w:rPr><w:spacing w:val="0"/>{properties}</w:rPr><w:t>Text</w:t></w:r>',
        )
    )
    assert _artifact(source).document_blocks[0]["runs"][0]["letter_spacing"] == "normal"
    marks = _preview(source)["content"][0]["content"][0]["marks"]
    assert marks[0]["attrs"]["letterSpacing"] == "normal"


def test_absence_and_zero_keep_distinct_evidence_and_equal_native_text() -> None:
    run = spaced_run("Text", "0")
    disabled = synthetic_docx(body=paragraph(run))
    plain = synthetic_docx(body=paragraph(run.replace('<w:spacing w:val="0"/>', "")))
    assert _artifact(plain).document_blocks[0]["runs"] == [{"text": "Text", "marks": [], "font_size": 10}]
    assert _artifact(plain).text_hash == _artifact(disabled).text_hash
    assert _artifact(plain).document_blocks_hash != _artifact(disabled).document_blocks_hash
    assert _preview(plain)["content"][0]["content"][0]["marks"] == [{"type": "textStyle", "attrs": {"fontSize": 10}}]
    assert _preview(disabled)["content"][0]["content"][0]["marks"] == [
        {"type": "textStyle", "attrs": {"fontSize": 10, "letterSpacing": "normal"}}
    ]


def test_zero_heading_has_an_explicit_native_override() -> None:
    source = synthetic_docx(
        body=paragraph(spaced_run("Kopf", "0", 16), other_properties='<w:pStyle w:val="Heading1"/>')
    )
    heading = _preview(source)["content"][0]
    assert heading["type"] == "heading"
    assert heading["content"][0]["marks"] == [
        {"type": "textStyle", "attrs": {"fontSize": 16, "letterSpacing": "normal"}}
    ]


def test_spacing_combines_with_existing_character_marks_and_header_cells() -> None:
    nodes = _preview(letter_spacing_docx())["content"]
    assert nodes[7]["content"][0]["marks"] == [
        {
            "type": "textStyle",
            "attrs": {
                "fontFamily": "mono",
                "fontSize": 10,
                "textColor": "blue",
                "verticalPosition": "superscript",
                "textCase": "uppercase",
                "highlightColor": "cyan",
                "letterSpacing": "wide",
            },
        }
    ]
    header = nodes[8]["content"][0]["content"][0]
    assert header["type"] == "tableHeader"
    assert header["content"][0]["content"][0]["marks"][0]["attrs"]["letterSpacing"] == "wide"


@pytest.mark.parametrize(("size", "twips", "native"), MAPPINGS)
def test_shared_conversion_covers_headings_lists_links_and_page_breaks(size: int, twips: str, native: str) -> None:
    run = spaced_run("Listenbeleg", twips, size)
    expected = [{"type": "textStyle", "attrs": {"fontSize": size, "letterSpacing": native}}]
    heading = _preview(synthetic_docx(body=paragraph(run, other_properties='<w:pStyle w:val="Heading1"/>')))["content"][
        0
    ]
    assert heading["type"] == "heading"
    assert heading["content"][0]["marks"] == expected
    listed = list_docx(body=item("Listenbeleg", 0).replace("<w:r><w:t>Listenbeleg</w:t></w:r>", run))
    assert _preview(listed)["content"][0]["content"][0]["content"][0]["content"][0]["marks"] == expected
    linked = synthetic_docx(
        body=paragraph(TARGET_START + literal("Ziel") + TARGET_END)
        + paragraph('<w:hyperlink w:anchor="Section_Target">' + run + "</w:hyperlink>")
    )
    marks = _preview(linked)["content"][1]["content"][0]["marks"]
    assert marks[0] == expected[0]
    assert marks[1]["type"] == "crossReference"
    split = synthetic_docx(body=paragraph(run.replace("</w:r>", '<w:br w:type="page"/><w:t>Nachher</w:t></w:r>')))
    before, page, after = _preview(split)["content"]
    assert page == {"type": "pageBreak"}
    assert before["content"][0]["marks"] == after["content"][0]["marks"] == expected


@pytest.mark.parametrize("size", [None, 8, 12, 14, 48])
@pytest.mark.parametrize("twips", ["-4", "16"])
def test_nonzero_spacing_refuses_missing_or_inexact_size_basis(size: int | None, twips: str) -> None:
    properties = "" if size is None else f'<w:sz w:val="{size * 2}"/>'
    source = synthetic_docx(
        body=paragraph(
            f'<w:r><w:rPr><w:spacing w:val="{twips}"/>{properties}</w:rPr><w:t>Text</w:t></w:r>',
        )
    )
    assert _artifact(source).text == "Text"
    assert _artifact(source).document_blocks[0]["runs"][0]["unsupported_letter_spacing"] is True
    with pytest.raises(OfficeImportPreviewInvalid, match="inline run is invalid"):
        _preview(source)


@pytest.mark.parametrize(
    "properties",
    [
        *[
            f'<w:spacing w:val="{value}"/>'
            for value in ("", "04", "-04", "+16", "016", "-0", "4", "8", "-8", "32", "0.8pt", "1.5", "true", " 16")
        ],
        "<w:spacing/>",
        '<w:spacing val="16"/>',
        '<w:spacing w:val="16" other="1"/>',
        '<w:spacing w:val="16"><w:caps/></w:spacing>',
        '<w:spacing w:val="16">text</w:spacing>',
        '<w:spacing w:val="16"/><w:spacing w:val="16"/>',
        '<w:spacing w:val="16"/></w:rPr><w:rPr>',
        '</w:rPr><w:spacing w:val="16"/><w:rPr>',
        '<w:spacing w:val="999999999999999999999"/>',
    ],
)
def test_malformed_or_unsupported_spacing_preserves_text_and_refuses_preview(properties: str) -> None:
    source = synthetic_docx(
        body=paragraph(
            f'<w:r><w:rPr><w:sz w:val="20"/>{properties}</w:rPr><w:t>Text</w:t></w:r>',
        )
    )
    assert _artifact(source).text == "Text"
    assert _artifact(source).document_blocks[0]["runs"][0]["unsupported_letter_spacing"] is True
    with pytest.raises(OfficeImportPreviewInvalid, match="inline run is invalid"):
        _preview(source)


@pytest.mark.parametrize("tag", ["kern", "w", "fitText"])
@pytest.mark.parametrize("twips", ["0", "16"])
def test_spacing_refuses_explicit_kerning_scaling_or_fit_text(tag: str, twips: str) -> None:
    source = synthetic_docx(body=paragraph(spaced_run("Text", twips, properties=f'<w:{tag} w:val="20"/>')))
    assert _artifact(source).text == "Text"
    assert _artifact(source).document_blocks[0]["runs"][0]["unsupported_letter_spacing"] is True
    with pytest.raises(OfficeImportPreviewInvalid, match="inline run is invalid"):
        _preview(source)


@pytest.mark.parametrize("value", [True, 12, None, [], {}, "16", "NORMAL", "wide;color:red", ""])
def test_api_rejects_forged_spacing_even_with_matching_structure_hash(value: object) -> None:
    source = synthetic_docx(body=paragraph(spaced_run("Text", "16")))

    def parser(request: ParserWorkerRequest) -> ParsedTextArtifact:
        artifact = RichDocumentParserWorker().parse(request)
        artifact.document_blocks[0]["runs"][0]["letter_spacing"] = value
        return replace(artifact, document_blocks_hash=hash_document_blocks(artifact.document_blocks))

    service = OfficeImportPreviewService(
        source_repository=InMemorySourceObjectRepository((source_record(source),)),
        audit=InMemoryAuditLogger(),
        parser_dispatch=parser,
    )
    with pytest.raises(OfficeImportPreviewInvalid, match="parser letter spacing is invalid"):
        service.preview(user_context=user(), command=command())


@pytest.mark.parametrize("run", [spaced_run("Text", "12"), spaced_run("Text", "16", properties='<w:w w:val="100"/>')])
def test_link_spacing_uses_the_shared_semantic_validation(run: str) -> None:
    source = synthetic_docx(
        body=paragraph(TARGET_START + literal("Ziel") + TARGET_END)
        + paragraph('<w:hyperlink w:anchor="Section_Target">' + run + "</w:hyperlink>")
    )
    assert _artifact(source).text == "Ziel\nText"
    with pytest.raises(OfficeImportPreviewInvalid, match="inline run is invalid"):
        _preview(source)


@pytest.mark.parametrize("size", [None, 12, 24])
def test_api_independently_requires_a_representable_font_basis(size: int | None) -> None:
    source = synthetic_docx(body=paragraph(spaced_run("Text", "16")))

    def parser(request: ParserWorkerRequest) -> ParsedTextArtifact:
        artifact = RichDocumentParserWorker().parse(request)
        run = artifact.document_blocks[0]["runs"][0]
        if size is None:
            run.pop("font_size")
        else:
            run["font_size"] = size
        return replace(artifact, document_blocks_hash=hash_document_blocks(artifact.document_blocks))

    service = OfficeImportPreviewService(
        source_repository=InMemorySourceObjectRepository((source_record(source),)),
        audit=InMemoryAuditLogger(),
        parser_dispatch=parser,
    )
    with pytest.raises(OfficeImportPreviewInvalid, match="requires an admitted font size"):
        service.preview(user_context=user(), command=command())
