---
name: kdp-cover-wrap
description: Build KDP paperback covers (front, back, spine, full wrap) using GPT Image 2 for panels and deterministic Pillow composition for the wrap. Aligns to Amazon's official KDP cover template (PDF + PNG overlay) so bleed, safe zones, spine, and barcode box land correctly at print resolution.
triggers:
  - "design a book cover"
  - "KDP cover"
  - "paperback wrap"
  - "full cover with spine"
  - "back cover for book"
---

# KDP Cover Wrap

Build print-ready paperback covers for Amazon KDP. Three surfaces: front, back, spine — plus the composited wrap. AI generates the artwork panels; Pillow handles the wrap geometry so nothing drifts.

## When to use

- User wants a book cover or back cover for a print paperback.
- User wants the "full wrap" (back | spine | front) as one file for the KDP upload.
- User asks about spine width, bleed, or safe zones on a cover.

## Mental model

**Panels are art. The wrap is math.** Never ask an image model to render the entire wrap in one shot — back-cover copy gets smudged, spine text hallucinates characters at <128 px wide, and centering drifts. Generate panels at 2:3 aspect, then composite.

Three phases:

1. **Panel generation** — front and back at 1024×1536 (or 1800×2700 for print) via GPT Image 2 `high` quality.
2. **Wrap composition** — Pillow script stitches back | spine | front with a spine generated locally (true typography, not AI-hallucinated text).
3. **Template alignment** — overlay the KDP template PNG to verify bleed, safe zones, spine position, barcode box.

## KDP template — the source of truth

Amazon provides a free per-book template at `kdp.amazon.com/cover-templates` (or the "Cover Creator → Download template" link inside a KDP book setup).

Inputs to the generator:
- Trim size (e.g. 6 × 9 inches)
- Page count (drives spine width)
- Paper type (cream = 0.0025"/page, white = 0.002252"/page, color = 0.002347"/page)
- Binding (paperback)

> **2026-06-12 constants fix:** the scripts (and this doc) previously had cream/white SWAPPED. All four scripts now carry Amazon's official values above. Any wrap built before this date with `--paper cream` actually used the white thickness — the Master Your Mind 116-pp cream reference build has a spine 0.026" too narrow (0.261" vs the correct 0.29"); regenerate before any reprint.

Output is a ZIP with:
- `*.pdf` — vector template with guide layers
- `*.png` — raster template at 300 DPI (use this as the composition overlay)

Template zones (color-coded in the PNG):
- **Red / pink** — total bleed trim (do not place live art past here)
- **Yellow** — bleed area (0.125" all outer edges; extend background art into here, no live type)
- **White / clear** — safe area (all type + focal art lives here)
- **Spine rectangle** — pre-measured for the chosen page count; keep text 0.0625" from spine edges
- **Barcode box** — 2" × 1.2" clear area on back cover's lower-right for the ISBN barcode. **Leave this zone BLANK background — never draw a placeholder box, "barcode here" frame, or white rectangle into the artwork** (house rule, 2026-08-03): KDP composites its own barcode at print time; a baked-in placeholder ships as a visible cream rectangle if the barcode lands even slightly offset. The zone exists only as a keep-clear constraint on layout (no type or focal art under it) and may be drawn ONLY on guide overlays, never on the export.

See [`references/kdp-template-guide.md`](references/kdp-template-guide.md) for the zone measurements cheatsheet.

## Workflow

### 1. Gather inputs

- Trim size (default 6 × 9)
- Final page count
- Paper type (cream/white/color)
- Front cover creative direction (palette, imagery, typography)
- Back cover copy (header, body paragraphs, bullets, bio, pull-line, URL)
- House typography rules (e.g., em dashes vs. spaced en dashes)

### 2. Download KDP template

Ask the user to download the matching template ZIP from KDP. Save to the book's cover-concepts folder as `kdp-template-<pages>p.png` and `.pdf`. The PNG is the overlay you'll align to.

### 3. Generate panels

Use `scripts/gen_openai.py` — OpenAI GPT Image 2, `high` quality.

```bash
export OPENAI_API_KEY="your-openai-api-key"
python3 scripts/gen_openai.py --prompt "..." --size 1024x1536 --quality high --out front.png
python3 scripts/gen_openai.py --prompt "..." --size 1024x1536 --quality high --out back.png
```

Prompts that worked well for a watercolor-leaf aesthetic live in [`prompts/leaf-cover.md`](prompts/leaf-cover.md). **Always prepend the safe-zone preamble** from that file — without it, models will paint type and ornament right to the panel edge and the alignment check will flag G4 violations downstream.

Other lessons:

- Specify paper hex (`#F3E8CC` warm cream) — model drifts otherwise.
- Call out "NO paper border, NO trompe-l'oeil paper within paper" — otherwise it renders a paper-on-paper.
- Spell out EVERY typography element and explicitly forbid everything else: "No author credentials line. No byline. No publisher mark. No URL. No tagline." The model loves to add garbled extra text.
- For back covers with lots of copy, break layout into numbered sections and give each a one-line visual instruction. Anchor every block in absolute pixel coordinates (`x:150–874, y:150–1386`) — "industry-standard margins" is too loose.
- Em dashes: replace with parens or commas per RLM voice rule.
- Pass an existing cover as `--references` if iterating on one.

### 4. Run the full pipeline

The end-to-end orchestrator does template generation, panel fitting, wrap composition, and alignment check in one shot:

```bash
python3 scripts/pipeline.py \
  --front front.png --back back.png \
  --trim 5.5x8.5 --pages 116 --paper cream --dpi 300 \
  --title "MASTER YOUR MIND" --author "DR. RICHARD LOUIS MILLER" \
  --outdir /path/to/output
```

Outputs in `--outdir`:
- `template-<tag>.png` — synthetic KDP template (zones color-coded)
- `wrap-<tag>.png` — composited print-ready wrap
- `report-<tag>.json` — per-gate pass/fail
- `diff-<tag>.png` — annotated wrap with violations marked in red

Or run the steps individually with `compose_wrap.py` (use `--bleed-px` and `--clear-barcode` flags) and then `alignment_check.py`.

### 5. Read the alignment report

Four compliance gates (G1-G4):

- **G1 — dimensions**: wrap matches template canvas exactly. If FAIL, panels were sized wrong; rerun pipeline.
- **G2 — bleed extension**: outer 0.125" band is paper color on all sides. If FAIL, bleed didn't extend; check `compose_wrap.py --bleed-px`.
- **G3 — barcode keepout**: lower-right 2"×1.2" of back cover is clean. If FAIL, regenerate back without art there OR use `--clear-barcode` flag.
- **G4 — safe-margin text**: no dark "text-like" pixels in the 0.25" band inside trim. If FAIL, the panel has type too close to the edge — regenerate with the safe-zone preamble (see step 3).

G4 has a known false-positive class: dark sumi-e ink branches that legitimately cross into the safe-margin band. Eyeball the diff PNG to distinguish ornament from text before acting.

### 6. Export for KDP

- **Keep type live.** Export HTML wraps with `scripts/html_wrap_to_pdf.mjs` (vector text,
  fonts embedded, exact MediaBox), never a screenshot flattened to PDF, where small type goes
  soft. `pdffonts` must show no Type 3: an ornament glyph the font lacks (e.g. ❦) falls back to
  ZapfDingbats as Type 3, so draw it as inline SVG instead.
- **Every placed image at 300 ppi or more at its printed size.** Check with
  `pdfimages -list`; a small border or frame asset stretched across the panel is the usual
  offender. Re-ink or rebuild it (`print-reimpression`) rather than upscale photographically.
- **Set TrimBox (MediaBox inset 0.125 in) and BleedBox** with pikepdf if the exporter does not.
- RGB is accepted; KDP converts it and recommends CMYK. PDF/X is not required. For large
  black areas the IngramSpark benchmark is 60/40/40/100 and total ink under 240%. Rules and
  sources: `../design-to-book/references/kdp-print-quality.md`.
- A raster-only wrap (legacy lane) keeps its physical size:
  `Image.open(src).convert('RGB').save(dst, 'PDF', resolution=<authored dpi>)`, then check
  `pdfinfo`.

## Claude Design interplay (validated 2026-06-11, The Intuitive Shepherd)

Claude Design is a complementary front-end, not a competing pipeline. Division of labor:

- **Claude Design owns iteration**: live preview, tweak toggles (guides/template overlays), spine-calculator widgets, verifier agents, sending a look to the client. Its value is the loop, not the artifact.
- **This skill owns geometry + export**: the artifact is plain HTML/CSS; print-exact PDF comes from headless Chrome locally — never ask Claude Design "for the export."

Working pattern:

1. **Prep a kit folder** before the Claude Design session: template PNG from `make_template.py`, a `text-elements.md` with verbatim copy, placeholder images, and a prompt specifying exact panel px (e.g. 1688 × 2625 per panel @ 5.5×8.5 trim), safe insets, and the 600×360 barcode keepout. Claude Design respects absolute pixel specs well.
2. **Fetch the handoff bundle**: `api.anthropic.com/v1/design/h/<id>` is a gzipped tar — `curl -sL … -o b.bin && tar -xzf b.bin`. Read `chats/chat1.md` first (locked decisions live there), then the `.dc.html`.
3. **Strip to a static print file**: the `.dc.html` is a mockup (scaled preview frame, calculator, spec sheet). Copy just the wrap layers into a static HTML with the spine width baked in. A design built panel-per-image converts to a full-span single image by moving the `<img>` out of the panels to a wrap-level layer with explicit width/left/top — panels keep only scrims and text.
4. **Export with `scripts/html_wrap_to_pdf.mjs`** (see Gotchas below for why plain `--print-to-pdf` isn't enough).
5. Compositional tweaks to an established design (move art, swap image structure) are faster done locally with screenshot iteration than another Claude Design round trip. Go back to Claude Design when the *client* needs to react to options.

## Full-bleed art covers — gate false-positives

G1/G2/G3 were written for flat-paper-color covers (MYM). On a full-bleed art cover:

- **G1** may report height 2626 vs your 2625: `make_template.py` rounds 0.125" bleed to 38 px and doubles it; true KDP height is trim+0.25" exactly (8.75" → 2625 px). Your file is right.
- **G2/G3** sample "paper color" from the bleed band — on dark art they sample the art and flag everything. Verify directly instead: barcode keepout std ≈ 0 (`np.std` over the plate region) and 0% near-white pixels in all four 38-px bleed bands. G4 (safe-margin text) remains trustworthy as-is.

## Deterministic text panels (back cover) — validated 2026-06-23 (Guide Abrégé)

For a **text-heavy back cover** (blurb + small photo + imprint), skip GPT Image entirely and compose the panel in **HTML/CSS rendered locally** — pixel-exact type, no AI text garble, instant iteration:

- Build `back.html` with `body{width:1800px;height:2700px}` (trim @300dpi), then render a pixel-exact PNG with Chrome **`--screenshot`** (NOT print-to-pdf):
  `Chrome --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1800,2700 --screenshot=back.png file://…/back.html`
- **Left-align the body copy.** Centered back-cover paragraphs read awkward; a left-aligned text block with a centered/left hero line looks like a real book.
- **Keep ALL content above the barcode keepout.** On the back panel the barcode box is lower-right ≈ `x:1125–1725, y:2265–2625` (panel coords; from `make_template.py` output, subtract the 38px bleed offset). Put ONLY the bottom-left imprint in the lower band; everything else (plate, repertoire line, body) must end above y≈2230. `compose_wrap --clear-barcode` **fills that box with paper color**, so anything you place there gets erased — a centered full-width line or a centered plate will get its right edge clipped.
- Type sizes @300dpi: body ≈ 47–49px (~11–11.5pt) reads well; <35px (~8pt) is too small for a back cover.

**Front from an existing flat cover image** (don't regenerate): `sips -z 2700 1800 cover.jpg --out front.png` to fit trim, then `compose_wrap … --bleed-px 38` extends the bleed (a solid cream/paper background extends cleanly).

**Env:** the image venv (see memory `reference_image_edit_gemini_gpt_recipe`) needs **`numpy`** for `alignment_check.py` (`pip install numpy`); `make_template.py`/`compose_wrap.py` run on Pillow alone.

## Scripts

- [`scripts/gen_openai.py`](scripts/gen_openai.py) — GPT Image 2 wrapper (needs `OPENAI_API_KEY`, requires verified org)
- [`scripts/make_template.py`](scripts/make_template.py) — generate synthetic KDP template PNG from trim+pages+paper+dpi
- [`scripts/compose_wrap.py`](scripts/compose_wrap.py) — Pillow wrap composer; pass `--bleed-px` and `--clear-barcode` for print-ready output
- [`scripts/alignment_check.py`](scripts/alignment_check.py) — G1-G4 compliance check, annotated diff PNG
- [`scripts/pipeline.py`](scripts/pipeline.py) — end-to-end: template → fit → compose → check
- [`scripts/html_wrap_to_pdf.mjs`](scripts/html_wrap_to_pdf.mjs) — HTML wrap artboard → single-page print-exact PDF (playwright-core via agent-browser; patches MediaBox to exact points)
- [`scripts/series_cover_builder.py`](scripts/series_cover_builder.py) — **Canonical multi-volume series cover engine (v2)**: deterministic JSON-manifest → print PDF (`pikepdf` `MediaBox`/`BleedBox`/`TrimBox`) + exact `300 DPI` PNG (`96 CSS px/in × 3.125`) + `--guides` proof overlay + `200×320` Amazon storefront thumbnail + `cover_qa.py` & DOM specs. Supports both `"framed-plate"` (Quarter-Cloth Hinge Overhang `+0.18"` + `1.15pt` brass fillet, Cream Rubricated Woodcut, Deep Forest Cloth) and `"full-bleed"` (literary full-bleed canvas with atmospheric top/bottom scrims), rotated vector spine (`>=79pp`), static CID TrueType `@font-face`, and high-visibility full-canvas back covers with optional structured `back_contents` showcase.
- [`scripts/verify_cover_dom.mjs`](scripts/verify_cover_dom.mjs) — **Live headless-Chrome DOM bounding-box verifier**: checks horizontal overflow (`scrollWidth <= clientWidth`), outer safe margins (`>=0.25"`), spine fold clearance (`>=0.0625"`), peer-block collisions, zero barcode keepout overlap, and zero guide-element leakage on print HTML.

## Known gotchas

- **HTML → print-exact PDF (2026-06-11):** build the artboard in 300-DPI pixels, then print via a CSS scale of 0.32 (300 → 96 css-dpi) inside a fixed-size clipping container — `transform: scale()` changes paint but NOT layout size, so without an `overflow: hidden` page container the wrap paginates into 3 pages. Chrome quantizes fractional-inch page sizes by ±0.48 pt (1/150") no matter how they're specified (`@page` in/px, or printToPDF paperWidth) — patch the `/MediaBox` bytes to the exact points afterward (same-length replacement keeps the xref valid). Both handled by `scripts/html_wrap_to_pdf.mjs`.

- **OpenAI org must be verified** to use `gpt-image-2`. Returns 403 otherwise; verify at `platform.openai.com/settings/organization/general`.
- **Python 3.9 compat** — scripts use `from __future__ import annotations` so `list[Path] | None` parses on the macOS system Python.
- **Don't `source` `.env` files with unquoted path values in a wrapper** — they break bash parsing. Use `grep + cut` to extract just `OPENAI_API_KEY`.
- **Spine typography at <128 px** is hard — auto-scale title/author by spine width ratio (0.42 / 0.24 worked for 115 px).
- **DPI check:** 1024×1536 panels at 6×9 trim = 170 DPI. KDP requires 300 DPI. Regenerate large for the print build; keep small files for review loops.

## Chrome-printed (HTML/CSS) cover lane — the inset box-shadow trap (2026-08-04)

When a wrap is built as HTML and printed via headless Chrome (the CLM `gen-6x9.py` lane):
**never use inset `box-shadow` for a recessed-window vignette over framed art.** Chrome's
print engine flattens inset-shadow blur into a full-coverage darkening layer — subtle on
screen, but the shipped PDF draws the painting ~45% dark in every real renderer
(QuickLook, Acrobat, poppler, and KDP's press). The trap: `pdfimages` shows the embedded
image intact, so the file "checks out" while printing dark. Diagnose by rasterizing with
`qlmanage -t` and comparing the plate zone's mean brightness against the source art.
Fix: build the vignette from four edge `linear-gradient` strips — gradients flatten
correctly. Working reference: `INNER_VIGNETTE` in
`CLM Publishing/design-full-pass-20260802/covers/gen-6x9.py`.
Related: ornament glyphs in cover type must exist in the font actually served — Chrome
falls back silently; the interior gate battery's `glyph-check.py` works on cover fonts too.

## Concept phase — real-painting comps (validated 2026-08-04, Ten Commitments)

Charlie's preferred wide-variety concept method before any generation:

1. **Real public-domain paintings beat AI paintings** for classical-art directions. Source from
   Wikimedia Commons — verify exact file titles via the Commons search API first (never guess),
   download via `Special:FilePath/<title>?width=1400`. Artists dead pre-1930 (Bierstadt,
   Friedrich, Homer, Church, Sorolla, Keith) are safe; faithful PD scans carry no new US
   copyright (Bridgeman v. Corel). Screen subject matter (Eakins/Sorolla swimmers are nudes).
2. **Text over paintings is set in HTML, not generated** — one HTML template per comp
   (full-bleed `background-size:cover` + gradient scrims top/bottom + the text stack), rendered
   with headless Chrome `--headless --screenshot --window-size=1000,1600`. Editable forever,
   zero AI text errors. Watch title overflow at display sizes — test-render and scale
   (Playfair 800 at 150px overflows 1000px width on "COMMITMENTS"; ~106px fits).
3. **AI generation (Gemini nano-banana / GPT Image 2) is for type-first directions only**
   (big-type, numeral, almanac). Prompt must pin ALL cover text verbatim and demand the
   subtitle at "at least one-quarter the height of the title letters" — default renders make
   subtitles illegibly small (Charlie: "The subtitle shouldn't be too small").
4. Deliver everything as one contact sheet + individual files for a single pick-session; build
   wraps only for finalists.

---

# Session learnings — 2026-09-01 (Ten Commitments, v12 → wrap v9)

A full front-panel and wrap build in Claude Design. Everything below is a rule that cost a pass to learn. Companion references: `../design/references/measured-type-fitting.md`, `../design/references/baked-raster-assets.md`, and `references/cover-design-principles.md` §9–11.

## Geometry

**Author the wrap at the front panel's dpi, not at 300.** 5×8 at **320 dpi** is 1600×2560 — exactly the approved panel — so the wrap is 10.895×8.25in = 3486×2640 and the front art drops in at 1:1 with no resampling. Choosing 300 out of habit forces a 0.9375 rescale of every fitted size and reopens the whole fitting question. Anything ≥300 is acceptable to KDP.

**Derive every offset from one formula; never hardcode a constant the formula could produce.** The solver carried `wrapWidth = 3286 + spine`, six pixels wrong (correct: `bleed + 1600 + spine + 1600 + bleed`), and hid it behind an early return when the spine equalled its default. That early return is the anti-pattern.

- Always publish; never special-case the default.
- Assert `front right edge == wrap width − bleed` at **two non-default page counts** before shipping a page-count control.
- Spine (cream) = pages × 0.0025in × dpi. 258pp = 0.645in = 206px at 320 dpi; 254pp = 0.634in = 203px.
- Expose page count as a tweak; re-solve wrap width, trim, spine, front left, front safe area, spine guides and spine strip from it. Keep the wrap labelled PROVISIONAL until the interior locks.

**Never put a colour break on a fold.** KDP allows the spine to shift up to 0.0625in in binding — 20px at 320 dpi, ~10% of a 206px spine. A navy spine between cream panels wraps a stripe onto a cover. Default to **one continuous sheet, spine included**. A contrasting spine is only legitimate if its ground carries ≥0.125in onto both panels past the folds, as a designed edge, shown and approved as its own scheme.

**Mirror schemes are clones, not re-authorings.** Build the alternate ground by cloning the approved wrap and applying a fixed swap list (ground image, ink colour, flourish gold). Geometry, type and fitted sizes then cannot drift. The swap list contains no blend-mode change — see the raster reference.

## Guides

Guides that misreport are worse than no guides.

- **`box-sizing: border-box` on every guide box.** A `width` plus a 3px dashed border in content-box overshoots by 6px, so the trim guide stops marking the trim.
- **Captions are outputs, not labels.** Write every printed number from the computed value in the same pass that positions the guide.
- **A caption's box is not its subject's dimension.** Give annotations a wide `white-space:nowrap` box centred on the thing they label (600px centred on the spine axis), never the label's own measure — at 206px the spine caption wrapped and `overflow:hidden` sliced off the inch measurement.
- Once a page carries two wraps, write captions with `querySelectorAll`, not `querySelector`.
- **Rotated spine strips must be `border-box`.** Set spine type as one horizontal strip (width = spine length, height = spine width) rotated 90°, items distributed with `space-between`. In content-box the padding hangs off both ends and the title clips at the head.
- **A keepout drawn only in the guides layer is decoration, not a constraint.** Every keepout must also exist as a layout constraint in the panel (cap the neighbouring block's width, or reserve the band as a real element), then verify by walking live text nodes with guides both on and off.

## Barcode composition and review/export separation

A blank keepout passing a collision check does not prove the back cover is balanced. Show a clearly labeled, actual-size white barcode placeholder in the **review overlay** from the first layout pass. Its rectangle and the layout constraint must come from the same binding-specific template geometry. Keep the placeholder absent from the upload artwork; verify no placeholder text, bars or box survives export. Inspect KDP's real barcode after upload.

Design the bio, portrait, imprint, genres and barcode as one lower-cover composition. Compare rectangular columns plus a bottom row against intentional text wrapping; do not force a narrow bio column beside the barcode merely to fill space. Reserve breathing room separately from the required keepout and judge the result at actual print scale.

Check **inter-block collisions** as well as panel bounds: a longer opening can push a divider into the bio without any element leaving the panel. Include rules, headings, paragraphs, portrait and visible logo ink. Recheck after every copy or font change. Transparent image padding and intentional clipping should be distinguished from visible-content overflow.

For justified copy, inspect penultimate lines for stretched word spacing and large no-wrap phrases. Adjust line breaks or measure before shrinking type; do not protect an entire institution name if that creates a text river. Preserve approved wording unless copy edits are authorized.

Prefer one canonical source with review guides switched on/off. Until that exists, compare review and upload sources to ensure only guide decoration differs. Record exact artifact, template inputs, upload receipt and preview evidence; label upload, preview approval and publication as separate states.

## Composition

**Spacing needs a hierarchy in both axes.** Use a shared panel grid and named spacing values, with smaller gaps within a group and larger gaps between groups. The earlier 48px module was one cover's solution, not a universal increment. Do not let layout mechanics collect leftover space into an accidental void. Allocate it deliberately among section gaps, text leading, artwork size and outer margins; intentional negative space is also valid when it supports the composition.

**Audit the finished visible panels, not just collision-free boxes.** On front and back separately, record left/right ink margins, text measures, top/bottom margins, and the clear gaps between major groups. Include the real-sized barcode in the review layer. Check for a crowded upper half paired with a loose footer, an isolated author line, unintended side-margin imbalance, and narrow bio columns beside unused width. Deliberate asymmetry can be appropriate. Measure visible ink as well as element boxes: transparent asset padding and font line boxes can disguise the actual gap. For hardcover, distinguish the full visible front from the flat board as described below. Transfer the design between bindings, then inspect each independently.

**Hardcover centering: record two geometries before making an optical judgment.** Use the exact printer template for the binding, trim, paper/ink choices, and final page count; record those inputs and the template version. Mark the front spine fold, the outer hinge boundary where the flat board begins, and the foreedge in one coordinate system, excluding the turn-in/wrap beyond the finished edges. Record both centerlines:

- **Full visible front:** front spine fold to foreedge, including the hinge. Its centerline is `(spine-fold x + foreedge x) / 2`.
- **Flat board:** outer hinge boundary to foreedge. Its centerline is `(hinge-boundary x + foreedge x) / 2`.

The [official KDP hardcover guide](https://kdp.amazon.com/en_US/help/topic/GDTKFJPNQCBTMRV6) describes the Amazon thumbnail crop using the spine edge and the top, outside, and bottom book edges. It gives a generic 0.4-inch hinge allowance and excludes text and barcodes from that area. It does **not** prescribe an optical center for the title. Do not convert that allowance into a universal automatic half-hinge offset. The two centerlines are geometric references; choosing the visually balanced position is a separate design judgment. For another printer, use that printer’s template: the [IngramSpark File Creation Guide](https://www.ingramspark.com/hubfs/downloads/file-creation-guide.pdf), “Cover Template Generator,” calls for its custom template with guides kept in their supplied positions. Never mix KDP and Ingram dimensions.

Before diagnosing a shift, confirm that the intended fonts have loaded, measure actual visible ink bounds as well as element boxes, check tracking and any trailing letter-spacing/whitespace compensation, and account for transparent padding in placed images. Validate the whole-front crop, the flat-board crop, the storefront thumbnail, and a physical proof; record any unavailable view as pending. Show both centerlines on review overlays and distinguish measured alignment from optical preference in the findings. If a shift is warranted, assess the title stack together—do not move “THE” alone merely because the full-front crop feels off.

**A spacing revision needs a before/after at the same scale.** Show the full panels plus an actual-print-size view and front thumbnail. Rebalance the measure and group gaps before reducing type; preserve approved copy and artwork. Passing safe-zone and barcode checks is necessary but does not establish a balanced composition. Record the template's visible-face and safe-area coordinates explicitly: a scaled artwork container is not the physical face. Measure the bottommost front-credit ink to the real safe bottom, and the bio/portrait ink to the barcode top; do not crop away unused printable space and then report balanced margins.

**Check what auto margins actually distribute.** Anchoring a block to the bottom and centring a divider between groups are different jobs. If an auto margin creates an unintended gap above the rule, replace that relationship with explicit group spacing. Decide where the available room belongs by reviewing the whole panel; do not automatically move it to the bottom.

**Use existing elements before adding filler.** In the September Ten Commitments pass, enlarging the numeral resolved the gap above the author. That is one option, alongside adjusting group positions, text measure or leading; it is not a requirement to grow art into every open area.

**Enlarging type changes the entire spacing budget.** Re-measure section gaps and footer clearance after a size or leading change. In the September pass, growing the back-cover lists collapsed the imprint's auto margin from 490px to 12px. Rebalance the surrounding groups before undoing a legibility improvement; retain headroom while copy is still provisional.

**Solve a keepout collision in the axis that has room.** The barcode keepout is 2.0×1.2in in a 5×8 panel — there is nearly always vertical room. Restack vertically before shrinking a mark; check the imprint mark's printed size in inches (legible at 1in or not on the cover).

**Always render the Amazon thumbnail beside the panel.** 200×320 is the actual buying condition and the only honest legibility test.

## Type

- Two families, not three. A lone sans element doing display work reads as "boring" because it belongs to nothing.
- **Never fake a condensed face with `transform: scaleX/scaleY`** — it destroys didone stroke contrast. Use a face that is narrow by design (Oranienbaum). "Make it taller without stretching" = tighten tracking → widen the fitted measure → change face.
- **Fit by font-size via a measured pass** (see `measured-type-fitting.md`): `data-fit-measure` column, `data-fit`, `data-fit-grow`, `data-fit-role`; measure with `offsetWidth`, band-check 0.5–1.5×, publish one stylesheet, retry until fonts are loaded, bake the result into the source literal.
- **Pin webfonts first**, licensed local faces as fallbacks, and state the substitution on the artwork. Fitted sizes are metric-specific: a machine-resolved face changes every line width and can push live text over the trim.
- Tracking in **em**, verified from computed px.
- **Darken the flourishes.** Rules at the same bright gold as gold artwork read as highlighter; struck ink (#8f6512 on cream, #c69a3c on navy) supports it.

## Copy is layout

- **Read the cover aloud in layout order before rearranging.** Moving the kicker above the title produced "A Health Maintenance Guide to / COMMITMENTS". The kicker and subtitle are one continuous sentence.
- **A list's character budget is the brief.** Items only read as a clean two-column list when each fits one line — ~29 characters at 41px in a 1368px column. When a list wraps, quote the budget back to the author rather than shrinking the type. (Ten Commitments: "I Eat Real Food", "I Learn & Live with Direction" were the author's fixes.)
- Ampersands and dropped serial commas on the widest line are typographic fixes, cover-only; the interior title page keeps the full form.

## Assets

- **Treat `mix-blend-mode`, `filter` and `mask` as unavailable in cover artwork.** Bake the asset (see `baked-raster-assets.md`). Transformed ancestors (rotated spine strip, scaled thumbnails) isolate blend modes silently.
- A logo on an opaque white ground is not a usable asset — knock white to alpha and save a versioned transparent PNG.
- **Don't flatten the client's artwork to fix a rendering tell.** Removing a CSS shadow and replacing the supplied image are two decisions. Do the first; offer the second.

## QA loop (cover_qa.py)

Render → `cover_qa` → inspect flagged cells → fix genuine collisions or accidental voids → re-run. Treat the 18% dead-space figure as a diagnostic, not an aesthetic pass/fail gate. Exclude reserved barcode space, bleed/hinge allowances and intentional margins from fill pressure. Never add ornament or texture solely to satisfy a whitespace metric.

```bash
python3 scripts/cover_qa.py \
  "/path/to/final-wrap-300.png" references/geometry-example-kitcarson.json \
  --out-json /private/tmp/cover-qa.json --out-overlay /private/tmp/cover-qa.png
```

The geometry example is the 80-pp, 6×9 Kit Carson build: `dpi: 300`, `bleed: 37.5`, `trim_w: 1800`, `trim_h: 2700`, `spine_w: 54.05`.

- **WHITESPACE**: 6×8 cells per back/front; reports contiguous low-ink regions and fill moves.
- **RESOLUTION**: effective placed-art PPI; under 250 fails and under 300 warns.
- **SPINE TEXT**: 6pt minimum cap height and 0.0625in fold margins; reports the legal maximum.
- **SEAM DETECTION**: warns on long, hard rectangular texture/mean-colour discontinuities.
- **BARCODE / SAFE ZONE**: barcode keepout must be blank; warns on text-like strokes near outer trim edges.
- **CONTRAST**: Otsu two-cluster WCAG ratio for supplied text boxes; under 4.5:1 warns.

Run at most about five iterations and log the numbers for every pass (dead-space percentages, PPI, spine size/type, barcode ink, seam boxes, and contrast). The Kit Carson log caught 5pt spine type on a 0.18in spine, 167 PPI art, a pasted paper-texture patch behind the subtitle/author, and empty back areas.

Use flagged whitespace cells to locate areas for visual review, not as instructions to fill them. Judge each region against the panel's hierarchy and functional reserves. If a gap is accidental, rebalance existing groups, text measure or art size; do not add texture, ornament or copy merely to occupy the cell.

## Process

- **Consolidate, never append.** The moment a panel needs a second override layer, rebuild it as one stylesheet.
- **A scheme the user has not seen is not an approved scheme.** State every ground-colour decision explicitly in the handback.
- **Reading a Claude Design project back through the DesignSync tool caps files at 256 KiB** — texture PNGs and hi-res logos come back truncated and corrupt (verified 9/01: four assets, all truncated to exactly 196,608 decoded bytes). Reuse local full-res copies where filenames match, let CSS `background: <color> url(...)` fall back to the flat colour for textures, and get the true print export directly from Claude Design. Never ship a truncated PNG.
- Rendering a `.dc.html` locally: strip the `<x-dc>`/`support.js` runtime, keep the inner section, and port `geometry()` + `fitTitles()` as plain JS (they are plain DOM code) — then headless Chrome `--screenshot` at the wrap's exact pixel size.

## Local patches that were faster than a design round-trip (2026-09-02)

- **Drop a praise block for an uploadable wrap:** regex out the praise header + blurb container + "provisional" footer from the local render HTML and re-screenshot; the imprint's `margin-top:auto` absorbs the space. Rebuild when real blurbs arrive.
- **Bake logo alpha in Python** when the design project's transparent asset is unreachable: upscale 3×, `alpha = min(255, (255 − min(r,g,b)) × 1.35)` per pixel, save `-transparent-v1.png`, place with no blend mode. Fixed the white box behind the MBHP mark on navy.
- **Mirror scheme by swap list in `sed`:** ground `#f7f0dd`→`#082c62`, ink `#082c62`→`#f7f0dd`, flourish `#8f6512`→`#c69a3c`, category rgba to cream — the design session's own list; geometry and fitted sizes cannot drift.

## Before any cover goes to KDP (Ray Peat, Oct–Nov 2026)

Four breakages from one book, each cheap to prevent:

- **Show Charlie the exact image prompt and every reference image** before generating a set. He asked for this on the Peat tiger (28 Oct), and the simple two-sentence prompt with real Blake references beat the elaborate reference "rig".
- **Resolution check on the front art:** at least 300 dpi at the printed size (6×9 front needs ~1800×2700 px). The uploaded Peat front was 1024×1536. `cover_qa.py` reports PPI; read it.
- **Paperback and hardcover share one front.** When the front art changes, rebuild both wraps in the same pass; the Peat hardcover was left on the old tiger, and its `make-wraps.mjs` still rebuilt the old art.
- **Re-spine on every page-count change** (370 → 364 → 348 on Peat; formula in `design-to-book`), and look at the finished PDF yourself before upload: Charlie called the uploaded wrap "totally hideous", which a look would have caught.

## Multi-volume series cover typesetting (`series_cover_builder.py` + `verify_cover_dom.mjs`, 2026-11-11)

For fine-press reprint libraries and multi-volume series (e.g., *CLM Solidarism & Guild Library*), skip ad-hoc per-book HTML scripts and build from a declarative `cover-manifest.json` via `scripts/series_cover_builder.py`:

1. **Quarter-Cloth Hinge Overhang vs. Continuous Sheet:** Never stop a contrasting spine color on the fold (`x = bleed + trim_w + spine_w`). Either run one continuous sheet (`cream-woodcut` / `forest-monumental`), OR use the `quarter-cloth` binding mode, which extends the `#1C231D` spine cloth `+0.18 in` (`> 0.125 in` KDP fold shift) onto the cream front board and finishes the edge with a `1.1pt` `#A08C57` brass fillet rule, shifting the front optical centerline to the visible cream board.
2. **100% Static CID TrueType (`0` Type 3, `0` `.woff2` subsets):** Serve full static `.ttf` instances (`Cormorant Garamond`, `EB Garamond`, `Cabin`) in `@font-face` and draw stars/diamonds/fillets as inline `<svg>`. Never place decorative rectangular border frames around the back cover, where they collide with the `2.0" × 1.2"` barcode keepout and trigger `cover_qa.py` `SEAM DETECTION`; keep Chiswick/Oxford architectural frames strictly on the front board.
3. **Native 300-DPI Chrome raster (`deviceScaleFactor: 3.125`):** In headless Chromium, `1in == 96 CSS px`, so `deviceScaleFactor: 3.125` renders `96 × 3.125 = 300.000 DPI` directly from inch coordinates without a `0.32` CSS `transform: scale()` wrapper. Stamp exact `/MediaBox`, `/BleedBox`, and `/TrimBox` (`inset 9.00pt`) with `pikepdf`.
4. **Dual gate battery (`verify_cover_dom.mjs` + `cover_qa.py`):** Run `node scripts/verify_cover_dom.mjs <slug>-wrap.html <slug>-dom-spec.json` (live DOM overflow, safe-margin, `0.0625"` spine-fold, inter-block overlap, and barcode collision check) alongside `python3 scripts/cover_qa.py` and `pdffonts` / `pdfimages -list` before showing concepts.

## Pocket series covers: spacing and pacing rules (CLM, 20 Nov 2026)

Learned on *A Social Creed* and *The Alternative* (4.25 × 6.87 in). Charlie called a first pass "really pretty ugly" and asked for these rules to become standard (20 Nov 2026). Reference generator: `CLM Publishing/mcnabb/editions/a-social-creed/book/cover/gen-pocket.py`, cloned for Belloc at `belloc/editions/the-alternative/book/cover/`.

- **Render every pass twice: once clean, once with guides.** The guides view draws trim, the 0.25 in safe area, spine, the barcode keepout, and a labeled box for each element. Charlie asks to "see it with the bounding boxes"; the generator's `--guides` flag produces it. Send both.
- **The front is a vertical grid, not hand placement.** Use fixed top and bottom padding (0.42 in at pocket trim) and one named gap between groups (title → subtitle 0.1 in; subtitle → art and art → author 0.3 in each). The art absorbs the leftover height: size it in the browser after fonts and image load, so the gaps stay equal whatever the title length.
- **Fit the title in the browser before the PDF is taken.** After `document.fonts.ready`, scale the font so the widest line meets a target width, then print with Playwright (`waitForFunction`), not `--print-to-pdf`, which snapshots before the fit runs. Give each line its own relative size (`em`) to weight the words: "A SOCIAL" at 0.62 above a full-width "CREED". A leading article such as "the" goes small, italic and lowercase above the main word, never full-size caps on its own line.
- **The back is a fixed-height flex column**, running from the top pad to 0.14 in above the barcode keepout, with `justify-content: space-between`. The groups (praise, rule, body, contents, closing quote) then share the space evenly. **Assert it in the generator:** fail the build if any back text or the URL enters the keepout.
- **Label every block of quotes.** Testimonials sit under a heading that says what they are ("IN PRAISE OF FR. VINCENT McNABB"). Every quotation carries an attribution, including the author's own closing line.
- **No outer frame around art that has its own frame.** Re-impress the art straightened and with its own rule complete on all four sides. Deskew with a projection-variance search before re-inking: 0.5° was enough to read as crooked.
- **Line art on cream:** convert to ink-on-transparent (alpha = 255 − luminance, ink #1C231D) so it prints on the board, not as a white box. Remove isolated specks after thresholding.
- **Give the subtitle real size.** 17 pt at pocket trim; 14.6 pt read as too small.
- **Group by proximity, then measure the ink.** Equal gaps everywhere read as "weird" (Charlie, 21 Nov 2026): the eye cannot tell which lines belong together. Target visible gaps at pocket trim: title lines ~0.13 in (caps line-height ~0.8), title → subtitle ~0.25 in, ~0.45 in either side of the art, and the bottom margin equal to or deeper than the top (0.55 in). Measure the gaps from the rendered PNG's ink rows, not from element boxes: line boxes add hidden leading.
