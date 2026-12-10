from __future__ import annotations

from dataclasses import replace

import pytest

from docx_list_fixture import item, list_docx
from docx_navigation_fixture import TARGET_END, TARGET_START
from docx_paragraph_alignment_fixture import literal, paragraph
from docx_run_shading_fixture import PALETTE, run_shading_docx, shaded_run
from suite.ai_control_plane.audit import InMemoryAuditLogger
from suite.platform.office_import_preview import OfficeImportPreviewInvalid, OfficeImportPreviewService
from suite.rag.parser_worker import ParsedTextArtifact, ParserWorkerRequest, hash_document_blocks
from suite.rag.rich_document_parser import RichDocumentParserWorker
from suite.storage.source_objects import InMemorySourceObjectRepository
from test_office_docx_table_spans import _artifact, _preview
from test_office_import_preview import command, source_record, user
from work_e2e_docx import synthetic_docx


@pytest.mark.parametrize(("fill", "color", "label"), PALETTE)
@pytest.mark.parametrize("lowercase", [False, True])
@pytest.mark.parametrize("pattern_color", ["", ' w:color="auto"'])
def test_exact_palette_shading_is_canonical_and_preserves_text(
    fill: str,
    color: str,
    label: str,
    lowercase: bool,
    pattern_color: str,
) -> None:
    raw_fill = fill.lower() if lowercase else fill
    marker = f'<w:shd w:val="clear" w:fill="{raw_fill}"{pattern_color}/>'
    source = synthetic_docx(body=paragraph(f"<w:r><w:rPr>{marker}</w:rPr><w:t>{label}</w:t></w:r>"))
    artifact = _artifact(source)
    assert artifact.text == label
    assert artifact.document_blocks[0]["runs"][0]["shading_color"] == color
    assert artifact.document_blocks_hash == hash_document_blocks(artifact.document_blocks)
    assert _preview(source)["content"][0]["content"][0] == {
        "type": "text",
        "text": label,
        "marks": [{"type": "textStyle", "attrs": {"highlightColor": color}}],
    }


def test_explicit_nil_is_distinct_from_absence_and_keeps_native_text_unshaded() -> None:
    plain = synthetic_docx(body=paragraph(literal("Text")))
    disabled = synthetic_docx(body=paragraph(shaded_run("Text", None)))
    assert _artifact(plain).document_blocks[0]["runs"] == [{"text": "Text", "marks": []}]
    assert _artifact(disabled).document_blocks[0]["runs"][0]["shading_color"] == "none"
    assert _artifact(plain).text_hash == _artifact(disabled).text_hash
    assert _artifact(plain).document_blocks_hash != _artifact(disabled).document_blocks_hash
    assert _preview(plain)["content"] == _preview(disabled)["content"]
    assert _preview(disabled)["content"][0]["content"][0] == {"type": "text", "text": "Text"}


def test_shading_composes_with_marks_character_styles_and_header_cells() -> None:
    nodes = _preview(run_shading_docx())["content"]
    assert nodes[1]["content"][0]["marks"] == [
        {"type": "bold"},
        {"type": "textStyle", "attrs": {"fontSize": 12, "highlightColor": "yellow"}},
    ]
    assert nodes[7]["content"][0]["marks"] == [{"type": "textStyle", "attrs": {"fontSize": 12}}]
    assert nodes[8]["content"][0]["marks"] == [
        {
            "type": "textStyle",
            "attrs": {
                "fontFamily": "mono",
                "fontSize": 14,
                "textColor": "blue",
                "verticalPosition": "superscript",
                "textCase": "uppercase",
                "highlightColor": "cyan",
            },
        }
    ]
    header = nodes[9]["content"][0]["content"][0]
    assert header["type"] == "tableHeader"
    assert header["content"][0]["content"][0]["marks"][0]["attrs"]["highlightColor"] == "yellow"


@pytest.mark.parametrize(("fill", "color", "label"), PALETTE)
def test_shared_conversion_covers_headings_lists_links_and_page_breaks(fill: str, color: str, label: str) -> None:
    run = shaded_run(label, fill)
    expected = [{"type": "textStyle", "attrs": {"highlightColor": color}}]
    heading = _preview(synthetic_docx(body=paragraph(run, other_properties='<w:pStyle w:val="Heading1"/>')))["content"][
        0
    ]
    assert heading["type"] == "heading"
    assert heading["content"][0]["marks"] == expected
    listed = list_docx(body=item(label, 0).replace(f"<w:r><w:t>{label}</w:t></w:r>", run))
    assert _preview(listed)["content"][0]["content"][0]["content"][0]["content"][0]["marks"] == expected
    linked_run = run.replace('w:val="clear"', 'w:val="clear" w:color="auto"')
    linked = synthetic_docx(
        body=paragraph(TARGET_START + literal("Ziel") + TARGET_END)
        + paragraph('<w:hyperlink w:anchor="Section_Target">' + linked_run + "</w:hyperlink>")
    )
    marks = _preview(linked)["content"][1]["content"][0]["marks"]
    assert marks[0] == expected[0]
    assert marks[1]["type"] == "crossReference"
    split = synthetic_docx(body=paragraph(run.replace("</w:r>", '<w:br w:type="page"/><w:t>Nachher</w:t></w:r>')))
    before, page, after = _preview(split)["content"]
    assert page == {"type": "pageBreak"}
    assert before["content"][0]["marks"] == after["content"][0]["marks"] == expected


@pytest.mark.parametrize(
    "properties",
    [
        '<w:shd w:fill="FEF08A"/>',
        '<w:shd w:val="clear"/>',
        '<w:shd w:val="clear" w:fill="auto"/>',
        '<w:shd w:val="clear" w:fill="FFFF00"/>',
        '<w:shd w:val="clear" w:fill="FEF08AFF"/>',
        '<w:shd w:val="clear" w:fill="fef08g"/>',
        '<w:shd w:val="clear" w:fill=" FEF08A"/>',
        '<w:shd w:val="clear" w:fill="FEF08A" w:themeFill="accent1"/>',
        '<w:shd w:val="clear" w:fill="FEF08A" w:themeColor="accent1"/>',
        '<w:shd w:val="clear" w:fill="FEF08A" w:color="000000"/>',
        '<w:shd w:val="pct20" w:fill="FEF08A"/>',
        '<w:shd w:val="solid" w:fill="FEF08A"/>',
        '<w:shd w:val="nil" w:fill="FEF08A"/>',
        '<w:shd w:val="nil" w:color="auto"/>',
        '<w:shd w:val="nil"/><w:shd w:val="nil"/>',
        '<w:shd w:val="nil"/></w:rPr><w:rPr>',
        '</w:rPr><w:shd w:val="nil"/><w:rPr>',
        '<w:shd w:val="nil"><w:caps/></w:shd>',
        '<w:shd w:val="nil">text</w:shd>',
        '<w:shd w:val="nil" other="1"/>',
        '<w:highlight w:val="yellow"/>',
        '<w:highlight w:val="none"/>',
        '<w:shd w:val="clear" w:fill="FEF08A"/><w:highlight w:val="yellow"/>',
        '</w:rPr><w:highlight w:val="yellow"/><w:rPr>',
    ],
)
def test_unsupported_run_shading_preserves_extraction_and_refuses_preview(properties: str) -> None:
    source = synthetic_docx(body=paragraph(f"<w:r><w:rPr>{properties}</w:rPr><w:t>Lesbarer Text</w:t></w:r>"))
    artifact = _artifact(source)
    assert artifact.text == "Lesbarer Text"
    assert artifact.document_blocks[0]["runs"][0]["unsupported_run_shading"] is True
    with pytest.raises(OfficeImportPreviewInvalid, match="inline run is invalid"):
        _preview(source)


@pytest.mark.parametrize("marker", ['<w:shd w:val="pct20" w:fill="FEF08A"/>', '<w:highlight w:val="yellow"/>'])
def test_link_shading_uses_shared_semantic_validation(marker: str) -> None:
    run = f"<w:r><w:rPr>{marker}</w:rPr><w:t>Sprung</w:t></w:r>"
    source = synthetic_docx(
        body=paragraph(TARGET_START + literal("Ziel") + TARGET_END)
        + paragraph('<w:hyperlink w:anchor="Section_Target">' + run + "</w:hyperlink>")
    )
    assert _artifact(source).text == "Ziel\nSprung"
    with pytest.raises(OfficeImportPreviewInvalid, match="inline run is invalid"):
        _preview(source)


@pytest.mark.parametrize("value", [True, 12, None, [], {}, "FEF08A", "NONE", "yellow;color:red", ""])
def test_api_rejects_forged_shading_even_with_matching_structure_hash(value: object) -> None:
    source = synthetic_docx(body=paragraph(shaded_run("Text", "FEF08A")))

    def parser(request: ParserWorkerRequest) -> ParsedTextArtifact:
        artifact = RichDocumentParserWorker().parse(request)
        artifact.document_blocks[0]["runs"][0]["shading_color"] = value
        return replace(artifact, document_blocks_hash=hash_document_blocks(artifact.document_blocks))

    service = OfficeImportPreviewService(
        source_repository=InMemorySourceObjectRepository((source_record(source),)),
        audit=InMemoryAuditLogger(),
        parser_dispatch=parser,
    )
    with pytest.raises(OfficeImportPreviewInvalid, match="parser shading color is invalid"):
        service.preview(user_context=user(), command=command())
