from __future__ import annotations

import pytest

from docx_line_break_fixture import broken_run, line_break_docx
from docx_list_fixture import item, list_docx
from docx_paragraph_alignment_fixture import literal, paragraph
from suite.platform.office_import_preview import OfficeImportPreviewInvalid, _run_content
from suite.rag.parser_worker import hash_document_blocks
from test_office_docx_table_spans import _artifact, _preview
from work_e2e_docx import synthetic_docx


@pytest.mark.parametrize(
    "marker",
    [
        "<w:br/>",
        '<w:br w:type="textWrapping"/>',
        '<w:br w:clear="none"/>',
        '<w:br w:type="textWrapping" w:clear="none"/>',
        "<w:cr/>",
    ],
)
def test_line_break_is_a_native_inline_node_with_unchanged_evidence(marker: str) -> None:
    source = synthetic_docx(body=paragraph(broken_run("<w:t>Vorher</w:t>" + marker + "<w:t>Nachher</w:t>", "<w:b/>")))
    artifact = _artifact(source)
    assert artifact.text == "Vorher\nNachher"
    assert artifact.document_blocks[0]["runs"] == [{"text": "Vorher\nNachher", "marks": ["bold"]}]
    assert artifact.document_blocks_hash == hash_document_blocks(artifact.document_blocks)
    assert _preview(source)["content"][0]["content"] == [
        {"type": "text", "text": "Vorher", "marks": [{"type": "bold"}]},
        {"type": "hardBreak"},
        {"type": "text", "text": "Nachher", "marks": [{"type": "bold"}]},
    ]


def test_leading_repeated_and_trailing_breaks_remain_inside_one_paragraph() -> None:
    source = synthetic_docx(body=paragraph(broken_run("<w:br/><w:t>Text</w:t><w:cr/><w:br/>")))
    assert _preview(source)["content"] == [
        {
            "type": "paragraph",
            "attrs": {},
            "content": [
                {"type": "hardBreak"},
                {"type": "text", "text": "Text"},
                {"type": "hardBreak"},
                {"type": "hardBreak"},
            ],
        }
    ]


def test_shared_conversion_preserves_heading_list_cell_and_mixed_styles() -> None:
    nodes = _preview(line_break_docx())["content"]
    assert nodes[0]["type"] == "heading"
    assert nodes[0]["content"][1] == {"type": "hardBreak"}
    mixed = nodes[3]["content"]
    assert mixed[1] == {"type": "hardBreak"}
    assert (
        mixed[0]["marks"]
        == mixed[2]["marks"]
        == [
            {"type": "bold"},
            {"type": "textStyle", "attrs": {"fontSize": 12, "textColor": "blue"}},
        ]
    )
    assert nodes[4]["content"][0]["content"][0]["content"][1] == {"type": "hardBreak"}
    for row in nodes[5]["content"]:
        assert row["content"][0]["content"][0]["content"][1] == {"type": "hardBreak"}


def test_line_and_page_breaks_remain_distinct() -> None:
    source = synthetic_docx(
        body=paragraph(
            broken_run(
                '<w:t>Eins</w:t><w:br/><w:t>Zwei</w:t><w:br w:type="page"/><w:t>Drei</w:t><w:cr/><w:t>Vier</w:t>'
            )
        )
    )
    before, page, after = _preview(source)["content"]
    assert page == {"type": "pageBreak"}
    assert before["content"][1] == after["content"][1] == {"type": "hardBreak"}


@pytest.mark.parametrize(
    "marker",
    [
        '<w:br w:type="column"/>',
        '<w:br w:type="unknown"/>',
        '<w:br w:type=""/>',
        *[f'<w:br w:clear="{value}"/>' for value in ("left", "right", "all", "NONE", "")],
        '<w:br type="textWrapping"/>',
        '<w:br other="1"/>',
        "<w:br><w:t>Nested</w:t></w:br>",
        "<w:br>Ignored</w:br>",
        '<w:cr w:type="textWrapping"/>',
        '<w:cr other="1"/>',
        "<w:cr><w:t>Nested</w:t></w:cr>",
        "<w:cr>Ignored</w:cr>",
        "<w:rPr><w:br/></w:rPr>",
        "<w:rPr><w:cr/></w:rPr>",
    ],
)
def test_unsupported_breaks_retain_text_but_refuse_preview(marker: str) -> None:
    source = synthetic_docx(body=paragraph(broken_run("<w:t>Vorher</w:t>" + marker + "<w:t>Nachher</w:t>")))
    artifact = _artifact(source)
    assert "Vorher" in artifact.text and "Nachher" in artifact.text
    assert artifact.document_blocks[0] == {"kind": "unsupported_line_break"}
    with pytest.raises(OfficeImportPreviewInvalid):
        _preview(source)


@pytest.mark.parametrize("marker", ["<w:br/>", "<w:cr/>"])
def test_misplaced_or_empty_paragraph_markers_cannot_disappear(marker: str) -> None:
    source = synthetic_docx(body=paragraph(marker) + paragraph(literal("Text")))
    assert _artifact(source).document_blocks[0] == {"kind": "unsupported_line_break"}
    with pytest.raises(OfficeImportPreviewInvalid):
        _preview(source)


def test_cell_paragraph_separator_and_literal_run_lf_have_native_break_semantics() -> None:
    source = synthetic_docx(
        body="<w:tbl><w:tr><w:tc>" + paragraph(literal("Eins")) + paragraph(literal("Zwei")) + "</w:tc></w:tr></w:tbl>"
    )
    assert _preview(source)["content"][0]["content"][0]["content"][0]["content"][0]["content"][1] == {
        "type": "hardBreak"
    }
    content, text = _run_content([{"text": "Eins\nZwei", "marks": []}])
    assert text == "Eins\nZwei"
    assert content[1] == {"type": "hardBreak"}


def test_expanded_inline_node_bound_is_enforced_before_native_validation() -> None:
    content, text = _run_content([{"text": "\n" * 4_000, "marks": []}])
    assert len(content) == 4_000 and text == "\n" * 4_000
    for runs in (
        [{"text": "\n" * 4_001, "marks": []}],
        [{"text": "a\n" * 2_001, "marks": []}],
        [{"text": "a\n" * 2_000, "marks": []}, {"text": "Ende", "marks": []}],
    ):
        with pytest.raises(OfficeImportPreviewInvalid, match="inline structure is invalid"):
            _run_content(runs)


def test_plain_run_payload_and_hash_are_unchanged() -> None:
    source = list_docx(body=item("Unveraendert", 0))
    assert _artifact(source).document_blocks[0]["list"]["items"][0]["runs"] == [{"text": "Unveraendert", "marks": []}]
    assert _preview(source)["content"][0]["content"][0]["content"][0]["content"] == [
        {"type": "text", "text": "Unveraendert"}
    ]
