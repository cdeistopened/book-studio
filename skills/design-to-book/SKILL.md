---
name: design-to-book
description: >-
  Produce a print-ready KDP interior PDF — either flowing prose via the CSS→Paged.js
  pipeline (the "InDesign substitute"), or a repeating-template workbook/journal/planner
  via a static per-page generator. Design is decoupled from content — rebuild is a
  script, zero AI tokens. Use when the user wants to format a manuscript, pamphlet,
  workbook, or journal for Amazon/KDP print, pick a trim size, hit a target page count,
  set book typography, lay out ruled writing lines, or render an interior PDF. Trigger
  phrases: "format as a book", "KDP interior", "print-ready PDF", "lay this out as a
  pamphlet/paperback", "workbook", "journal interior", "planner layout", "ruled lines",
  "InDesign skill", "design-to-book".
user-invocable: true
argument-hint: "[manuscript path or project]"
---

Turn a markdown manuscript into a print-ready paperback interior PDF. CSS holds the
**look**, a rethread script maps markdown → design-classed HTML, headless Chrome +
Paged.js paginate it. **Rebuilding is a deterministic script — 0 tokens per rebuild.**
Companions: `../kdp-cover-wrap/` (cover + spine), `../design-to-idml/` (native InDesign
deliverables from the same books).

## Three-layer decoupling (never collapse these)

```
manuscript.md          ← WORDS — edit freely, 0 tokens
  src/rethread.mjs      ← RULES — markdown patterns → HTML + CSS classes
  design/<book>.css     ← LOOK  — fonts, @page geometry, running heads, folios
  src/pdf.mjs           ← RENDER — Paged.js via playwright → out/book.pdf
```

## How this skill stays lean — two kinds of rules

**Mechanically checkable rules live in the GATE BATTERY** (`assets/gates/`), which runs on
every build — they fire by execution, not by being remembered. **Judgment rules live in
`references/`**, loaded per the trigger table below. The router you are reading holds only
the procedure, the variant router, and the silent traps no script can catch. When you learn
a new lesson: if a script can check it, extend a gate; else it goes in the matching
reference file. This router grows only when a new *domain* appears.

## Variant router — pick your lane FIRST

| The job is… | Go to |
|---|---|
| Flowing prose (default) | Procedure below |
| Workbook / journal / planner (repeating template, ruled lines) | `references/workbook-ruled-lines.md` — different build path entirely |
| A book of poems | `references/verse-and-poetry.md` FIRST — prose rules destroy verse |
| Public-domain reprint from Gutenberg/archive.org | `references/gutenberg-reissue.md` |
| Sourcing pages/plates from a scan | `references/scan-sourcing.md` BEFORE capturing anything |
| A Claude-Design bundle as input | `references/claude-design-bundle.md` |
| A Kindle/ebook edition | `references/ebook-pass.md` |

## Trigger table — load the domain file when its symptom appears

| Situation | Read |
|---|---|
| Book has tables (scored charts, ledgers, catalogs) | `references/tables.md` |
| Plates, diagrams, photos, illustration spreads, drop caps | `references/plates-and-images.md` |
| Text that should follow a drawing's outline line by line (a horn, antlers, a stem) | `references/tight-text-wrap.md` + `assets/tight-wrap/tight_wrap.py` |
| Front/back matter structure: ToC, epigraph/motto pages, copyright, recto/verso order | `references/front-matter-conventions.md` |
| Orphans, widows, spread balance, "riding high", copyfit | **`assets/paginator/` (optimal pagination engine — default for prose, adopted 2026-09-23) + its README**, then `references/pagination-pass.md` (Automatic pass = fallback repair loop `assets/auto-paginate.mjs`; `drop-audit.py`, `bottom-report.py`) + `references/spread-balancing.md` |
| **Changing an already-reviewed/shipped book** (comment rounds, proofs, parity) | `references/rework-pass.md` — non-negotiable |
| Setting type from scratch; measure/leading/margins reasoning | `references/typography-defaults.md` (worked example is Cormorant; body face comes from the locked house spec in `references/hard-won-rules.md`) |
| Trim, page-count math, spine | `references/kdp-print-sizes.md` |
| Any non-trivial layout job (accumulated case law) | `references/hard-won-rules.md` |

## Procedure

1. **Trim + interior.** `references/kdp-print-sizes.md`; confirm trim and B&W-vs-color with
   the user. Page target ≈ words ÷ words-per-page (+1 per opener).
2. **Scaffold the book directory** with the standard tree:
   `content/ design/ src/ vendor/ fonts/ assets/ out/ package.json`.
   (Clone an existing working book folder when starting a sibling edition so `@page` rules,
   fonts, and `rethread.mjs` stay consistent.)
3. **Place the manuscript** (run `manuscript-finisher` first if it hasn't had a finishing
   pass). When the live manuscript may still be edited, freeze an immutable dated snapshot,
   record its hash, and point both the renderer and every content gate at that same snapshot.
   A source change makes the interior and its cover provisional until they are rebuilt as a
   matched pair. Headings map to openers per `rethread.mjs`.
4. **Set the look** in `design/<book>.css`: trim `@page`, mirrored gutters, body face/size
   from the locked house spec, running heads, folios, ornaments. Three hard rules:
   - **Vendor the patched renderer** `assets/paged.polyfill.patched-0.4.3.js` into
     `<book>/vendor/` — stock Paged.js silently DELETES text at page turns under
     `text-wrap: pretty` (which you DO want on `p`; its absence is the cheapest cause of
     gappy justified lines).
   - **Self-host fonts as STATIC INSTANCES** in `fonts/`, never a CDN `<link>` and never a
     variable TTF. Two separate reasons: CDN unicode-range subsets omit ornament glyphs (the
     gate battery's `glyph-check.py` catches that), AND **Chrome cannot subset either a CDN
     font or a variable TTF into a proper CID font — it rasterises every glyph into Type 3
     charprocs**, the fragile path through a print RIP. Cut per-weight statics with fontTools
     `instancer` and `@font-face` those; `pdffonts` must show CID TrueType on every row.
     (2026-08-05: Guide Abrégé, The Strength Code and the Vision for You Journal had all
     shipped or staged builds that were 100% Type 3 — self-hosting alone had not been enough.)
   - **All reading text is black INK, not screen black.** Near-blacks (`#211f1c`, an
     `--ink-soft: #333` token) halftone into visible dots, and even pure `#000000` leaves
     Chrome as DeviceRGB `0 0 0 rg`, which KDP may print as four-colour black. So: CSS text
     is `#000`, and the build ends with `assets/print-finish.py`, which rewrites RGB black to
     DeviceGray `0 g` and stores gray images as 1-channel. `assets/gates/interior-audit.py`
     fails any PDF whose text is still RGB black. KDP rules, sources and the cover side:
     `references/kdp-print-quality.md`.
5. **Render a linked review PDF, then export a separate PRINT upload PDF.** Retain
   `out/book-review.pdf` for digital/review links. After any existing ink finishing, run:
   ```bash
   python3 <skill>/assets/print-export.py out/book-review.pdf out/book-PRINT.pdf \
       --report out/print-export.json
   ```
   Use Python 3.10+ (3.12 tested) in the project virtual environment described in
   `references/print-export.md`; activate it for the gate battery. The helper preserves vector text, flattens valid printable annotation appearances,
   and removes invisible links, destinations, forms, actions, and navigation metadata.
   It refuses nonprinting review comments, missing appearances, and unsupported layers
   rather than burning them in or silently losing marks. Every page must remain
   raster-identical at 144 dpi, with matching text, page count, and embedded fonts.
   This is interactive-markup cleanup, not full-page rasterization or native transparency
   flattening. See `references/print-export.md`. **KDP defaults to the PRINT file.**
6. **RUN THE GATE BATTERY — every build, no exceptions:**
   ```bash
   bash <skill>/assets/gates/run-gates.sh out/book-PRINT.pdf manuscript.md \
        --trim-w 432 --block-w 391 --chars '❦' --fonts 'fonts/*.ttf'
   ```
   (`--trim-w` is trim width and `--block-w` is the rightmost text-block edge in pt, not column width; `--chars` = every ornament the design
   sets as text; omit if none; `manuscript.md` may also be the built `content/*-body.html`.) It runs: GATE -1
   (refuses unless `vendor/paged.polyfill*.js` is byte-identical to the patched renderer), GATE 0 content-integrity,
   GATE 0b `text-integrity.py` (sentence-level; the gate that caught every page-turn drop in the 2026-09-25 audit) (the only gate that sees
   deleted text), the text-layer defect sweep, the bbox/trim geometry sweep, blank census +
   font-embedding/Type-3 check, and ornament-glyph coverage. Red = do not show the author.
   Verse marked in the manuscript is checked line by line. For a reprint, pass
   `--verse-source original.html` for each independent original, in publication order
   (see `references/verse-and-poetry.md`).
7. **Visual pass:** `pdftoppm -png -r 130 out/book.pdf out/pg` (options BEFORE the
   filename) and **Read PNGs from different page classes** — opener, mid-chapter spread,
   table page, front matter, back matter. Every shipped defect in the 2026-07-23
   post-mortem lived on an unsampled page class. Deeper: 4-up contact sheets to one Sonnet
   agent, "list visual defects per page number."
8. **Iterate** CSS → gates → visual until right. Cover → `kdp-cover-wrap`. Author review
   round → `annotation-playground`, then `references/rework-pass.md` governs every
   subsequent change.
9. **Upload-time gate:** upload the separate PRINT PDF. KDP's Print Previewer remains
   the final gate. If it still reports removed nonprinting objects, inspect the processed
   proof against the submitted file; do not infer either text loss or safety from the notice
   alone. Keep the linked review PDF outside the print-upload path.

## Taste rulings for trade interiors (Charlie, Ray Peat, Oct 2026)

- **Plain, standard trade type.** "Simple industry standard fonts" (20 Oct, after an over-designed pass "made it much worse"); "bad font… get rid of cheesy images" (24 Oct). No tinted box fills, no decorative full-bleed images.
- **No big blank areas.** "Don't leave big blank empty portions of a page… let the table of contents breathe… apply a little more compute to leveling off the bottoms. This is all part of a skill" (30 Oct). Level page bottoms and keep a box's header with its body; fixing blanks by shuffling boxes once left orphaned headers, so check every page image after the reflow.
- **Name builds by what they are.** Put the true page count in the output filename at render time and never rename by hand; a `…-370pp.pdf` that was really 348 pages went toward upload.

## Non-negotiable silent traps (no gate can catch these)

- **Inline the CSS** into `<style>` in `flow.html` (Paged.js refetch of `<link>` dies on
  `file://` → silent 1-page PDF) — **and rewrite asset URLs when you inline** (base URL
  moves; `url('fonts/…')` → `design/fonts/…`; symptom: fallback serif + two quiet 404s).
- **`window.PagedConfig` BEFORE the polyfill `<script>`, with `auto: true`** — else the
  `after` hook never fires and the render hangs to timeout with no error.
- **Never Chrome `--print-to-pdf --virtual-time-budget`** with Paged.js (truncates
  silently). Always playwright + `waitForFunction('window.__pagedDone === true')`.
- **Playwright path:** install `playwright-core` locally (`npm i playwright-core`) or import from your local Playwright install — never hardcode user-specific absolute paths in `src/`.
- **B&W interiors: page background stays white** (cream comes from the paper; printed cream
  halftones gray). Knock cream/alpha out of line art.
- Page count **even, ≥ 24**; spine text needs **≥ 79pp**.
- **Recompute the spine on EVERY repagination** — and per the book's ACTUAL paper stock
  from its locked spec (cream 0.0025 vs white 0.002252 in/page; assuming cream on a white
  book ships a wrong cover). Then rebuild the wrap via `kdp-cover-wrap`.
- **Covers:** the Chrome-print inset-box-shadow trap and its gradient fix live in
  `kdp-cover-wrap` — read it before touching any HTML-printed cover.

## Assets

- `assets/print-export.py` + `assets/gates/print-interactivity.py` — separate vector PRINT
  export and hard gate against remaining interactive objects; dependencies in
  `assets/print-export-requirements.txt`.
- `assets/gates/` — **the gate battery** (`run-gates.sh` + content-integrity.py,
  qa-check.mjs, bbox-sweep.py, blank-and-fonts.sh, glyph-check.py). Extend a gate when a
  new mechanically-checkable lesson lands.
- `assets/paged.polyfill.patched-0.4.3.js` — the renderer to vendor into every book.
- `assets/tight-wrap/tight_wrap.py` — cut out a drawing and print a float whose `shape-outside`
  polygon steps the text to its outline, one step per line (`--demo` previews it). Rules:
  `references/tight-text-wrap.md`.
- `assets/make-spreads.py` — cover + interior → ONE scroll-through bifold PDF (blank|1, 2|3,
  4|5 … so even folios sit left, odd right, as bound). Vector-preserving. The fastest way to
  let an author judge how spreads read: `make-spreads.py cover.pdf interior.pdf out.pdf`.
  Review copies only — never upload an imposed file to KDP.
- `assets/gates/interior-audit.py` — cross-project print-readiness sweep: reports non-black
  text ink and Type-3/non-embedded fonts, one row per PDF. Run it over a whole shelf when
  asking "are these all optimised for the press?"

Requires: Google Chrome, node, poppler (`pdftoppm`/`pdfunite`/`pdffonts`), fontTools.

## Footnotes/endnotes — check the selected renderer's capability

Older scaffolds can print Markdown `[^id]` calls and definitions literally. Test the actual
renderer before building. A renderer with semantic note support must preserve those notes:
validate missing/duplicate/orphan calls, numbering scope, complete note text, and live TOC
folios. Keep superscript numerals and note text in both exports; hyperlinks survive only in
the linked review/digital copy. Grep final extracted text for raw `[^` markers. If a scaffold
lacks parsing, add tested note support or obtain an editorial disposition; do not automatically
convert supported notes into prose or remove their references. The Ten Commitments renderer
supports chapter endnotes as of 30 October 2026.
