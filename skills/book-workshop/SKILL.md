---
name: book-workshop
description: Routes book projects through the full markdown-to-Amazon-paperback pipeline,
  managing layout and production dependencies. Use for "book workshop", "make this
  a book", "publish on Amazon/KDP", or any source text destined for print.
user-invocable: true
argument-hint: '[source text or project]'
---

# The Book Workshop

One bundle, many benches. Each bench is an independent skill — usable alone — and this file is the floor plan: which bench does what, in what order, and which numbers flow between them. The point of the shop: the whole craft lives in plain text and code — no Vellum, no manual layout subscriptions — and rebuilds are deterministic scripts at zero tokens.

## The benches

| Stage | Bench (skill) | What it does |
|-------|--------------|--------------|
| 0. Market | `niche-scout` | Is the niche worth printing into? (optional) |
| 1. Intake | `markitright` (PDF) / `pandoc` or `textutil` (.doc/.docx) / WebFetch (URL) | Render ANY source into a clean **markdown master** first. Markdown is the WORDS layer; nothing goes to CSS that isn't markdown yet. |
| 2. Finish | `manuscript-finisher` | Proofread/copyedit pass before layout — content locks here |
| 3. Interior (PDF) | `design-to-book` | Trim, margins, typography, CSS→Paged.js render → `out/book-PRINT.pdf` |
| 3b. Interior (InDesign) | `design-to-idml` | Optional: generate native editable `.idml` or `.icml` handoffs (`templates/indesign/`) |
| 4. Art prep | `print-reimpression` | Optional: restore scanned engravings/woodcuts/photos to crisp print B&W |
| 5. Cover | `cover-concept` (brief) → `kdp-cover-wrap` (front/spine/back wrap) | Needs FINAL interior page count first — see dependency map |
| 6. Upload | `kdp-upload` | Browser runbook for KDP paperback setup, Previewer approval, and draft saving |
| — Facsimile lane | `facsimile` (`facsimile-edition` / `css-facsimile`) | Scan→faithful-reproduction jobs bypass benches 1–3 |

## Corpus books: "in his own words" (added 7 Nov 2026)

When the book is built from a creator's archive (Ray Peat, Kellblog, Andrea Fife), the Draft bench is replaced by this run, then benches 3–6 follow as normal:

| Step | Skill |
|---|---|
| Form: spoken → Q&A, essays → woven prose, living subject → ghostwritten first person | `almanack-engine` (the table at its top) |
| Find material, gap census, omission audits | `corpus-gather` |
| Concept map, one home per topic, callbacks | `assembly-map` |
| Any pass with more than one agent | `book-fanout` |
| Verbatim and citation gate, after every pass | `provenance-check` |

The book's state lives in its project `CLAUDE.md` (title, current manuscript path, last gate report, KDP status). Read it first and update it at the end of each session. `provenance-check` must pass before the interior is rendered, and again before upload.

## Cross-bench dependency map (why order matters)

```
trim size ──→ interior margins + gutter (kdp-print-sizes.md §margins)
words ÷ words-per-page (+1/section opener) ──→ page count (even, ≥24)
page count × paper factor ──→ spine width (kdp-print-sizes.md §spine)
trim + spine + bleed ──→ full cover-wrap canvas (kdp-cover-wrap)
```

**Never build the cover before the interior page count is final.** Spine text requires ≥ 79 pp. Gutter grows with page count. Cover trim = interior trim + bleed.

## House defaults (example imprint specs)

- **Pocket encyclical / tract:** 4.25 × 6.87 in, black ink on cream, Cormorant Garamond ~12/16.6.
- **Full book:** 5.5 × 8.5. **Anthology:** 6 × 9.
- Front matter conventions (half title, title page, copyright page, publisher's note): `../design-to-book/references/front-matter-conventions.md`.

## Order of checks

Content → design → **then** the end-stage passes, in this order (they're invalidated by any re-pagination): orphan/widow pass (`p { orphans:2; widows:2 }` + PNG scan), blank-page scan, hyphenation-at-page-break scan, even-page + ≥24pp gate, TOC folio verification. All specified in `../design-to-book/references/hard-won-rules.md` — read it before any non-trivial layout job.

## Staffing (model routing)

The benches run on a fast execution model (`sonnet`) — every bench has rails (a SKILL.md, a scaffold, a script) and is a documented pipeline. The orchestrator does bench sequencing, verifying outputs at handoffs (reading the rendered PNGs, diffing extracted text against source), taste calls (trim/typography), and patching SKILL.md gaps the run exposes. Text-fidelity verification on source texts (reprints, public-domain texts) follows an ensemble gate: extraction diffed against an independent second source (`pdftotext` can drop ligatures silently, e.g. `fi` → `#`, so never trust a single extraction).

## Reference shelf

- `../design-to-book/references/kdp-print-sizes.md` — trims, words/page math, margins/gutter, spine formula, page limits
- `../design-to-book/references/hard-won-rules.md` — accumulated typography/pagination rules from shipped books
- `../design-to-book/references/front-matter-conventions.md` — title page, copyright page, publisher's note, colophon patterns
- Live KDP policy numbers drift — confirm at kdp.amazon.com before final upload

## Intake rule (the one new discipline)

Whatever the source — a PDF, an old `.doc`/`.docx`, a webpage, a Vellum export — bench 1 renders it to a markdown master **before** any design work, stored as `<project>/book/manuscript.md` (or `content/`). Footnotes become markdown footnotes (`[^n]`). The markdown master is the single source of truth; every downstream artifact is a deterministic rebuild from it.

---

## Companion finishing step

- **Finish** — layered proofread + copyedit before layout: `../manuscript-finisher/SKILL.md`
- **Layout** — `../design-to-book/SKILL.md` renders the print-ready interior.
