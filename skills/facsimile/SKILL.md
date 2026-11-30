---
name: facsimile
description: 'Turn scanned old magazines, journals, or book pages into faithful reproductions:
  print-ready KDP facsimile editions or vector CSS re-typesetting with selectable
  text. Use for period-print scans, re-typesetting, or facsimile reproduction.'
---

# Facsimile

Two routes for the same raw material — a scan of period print. Pick by output.

## Whole issue → print-ready paperback

**Read:** `../facsimile-edition/SKILL.md`

Scanned magazine or journal issue → render and assemble a KDP-ready paperback facsimile.

## Single page → vector CSS re-typesetting

**Read:** `../css-facsimile/SKILL.md`

Re-typeset a scanned page as a pure-vector CSS facsimile — real selectable text, period-accurate layout, no raster image of the page.

## Choosing

- Output is a printed book → `facsimile-edition`.
- Output is a web page, or the text must be selectable/searchable → `css-facsimile`.
- Doing a whole issue but want the text real rather than scanned → run `css-facsimile` per page, then assemble with `facsimile-edition`.

## Related

- `migne-ocr` — scholar-grade diplomatic OCR for two-column 1800s scans (polytonic Greek, Latin apparatus).
- `design-to-book` — the CSS → Paged.js interior pipeline for ordinary manuscripts.
