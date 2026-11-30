# book-studio

An agentic publishing studio — a suite of [Claude Code](https://claude.ai/code) skills that turn a manuscript or a stack of scans into print-ready, Amazon-KDP-ready books (plus editable InDesign IDML when a publisher needs it). No Vellum, no page-layout subscription: the primary layout engine is CSS + patched Paged.js + headless Chrome, driven by skills that carry the typographic judgment and mechanical QA gates so you don't have to.

**Who it's for:** anyone self-publishing on KDP (or any print-on-demand service) who wants repeatable, version-controlled book production instead of hand-nudging boxes in a layout app — indie authors, small presses, public-domain reprinters, zine and journal makers. Everything is plain text and CSS: diff-able, scriptable, and free to run for text-only books (the cloud lanes are optional).

Battle-tested on full production runs — encyclicals, trade paperbacks and hardcovers, illustrated reprints, and re-typeset period magazines — with nothing in the skills tied to one book: point them at *your* manuscript, *your* trim size, *your* fonts.

## Quick start

1. Install the [requirements](docs/API-KEYS.md) (headless Chrome, Playwright, Poppler, Python+Pillow/pikepdf/fontTools, Node) — no API key needed for text books.
2. Copy or symlink the `skills/` folders into your Claude Code skills directory (`~/.claude/skills/` or a project `.claude/skills/`).
3. In your book's folder, invoke **book-workshop** — it routes the job (new manuscript? scan? InDesign handoff? cover? KDP upload?) to the right lane.

## What it does

```
        manuscript.md ─┬─► design-to-book ──► print-ready KDP interior PDF ─┐
                       │                                                    ├─► kdp-cover-wrap ─► kdp-upload
                       └─► design-to-idml ──► editable InDesign (.idml)     │         ▲
   scanned pages ──────┬─► css-facsimile  ──► pure-vector reprint (no px) ──┘    cover-concept /
   (markitright /      └─► facsimile-edition ─► image-based facsimile            print-reimpression
    facsimile)
```

Everything is orchestrated by **book-workshop**, the router: hand it a book-shaped job and it picks the lane.

## The skills

| Skill | Role |
|---|---|
| **book-workshop** | The router. Benches, the trim→spine→cover dependency map, intake discipline. Start here. |
| **design-to-book** | The Vellum/InDesign replacement. `manuscript.md` → print-ready KDP paperback interior via CSS→patched Paged.js→headless Chrome. Includes a TeX-style optimal pagination solver (`assets/paginator/`), a patched Paged.js renderer that prevents silent page-turn line drops, a vector `print-export.py`, tight text wrap around illustrations, and a mechanical gate battery (`assets/gates/`). Three-layer decoupling (words / rules / look) gives zero-token rebuilds. |
| **design-to-idml** | Native, editable Adobe InDesign (`.idml`) interiors & covers generated purely in code, plus a Word→Markdown→ICML intake guide. Includes reference scripts and a structural linter in `templates/indesign/`. |
| **kdp-cover-wrap** | Cover geometry + 300-DPI HTML/CSS wrap composition (`series_cover_builder.py`, `html_wrap_to_pdf.mjs`), spine math, `TrimBox`/`BleedBox` stamping, live DOM collision checks (`verify_cover_dom.mjs`), and pixel/ink QA (`cover_qa.py`). |
| **cover-concept** | Cover design concepts — real public-domain art sourcing + live HTML typography before pixels. |
| **print-reimpression** | Restore scanned wood engravings, woodcuts, ornamental initials, and halftone photos into crisp `#000`/`#FFF` print artwork. |
| **kdp-upload** | Browser runbook for KDP paperback setup — print options verification, Previewer gates, barcode clearance, AI disclosure, and file fingerprinting before draft save. |
| **facsimile** | Router for period-print scan reproduction (`facsimile-edition` for image-based reprints, `css-facsimile` for pure-vector CSS re-typesetting). |
| **css-facsimile** | The "no pixels" lane. Re-typeset a scanned magazine/book page as a *pure-vector* CSS facsimile — real type, resolution-independent, no upscaling. |
| **facsimile-edition** | The image-gen lane for faithful scan-to-print reproduction when artwork/layout can't be re-typeset. |
| **manuscript-finisher** | Layered proofread + copyedit (`LanguageTool` + `Vale` + `normalize_typography.py` + parallel review passes) before layout. |
| **markitright** | Intake: convert any PDF to clean, publication-ready markdown, figures preserved. |
| **niche-scout** | Market research: evaluate a KDP niche's profitability (BSR, keyword volume, competition) before you write. |
| **spin-design** | Package a design handoff folder for a [Claude Design](https://claude.ai/design) session (covers, interiors, brand). |

Also included: [`templates/indesign/`](templates/indesign/) with reference IDML generator scripts, `skeleton/` XML parts, and ExtendScript proof harness.

## Installing the skills

Symlink or copy any `skills/<name>/` into your Claude Code skills directory (`~/.claude/skills/` or a project `.claude/skills/`). **book-workshop** is the front door — start there and it routes to the rest.

## Requirements & keys

See [`docs/API-KEYS.md`](docs/API-KEYS.md). Short version: install headless Chrome + Playwright + Poppler + Python/Node, and you can produce a full interior, IDML handoff, and cover wrap with **zero API keys**. `OPENAI_API_KEY` / `GEMINI_API_KEY` (or a Codex CLI session) unlock only the optional image-generation, art restoration, and vision OCR lanes.

## Method notes

- **Layout is CSS, verification is arithmetic.** Both interiors (`assets/gates/run-gates.sh`, `text-integrity.py`, `bbox-sweep.py`, `interior-audit.py`) and covers (`verify_cover_dom.mjs`, `cover_qa.py`) enforce geometry, font embedding (no Type 3 fallbacks), black ink purity (`DeviceGray`), and text preservation before human eye review.
- **No silent dropped lines.** Stock Paged.js can drop lines at page turns under `text-wrap: pretty`; `design-to-book` vendors a patched renderer (`assets/paged.polyfill.patched-0.4.3.js`) and verifies byte identity in `GATE -1`.
- **Measure, don't eyeball.** Display sizes, margins, and spine widths are derived from measured geometry and KDP paper calipers, never guessed.

## Status

Working toolkit, actively used in real production runs. This repo is the reusable *method* — the skills, renderers, gates, and measurement tools — not anyone's book files. Point it at your own manuscript and trim size.
