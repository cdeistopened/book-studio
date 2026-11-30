---
name: markitright
description: Convert any PDF to clean markdown with figures preserved — text extraction,
  chart/figure screenshots, vision fallback for scans, plus QA verification. Use for
  'convert this PDF', 'PDF to markdown', 'OCR this document', or extracting structured
  text from a PDF.
version: 6
---

# MarkItRight

Convert any PDF to clean markdown with figures intact. Four phases: preflight → extract → QA → finalize.

Install the standalone `markitright` CLI from [github.com/cdeistopened/markitright](https://github.com/cdeistopened/markitright) (which provides `pipeline.py`, the venv setup, and `scripts/check_page.sh` / `scripts/render_page.sh`).

## Core Principle: Screenshot Regions, Don't Extract Bytes

The single most important lesson from this pipeline: **for any figure region, render a pixmap of that bbox — don't pull `block["image"]` raw bytes.**

```python
rect = fitz.Rect(block["bbox"]) + (-5, -5, 5, 5)  # small margin for labels
mat = fitz.Matrix(2, 2)                            # 2x zoom
pix = page.get_pixmap(matrix=mat, clip=rect)
pix.save(img_path)
```

Why: raw embedded image bytes miss everything drawn *on top* of the image (axis labels, legends, overlaid captions) and miss vector charts entirely. A clip-based pixmap captures exactly what a human sees. This works for raster images AND vector drawings — no detection needed.

## Core Principle: Classify by Text AND Images

A page with 7 characters of text but a full-page chart is **not scanned** — it's a figure page. Route it to the programmatic path, screenshot the figure, move on. The classifier must check both:

```python
has_image_blocks = any(
    b.get("type") == 1 and (b["bbox"][3] - b["bbox"][1]) >= 30
    for b in blocks
)
if len(text) > TEXT_LAYER_THRESHOLD or has_image_blocks:
    digital_pages.append(i)
else:
    scanned_pages.append(i)
```

Pages misclassified as scanned silently get routed to vision, which sometimes returns ~70 chars of garbage for an entire batch. Silent fallbacks are worse than noisy failures — when in doubt, stay programmatic.

## Setup

```bash
cd markitright  # wherever the repo is cloned
source .venv/bin/activate
```

If the venv doesn't exist: `python3.13 -m venv .venv && source .venv/bin/activate && pip install -e .`

Environment: `GEMINI_API_KEY` enables Gemini Vision for scanned pages. If unset, use Claude's native vision as fallback (see Phase 3).

## Phase 1: Preflight

Analyze the PDF before converting. Always run this first.

```bash
markitright INPUT.pdf --preflight
```

Report to the user: digital vs scanned page count, bookmark count, table pages, estimated cost. This shapes the extraction strategy — a fully digital PDF with bookmarks is free and instant; a fully scanned PDF needs vision for every page.

## Phase 2: Extract

```bash
markitright INPUT.pdf -o OUTPUT.md
```

The pipeline handles digital pages programmatically (free, instant) and routes scanned pages through Gemini Vision. It preserves hyperlinks, uses the PDF bookmark tree for exact header hierarchy, detects tables, converts footnotes, joins PDF line breaks into proper paragraphs, strips running headers/footers, and skips TOC pages.

Force vision for all pages with `--vision` (useful when programmatic output is garbled).

**LiteParse digital backup (`--liteparse-backup`, opt-in).** A safety net for *digital* pages only: when a digital page's programmatic PyMuPDF text comes back thin (< 80 chars, e.g. an odd font-encoding or an embedded-text quirk), it's retried with LiteParse (`liteparse parse --no-ocr --format json`) and substituted only when LiteParse clearly beats the thin result. **It never touches scanned/image pages — those stay on Gemini Vision, which is almost always best for image-based scans.** Default off; the proven programmatic + vision paths are unchanged when the flag is absent. Requires the `liteparse` CLI on PATH (`pip install liteparse`, which wraps the npm `@llamaindex/liteparse` binary). The run report appends `(N via LiteParse backup)` to the Method line when it fires.

Figures are automatically captured as 2x-zoom region screenshots into an `images/` directory alongside the output markdown, linked as `![Figure N](images/page_N_fig_M.png)`. This captures raster images, vector charts, axis labels, legends, and overlaid captions — everything rendered on the page within the figure bbox, plus a 5pt margin. Use `--no-images` to skip extraction and use `*(Figure)*` placeholders instead.

Benchmark on Anthropic Claude 4.6 system card (245 pages): 239 programmatic pages, 0 vision calls, 102 figures extracted, ~27 seconds, $0.

## Phase 3: QA Loop

This is the skill's core value — read the output and fix what the pipeline got wrong. **Verify visually, not by reading output in isolation.** Grepping output catches obvious failures but misses misplaced figures, missing captions, silent page skips.

1. Read the output section by section
2. Look for broken paragraphs, missing header prefixes, garbled tables, orphaned footnotes, nested links, figures attributed to the wrong section — read `qa-patterns.md` in this skill directory for the full checklist
3. **Spot-check figure-heavy pages explicitly.** Figures silently vanishing is the highest-impact failure mode. If the preflight reported N image pages, confirm N figures in the output.
4. For anything suspicious, visually check that page:
   - **With Gemini**: `./scripts/check_page.sh INPUT.pdf PAGE_NUM`
   - **Without Gemini** (Claude vision fallback): `./scripts/render_page.sh INPUT.pdf PAGE_NUM` then Read the output PNG
5. Fix the markdown to match what the page actually shows
6. Repeat until clean

### Known residual issues (v6)

- **Footnotes mid-body.** Footnotes `²`/`³` occasionally merge into paragraphs between bullets. Font-size detection alone isn't reliable; needs superscript-reference + bottom-of-page matching.
- **Multi-line headers.** Section titles spanning two PDF blocks sometimes split or merge with body.
- **Caption attribution.** A chart near a section break can get attached to the wrong header; no explicit caption-to-figure binding yet.
- **No automated visual verifier.** Side-by-side PDF-vs-markdown across all pages is the right next tool but doesn't exist yet.

## Phase 4: Finalize

Copy the corrected markdown to the user's requested location. Report:
- Total pages, method breakdown (programmatic vs vision)
- Wall clock time
- Issues found and fixed in QA
- Estimated API cost (free if fully digital)

## Scripts

| Script | What | When |
|--------|------|------|
| `scripts/check_page.sh PDF PAGE` | Send one page to Gemini Vision, print markdown | QA spot-checks (requires GEMINI_API_KEY) |
| `scripts/render_page.sh PDF PAGE [OUT]` | Render page to PNG at 200dpi | Claude vision fallback (no API key needed) |

PAGE is 1-indexed (page 1 = first page).

## References

- `references/qa-patterns.md` — Known issues the QA loop should catch, with examples from testing on a 245-page system card

## OCR pathways: pick by input (2026-10-10)

| Input | Pathway | Notes |
|---|---|---|
| PDF, digital or scan with OCR layer | this skill (`markitright`) | above |
| iPhone photos (HEIC/JPEG) of book pages | `apple-vision-ocr` skill | Local, free, no content filter. Run on the whole upright spread, not on crops (a crop picks up the facing page's line-ends). Rotate first: `tesseract <img> - --psm 0` reports the needed angle. Result is raw text with light OCR noise. |
| Scanned books wanted as clean markdown, Owlacademy lane | `owlscan` MCP (`scandoc_start_ocr`, `scandoc_get_clean_markdown`) | Hosted OCR plus stitch |
| 19th-century two-column, polytonic Greek, diplomatic fidelity | `migne-ocr` skill | Verified transcript with dispute trail |
| Faithful transcription of a *published, in-copyright* book by a Claude model | **Blocked.** Haiku 5.5 and Sonnet 5.5 both fail with "Output blocked by content filtering policy" (10 Oct 2026, tested on single pages). Use Apple Vision or Gemini instead. | Image reading is fine; verbatim page text output is what trips it |
| Readable, lossy version of OCR text for another model | Haiku digest (≈25% length, own words) over the text files | Works; no filter. Not quotable |

Photo-batch recipe that worked: HEIC → upright (OSD) → Apple Vision text → Haiku digest per photo, plus a Haiku figure pass on 1568px page images returning fractional bboxes and a rotation per figure, cropped from 4500px copies with `magick`.

## Setup and scanned books with an OCR layer (2026-09-30)

- **Install:** `cd markitright && uv venv --python 3.11 .venv && uv pip install -e .`, then run `.venv/bin/markitright`. Python 3.13 can hit a `libexpat` mismatch depending on the environment; Python 3.11 is tested cleanly.
- **Google and Internet Archive scans carry a vendor OCR text layer**, so preflight used to call them "digital", skip vision, report every page background as a figure, and leave running heads and split words in the text. Preflight now reports them as *scanned with OCR layer* and handles them in scan mode: lines rebuilt from word boxes, running heads and page numbers stripped, paragraphs joined across pages, line-end hyphens repaired, full-page backgrounds skipped as figures. Force it with `--scan`.
- **Known gaps:** some hyphen splits survive where the joined word is not in the dictionary; front and back matter (title page, bookplate, library stamps) are not skipped; the `--vision` path has not been tested live with scan mode. Proofread against the page images before layout.

## Scans for a searchable archive, not a clean book (measured 2026-10-13)

When the goal is "grep and ask questions across a pile of old scans", skip model transcription entirely (see the filter row above):

- **Tesseract per page is the search layer.** `pdftoppm -r 300 -gray` then `tesseract <img> <out> --psm 3`: about 97% of words recovered against a Sonnet reference on 12 text-less scan pages, columns in order, about 1.7 s a page. Apple Vision matches that word recall but interleaves two-column pages (sequence similarity 0.35 against 0.95), so use it only for word lookup. Index with SQLite FTS5; models only add per-page gists and summaries on top.
- **If a model must read page images, use Sonnet.** On scans with no text layer Haiku wrote plausible wrong words and an invented figure; Sonnet was right on every disagreement checked. Cost per page was the same by the CLI estimate.
- **Call it lean:** `claude -p --model <m> --tools "" --strict-mcp-config --disable-slash-commands --setting-sources ""` costs about 6k tokens a call against about 94k for a subagent that inherits the session.
- **`ocrmypdf` vs per-page tesseract:** if `ocrmypdf` hits a Python `expat` import error on your machine, make a searchable PDF with per-page `tesseract <img> <out> pdf` and merge with `qpdf`.
