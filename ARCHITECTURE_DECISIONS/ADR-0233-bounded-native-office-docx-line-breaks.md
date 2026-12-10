# ADR-0233 Bounded native Office DOCX line breaks

## Status

Accepted for the synthetic development preview.

## Decision

- Convert canonical LF in structured DOCX runs to native `hardBreak` nodes within the same paragraph.
  Preserve leading, repeated and trailing breaks in nonempty admitted paragraphs. Keep exact surrounding text
  and validated marks; break nodes have no marks. Legacy string-only parser contracts remain unchanged.
- Admit empty direct `w:br` leaves with absent or `textWrapping` type and absent or `none` clear, and attribute-free
  empty direct `w:cr` leaves. Reject unsupported types, clearing, malformed and misplaced markers using a canonical
  unsupported block while retaining existing text extraction. Existing explicit page-break admission is unchanged.
- Reuse the existing canonical newline evidence and source hash. Literal LF in structured text runs and the
  existing separators between cell paragraphs receive the same native newline semantics. This does not infer
  new paragraphs or preserve otherwise discarded empty DOCX paragraphs.
- Bound expanded inline content to 4,000 nodes before native document validation. Independently validate marks,
  source text/structure consistency, document size, classification, exact provenance and confirmed save as before.
- Use shared conversion for headings, list items and table cells. Internal links containing control characters
  remain outside their existing admission. Column breaks, floating-object clearing, full pagination and DOCX
  round-trip fidelity remain separate scope.
- Start with an unmocked stored source. Verify native break nodes, authorization, provenance, confirmed save,
  readback, reopening and actual desktop/mobile print. Independently inspect label coordinates in both PDFs.

Microsoft documents [text-wrapping breaks](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.break)
and equivalent [carriage-return breaks](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.carriagereturn).
