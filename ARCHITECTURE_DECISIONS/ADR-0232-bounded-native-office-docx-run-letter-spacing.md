# ADR-0232 Bounded native Office DOCX letter spacing

## Status

Accepted for the synthetic development preview.

## Decision

- Admit one direct `w:rPr/w:spacing` empty leaf with exactly one value attribute. Preserve absence in the prior
  shape; canonical `letter_spacing: normal` preserves explicit zero separately and sets a native normal override.
  The additive native normal enum, UI label and CSS reset inherited spacing, including the heading defaults.
- Map nonzero canonical twip literals exactly to existing native relative spacing only with a directly validated
  10- or 20-point size. At 10 pt, -4/16 twips map to tight/wide; at 20 pt, -8/32 twips map to tight/wide.
  Existing CSS uses -0.02em/+0.08em. No rounding or inherited size inference is introduced.
- Refuse other values, missing/unsupported size bases, malformed/duplicate/misplaced markers and spacing combined
  with explicit kerning, horizontal scaling or fit-text controls. Keep extracted text available for unsupported runs.
- The API independently validates the native enum and requires a validated 10/20-point basis for nonzero values.
  Combine with existing character marks through the shared heading/list/cell/internal-link/page-break conversion.
- Native font-size edits retain native relative-spacing behavior. Absolute-spacing editing, style inheritance,
  complete Word glyph metrics and DOCX round-trip fidelity remain separate scope.
- Reuse source authorization, exact provenance, classification and confirmed save. Start with an unmocked stored
  source. Verify real desktop/mobile print CSS and independently measure advances of equal monospaced glyph rows
  for tight/normal/wide at both admitted sizes, allowing bounded browser subpixel quantization.
  Retain the initial source version v1; v2 adds the explicit-zero heading and binds final acceptance to its own hash.

Microsoft defines [character spacing](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing.spacing)
as a signed adjustment in twentieths of a point after each character. This profile admits only exact native mappings.
