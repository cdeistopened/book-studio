---
name: facsimile-edition
description: Turn a scanned old magazine/journal issue into a print-ready KDP paperback
  facsimile — verbatim transcription, clean regenerated page images, full interior/cover/listing
  assembly. Use for 'facsimile edition' or scan-to-print-book tasks.
---

# Facsimile Edition

Reproduce a scanned issue as a print-ready paperback whose every page is a transcript-grounded AI re-impression of the original leaf, placed to fill the trim. Do not re-typeset (that is `css-facsimile`), do not add editorial matter, and never let a page ship on a gate's word alone — a human eye on the disputed word at 3× is the last gate.

## Production notes

Production runs can drive image generation with transcript-locked prompts via Codex or GPT Image (`OPENAI_API_KEY`) using the standing rules below for layout placement, line-level verification, and assembly.

## The one load-bearing fact

A generative image model redraws text from its language prior; it cannot reproduce dense body type faithfully on its own. Ground every page with its exact transcript and tell the model to trust the transcript over the scan. Ungrounded models corrupt roughly 15 words a page, invisible at a glance; grounded generation lands near zero. See `[[feedback_gpt_image2_vs_gemini_facsimile]]`, `[[feedback_vlm_fullpage_autocorrects_text]]`.

## Standing rules, any title

**Generation**

- Generation runs on the Codex CLI's built-in native image generation with transcript-locked prompts. Run it from a Claude agent with plain Bash; a Codex subagent cannot draw (the driver shells out to a second `codex` process and the nested sandbox denies it).
- Name each known word-level failure mode in the prompt: garbling the tail of a hyphenated word-break · substituting a similar word inside a quotation · inventing a drop capital · inventing italic emphasis · silently correcting the printer's own typo. A generic "do not alter the text" does not catch them, and no geometric gate can see them.
- Do not pile on generic negative rules beyond that: rule stacks shuffle errors rather than reduce them and raise soft refusals. What moves accuracy is "restoration not redesign" framing, naming the input format, and grounding.
- Plain transcripts. Full-markdown transcripts do not help; settled by A/B, do not revisit without new evidence.
- Add nothing not in the transcript — no masthead, banner, or editor line on a continuation page. Render every paragraph, including the last one at the foot of each column; a hyphen at a column's end continues at the top of the next.
- The generator does not respect source geometry: the type block comes back 2–7% taller and each line re-angled individually while page aspect holds within 0.3%, so aspect checks miss it and no global deskew straightens it.
- Never re-roll for measure variance — stochastic and unwinnable; placement absorbs it. A genuinely bad page gets one re-roll, which redraws gutter and columns together.
- Display type (bold caps in cartoons, hand-lettering) defeats every model. Repair the single glyph from its own measured stroke weight — locate the word via Tesseract TSV, find the glyph's column run, draw the missing bar or stem at that thickness. Never render a replacement letter from another font; the weight will not match.
- A transient generation refusal (HTTP 400) is retried, not debugged.

**Transcripts**

- Split an existing issue OCR into per-page files and verify each against the scan; re-transcribe from the image only where no OCR exists or the gate flags a page. The vault OCR is a draft to check, never a source: it omits covers, association notes, and fillers, and carries word-level errors of its own.
- The transcript is a second, independent error source. Two audit passes minimum. An earlier session's acceptance is not acceptance.
- Transcript text goes on its own line, never sharing a line with a bracket hint — the diff strips bracket-prefixed lines whole. Log under-marked italics.
- A cut-off scan gets a bracketed note that the complete text must be rendered, nothing truncated.
- The API content filter can block a subagent's output on benign apocalyptic or violent verse; transcribe those pages in the main thread.

**Verification**

- OCR "clean" is not evidence. Tesseract and VLMs both run a language model over the glyphs and silently repair them. Before declaring a text defect fixed — and before paying to fix one — crop the disputed word and look at it at 3× or more.
- Full-page VLM reads auto-correct; they are never a text gate. A cross-family judge (Gemini, scan disclosed, candidates anonymised A/B and position-swapped) is valid for geometry and type only.
- The transcript-free gate: OCR the source scan and the candidate, then diff the two word lists. Shared OCR quirks cancel out; it works on any issue with no transcript.
- The scan↔transcript↔render diff catches both failure modes — text in the scan missing from the transcript (a transcript drop) and text in the transcript missing from the render (a generation drop). Adjudicate flagged runs, not ratios: the gate over-flags lone page numbers and reads columns in a different order than a transcript.
- Verify folio counts and page order from the PDF's own geometry, never from a hand-kept tracker. Folios = 2 per landscape spread + 1 per portrait single. Issues without a separate inside-front-cover leaf read two low on every body leaf.
- Eyeball split halves before transcribing: a spread map can assign a folio to an empty scanner-bed half.
- After placement, crop-check the folio-digit corner of every page.

**Placement and geometry**

- Normalize to the issue's constant measure — text block 0.78 ± 0.02 of image width — not to a constant type size; type varies as the original varied.
- The WIDTH rule: fill the box on the issue's constant measure, then fill-then-center. `bookpin.py measure` is an inspector; `apply` is banned. Do not re-litigate placement with new machinery. Issue 42 is the reference for the correct look (Charlie's call, 2026-08-20).
- No horizontal stretching, ever — including the "widen a narrow render to the median" kind. Never scale-to-width.
- Judge geometry per page. Within-page balance is what the eye reads; uniformity across pages is a different objective and loses to it. Never flag a page for deviating from a median.
- Page numbers are assembly-set, never generated.
- Front matter stays an even count or the folios flip parity and inner/outer margins land on the wrong edge.

**Product**

- Canonical trim 6.69 × 9.61 in. KDP's paperback minimum is 24 pages; the rig's set pages reach exactly 24 without padding. Never pad a thin issue with blanks or invented front matter.
- Clean interior facsimiles only: no endnotes, no editorial matter, no typeset contents page. The only content-edit path is `editions/edNN/editorial.json`, under the rule that the facsimile reproduces what was published, not what this copy accumulated.
- Cover: sample the stock colour off the cover scan's own margins (Cross & Plough series stock `#A7BCB6`). Front panel is the issue's own cover folio; back panel is the canonical Papal Statements page, a series asset reused by issues whose own back cover was never scanned. Tint the panels paper→stock, ink→black; run the stock through the bleed; keep the barcode reserve ink-free.
- Line art on a white page: levels-stretch (≥238 → 255), never hard-threshold — a threshold destroys engraved hatching.
- Anything that must look the same across the series lives in one builder, never in per-issue copies.
- Upload stops at the Print Previewer; the publisher presses Publish, never the agent.

**Upscaling.** Non-generative, text-safe only — waifu2x (`waifu2x-ncnn-vulkan`, Upscayl) or Real-ESRGAN locally (Real-ESRGAN can disturb vertical rhythm and kerning slightly), Topaz "Text Refine" if paid. Never a diffusion upscaler; it re-imagines the glyphs you just verified. Upscale before placement resizes; optionally binarize to pure black/white after.

**Before any issue.** Check `Sources/PDFs/SCAN-MANIFEST.md` — `53_*` is a pixel-duplicate of 52, never process; V12 N2 uses the tight-crop `54_…1945_.pdf` twin; no scan from issue 38 (1939) onward has a back cover — and the rig's `reference/scan-condition-census.md`. Closing pages repeat across issues; reuse a rendered page rather than remaking it, and audit shared back covers at image level because the OCR omits them.

**Not a lane.** "Just OCR it in Acrobat/ABBYY for editable text" was scoped once and never built; the OCR transcriptions and `css-facsimile` fill that role.

Done when every page passed the text diff and the geometry gates, every flagged word was seen at 3×, the interior is exactly 24 pages at the canonical trim, and the upload sits at the Print Previewer.
