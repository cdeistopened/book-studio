# book-studio

An agentic publishing studio — a suite of [Claude Code](https://claude.ai/code) skills that turn a manuscript or a stack of scans into print-ready, Amazon-KDP-ready books. No InDesign, no page-layout app: the layout engine is CSS + headless Chrome, driven by skills that carry the typographic judgment.

It is the toolkit behind the Catholic Land Movement imprint (Rerum Novarum, Quadragesimo Anno, the *Cross & Plough* facsimiles) and a general-purpose independent-publishing pipeline.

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
| **book-writer** | Sequential book-drafting pipeline (Claude sub-agents, orthogonality enforced). |
| **book-quality-loop** | 5-judge quality gate for chapters (Human-Detector, Accuracy, …) — blocks publication until passed. |
| **spin-design** | Package a design handoff folder for a Claude Design session (covers, interiors, brand). |

## Method notes

- **Layout is CSS, verification is arithmetic.** The facsimile lane converted nearly every fidelity judgment into a deterministic check (page anchors, header positions, bottom-flush ≤0.03in, cap-height measurement, quote parity). See `docs/css-facsimile-verification-model.md` for where model-vision is still load-bearing vs. where plain code carries it.
- **Measure, don't eyeball.** Display sizes and margins are derived from scan ink-heights (px→pt), never guessed.
- **Staffing:** batched Sonnet on the rulebook for production pages; a frontier model verifies each page and writes every new defect into the rulebook; the fix-curve shrinks issue over issue as the rules accrete.

## Installing the skills

Symlink or copy any `skills/<name>/` into your Claude Code skills directory (`~/.claude/skills/` or a project `.claude/skills/`). `book-workshop` is the front door.

## Status

Working toolkit, actively used. The reference production run (the full *Cross & Plough* v11n3 issue, 16 pages, pure vector) lives in the CLM Publishing working repo, not here — this repo is the reusable method, not the book files.
