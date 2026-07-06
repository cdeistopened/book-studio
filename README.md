# book-studio

An agentic publishing studio — a suite of [Claude Code](https://claude.ai/code) skills that turn a manuscript or a stack of scans into print-ready, Amazon-KDP-ready books. No InDesign, no page-layout subscription: the layout engine is CSS + headless Chrome, driven by skills that carry the typographic judgment so you don't have to.

**Who it's for:** anyone self-publishing on KDP (or any print-on-demand service) who wants repeatable, version-controlled book production instead of hand-nudging boxes in a layout app — indie authors, small presses, public-domain reprinters, zine and journal makers. Everything is plain text and CSS: diff-able, scriptable, and free to run for text-only books (the cloud lanes are optional).

Battle-tested on full production runs — social encyclicals, a distributist book list, and a complete 16-page magazine re-typeset as pure vector — but nothing in the skills is tied to those; they take *your* manuscript, *your* trim size, *your* fonts.

## Quick start

1. Install the [requirements](docs/API-KEYS.md) (headless Chrome, Poppler, Python+Pillow, Node) — no API key needed for text books.
2. Copy or symlink the `skills/` folders into your Claude Code skills directory.
3. In your book's folder, invoke **book-workshop** — it routes the job (new manuscript? scan? cover?) to the right lane.

## What it does

```
        manuscript.md ─┐
                       ├─► design-to-book ──► print-ready KDP interior PDF ─┐
   scanned pages ──────┤                                                    ├─► kdp-cover-wrap ─► full cover wrap ─► KDP
   (markitright /      ├─► css-facsimile   ──► pure-vector reprint (no pixels) ┘        ▲
    facsimile-edition) └─► facsimile-edition ─► image-based facsimile / art          cover-concept
                                                                                     (cover design)
```

Everything is orchestrated by **book-workshop**, the router: hand it a book-shaped job and it picks the lane.

## The skills

| Skill | Role |
|---|---|
| **book-workshop** | The router. Benches, the trim→spine→cover dependency map, staffing policy. Start here. |
| **design-to-book** | The InDesign replacement. `manuscript.md` → print-ready KDP paperback interior via CSS→Paged.js→headless Chrome. Three-layer decoupling (words / rules / look) gives zero-token rebuilds. Ships KDP trim/margin references + front-matter conventions. |
| **css-facsimile** | The "no pixels" lane. Re-typeset a scanned magazine/book page (or whole issue) as a *pure-vector* CSS facsimile — real type, resolution-independent, no upscaling. Page-anchor fidelity standard + a measured rulebook (`measure.py`, digital carding, bottom-flush law). |
| **facsimile-edition** | The image-gen lane. Scan → split folios → verbatim transcribe → regenerate each page (grounded gpt-image) → auto-place into the KDP template → browser fine-tune → assemble. Now reserved for ART / mastheads; text pages go to css-facsimile. |
| **kdp-cover-wrap** | Cover geometry + composition. Spine math (pages × paper caliper), full wrap dimensions, exact MediaBox, barcode keepout. |
| **cover-concept** | Cover design — concepts before pixels. |
| **manuscript-finisher** | Layered proofread + copyedit for a finished manuscript before layout. Deterministic, zero-hallucination passes. |
| **markitright** | Intake: convert any PDF to clean, publication-ready markdown, figures preserved. |
| **niche-scout** | Market research: evaluate a KDP niche's profitability (BSR, keyword volume, competition) before you write. |
| **spin-design** | Package a design handoff folder for a [Claude Design](https://claude.ai/design) session (covers, interiors, brand). |

## Installing the skills

Symlink or copy any `skills/<name>/` into your Claude Code skills directory (`~/.claude/skills/` or a project `.claude/skills/`). **book-workshop** is the front door — start there and it routes to the rest.

## Requirements & keys

See [`docs/API-KEYS.md`](docs/API-KEYS.md). Short version: install headless Chrome + Poppler + Python/Node, and you can produce a full interior and cover wrap with **zero API keys**. `OPENAI_API_KEY` / `GEMINI_API_KEY` unlock the optional image-generation and OCR lanes only.

## Method notes

- **Layout is CSS, verification is arithmetic.** The facsimile lane converted nearly every fidelity judgment into a deterministic check (page anchors, header positions, bottom-flush ≤0.03in, cap-height measurement, quote parity). See `docs/css-facsimile-verification-model.md` for where model-vision is still load-bearing vs. where plain code carries it.
- **Measure, don't eyeball.** Display sizes and margins are derived from scan ink-heights (px→pt), never guessed.
- **Staffing:** batched Sonnet on the rulebook for production pages; a frontier model verifies each page and writes every new defect into the rulebook; the fix-curve shrinks issue over issue as the rules accrete.

## Status

Working toolkit, actively used in real production runs. This repo is the reusable *method* — the skills, the rulebooks, the measurement tools — not anyone's book files. Point it at your own manuscript and trim size.
