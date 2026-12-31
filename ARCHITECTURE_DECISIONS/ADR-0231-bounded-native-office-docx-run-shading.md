# ADR-0231 Bounded native Office DOCX run shading

## Status

Accepted for the synthetic development preview.

## Decision

- Admit one direct `w:rPr/w:shd` leaf with explicit `w:val="clear"` and a fill exactly matching the six existing
  native highlight RGB values. Canonicalize hex case. Optional pattern color must be `auto`; no nearest-color mapping.
- Admit an otherwise empty `w:shd w:val="nil"` as explicit disabling. Canonical `shading_color: none` stays
  distinct from absence and omits the native highlight attribute. Preserve original Unicode text.
- Refuse duplicate, misplaced, non-leaf or malformed markers, unsupported fills, automatic colors, theme attributes,
  patterns and any direct `w:highlight` declaration, including one without shading. This avoids unresolved highlight
  precedence and color approximation. Plain extraction remains available; the Office preview refuses unsupported runs.
- Validate native color names independently in the API and merge admitted shading into the existing text-style mark.
  Reuse shared conversion for headings, lists, cells, admitted links and supported inline page-break segments.
- Use existing native highlight rendering and print-color controls. Paragraph/cell shading, style inheritance,
  Word highlight-enum admission and exact Word geometry remain separate scope.
- Reuse source authorization, exact provenance, classification and confirmed save. Begin with an unmocked stored-source
  browser proof; verify all six backgrounds, explicit disabling, mixed styles, reopening and actual desktop/mobile print.

Microsoft describes [run shading](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.shading)
as background plus optional pattern, with [clear/nil pattern values](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.shadingpatternvalues).
[Word highlighting](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.highlight)
is a separate property and is not mapped by this profile.
