# Gutenberg / public-domain reissue variant (validated 2026-07-10, Keeping One Cow)

Rules earned converting a Project Gutenberg HTML book (pg68093, Orange Judd 1880) into a
polished 5×8 KDP reissue: `publishing/keeping-one-cow/book/` is the reference implementation
(converter → manuscript.md → rethread → Paged.js, same engine as the main skill). Read this
BEFORE any "reprint a classic from Gutenberg/archive.org" job.

## The ingestion pipeline (run order — clone keeping-one-cow/book, don't rebuild)

1. **Stage source**: unzip the PG `-h` bundle into `<project>/source/` (HTML + images/).
   Inventory first: headings map, table count, every `figcenter` (anchors/widths/captions),
   word count → trim + page estimate. Spot the front-matter index trap (below) NOW.
2. **Spawn the research agent early, in the background** (publication history, contest/editor
   provenance, era context, modern lineage → `research/` folder with SOURCES.md). It runs
   while you build; its findings feed the publisher's note. Require "UNVERIFIED:" flags and
   verify its claims against the source text before printing them (one flagged a chapter
   "unverified" that was plainly in the book).
3. **Adapt `src/convert_gutenberg.py`** → `content/manuscript.md` + `index-data.json`
   (marker vocabulary is documented in the script header). Re-run after every converter fix —
   it's deterministic.
4. **`npm run images`** (`src/process_images.py`) — percentile-level + upscale every engraving.
   Read 2–3 PNGs to verify restoration before building the book.
5. **Write `content/publishers-note.md`** from the research (verified claims only).
6. **`npm run flow`** — converges interior folios (index/cross-ref remap), toggles parity pads,
   merges with pdfunite, sanity-checks embedded image count.
7. **Proof like a designer**: pdftoppm the title page, TOC, one opener, every table shape,
   a plate, the footnote page, the index — and READ them. Then the automated sweeps: blank
   scan, hyphen-at-turn scan, image-count audit. Expect 2–3 rule-level iterations with the
   user; encode each of their corrections as a RULE (CSS/rethread), never a per-page nudge.
8. **Cover** (see cover sections below) → `kdp-cover-wrap` for the wrap once page count is final.

## Source conversion (HTML → manuscript)

- **Convert with a deterministic script, never by hand** (`src/convert_gutenberg.py` pattern):
  PG's ebookmaker HTML is machine-generated and regular. Slice between `*** START/END OF THE
  PROJECT GUTENBERG` markers. Blocks don't nest across categories, but `div.chapter`,
  `div.figcenter`, `div.poetry-container`, `div.footnotes` DO nest internally — walk with a
  balanced-div consumer, not one big regex.
- **PG curly quotes are already clean** — don't run straight→curly conversion; you'll corrupt them.
  Unescape entities in text, re-escape at rethread.
- **The front "TABLE OF CONTENTS" may actually be an alphabetical subject INDEX** keyed to the
  original pagination (common in period handbooks). Those page numbers die in a re-layout.
  Treatment that works: build a real chapter TOC for the front, move the index to the BACK,
  and REMAP its references to the new pagination (below). Say so on the copyright page or in
  a publisher's note.
- **Preserve original page anchors as invisible in-flow spans.** Every `<span class="pagenum">`
  becomes `<span class="opg" id="Page_N"></span>` in the rethreaded HTML. The pdf.mjs
  extract-all-ids pass (`el.closest('.pagedjs_page').dataset.pageNumber`) then gives you
  old-page → new-folio for free, and the index/cross-refs rebuild against real pages.
- **Page markers hide inside chapter-opener divs, figure divs, and table cells.** A converter
  that only reads paragraphs silently loses them (17 of 124 lost on first pass). Sweep EVERY
  block type for pagenum spans and re-emit them.
- **Never leave an opg anchor trailing a forced-break element (blank-page trap, found
  2026-07-17).** A full-page plate with `break-after: page` shoves ANY following node — even a
  zero-size invisible `<span class="opg">` — onto a fresh page, which still carries the chapter's
  running head + folio: a "blank" page with a header, and the remapped index then points AT the
  blank. Every chapter-final plate does this. Fix at rethread write-time: regex-fold trailing
  `.opg` spans INSIDE the preceding `figure.plate` (see keeping-one-cow `src/rethread.mjs`);
  the anchor then resolves to the plate's own page, which is also more correct. Verify with a
  per-page pdftotext sweep: any page whose extracted text is only the running head + folio is
  this bug.
- **In-book page cross-references** ("see page 23", a plates list) → same remap: emit a
  `{{pg:anchorId}}` placeholder, resolve from folios.json at rethread.
- **Anthology structure**: `div.chapter` often holds h2 title + `<br>`-separated subtitle +
  `p.center` byline. Promote all three (title / `@SUB` / `@BYLINE`) — contributor bylines are
  a design feature (opener byline + TOC sub-line), not noise.
- **Uncaptioned `figcenter` ≠ decorative.** Classify manually: small uncaptioned cuts =
  tailpieces (in-column, ~45% width, `break-inside:avoid` — avoids parity blanks); a wide
  uncaptioned image may be a meaningful diagram (here: a crop-rotation plot) → full figure.
  Use the source `width:` style px as the size hint (700px scan ≈ full measure).

## Index / folio convergence

- **Interior text depends on its own pagination** (index numbers, plate-list page refs), so
  render-interior → write folios → rethread → re-render **until the anchor map is stable**
  (converges in 2–3 passes when index + plate list sit at the BACK; earlier pages can't shift).
- **Filter Paged.js junk ids**: the extract-all-`[id]` pass also captures Paged's own
  `page-N` page-div ids — drop `/^page-\d+$/` or folios.json fills with garbage.
- **Index ref labels can be ranges with multiple hyphens** ("64-77", "126-127-128"): extract
  ALL numbers, map each anchor, dedupe adjacent equal folios, re-join with –. Cross-refs
  ("Barn—See Stable") pass through untouched.
- **Total parity needs BOTH pads**: front-odd pad (existing `frontPad`) AND an interior-odd
  pad (`interiorPad` → trailing `.pg-blank`), or 14+177=191 ships odd.

## Period design details that worked

- **True page-bottom footnotes work via Paged.js `float: footnote`**: replace the mark in the
  body text with an inline `<span class="fn">note text</span>` at the reference point (rethread
  collects `@FOOTNOTE` bodies per section and welds them into the paragraph HTML); style
  `::footnote-call` / `::footnote-marker` with `counter(footnote)`. Two gotchas: (1) scope the
  footnote-area rule with `.pagedjs_footnote_area:has(.fn)` — a bare `.pagedjs_footnote_area`
  border prints a stray rule at the bottom of EVERY page; (2) keep area padding/margins minimal
  (~3pt): Paged.js reserves space for the note content only, so added area margins overflow the
  note into the bottom margin/folio. An in-flow styled note div mid-page reads as an error —
  Charlie rejected it on sight.
- **Full-page plates**: `figure.plate { break-before: page; break-after: page; height: <page
  area>; display:flex; flex-direction:column; justify-content:center; }` — vertically centered,
  "makes full use of the page." Same flex-centering for the frontispiece bare page.
- **Parity pads (BOTH front and interior) must TOGGLE, not just add**: content parity flips as
  design changes reflow the book; `if (pages odd) pad = !pad` then rebuild — an add-only flag
  strands the book odd when content later shrinks or is reordered (the front pad was one-way and
  broke the moment the front matter was re-sequenced; make it symmetric with the interior).

### Front-matter architecture + pagination discipline (validated 2026-07-11, Charlie's proof pass)

- **Reissue front-matter order that reads right**: half-title (recto) · copyright + ISBN (verso,
  on the half-title's back — a real convention, and it frees the title-page verso) · title page
  (recto) · **contents as a two-page SPREAD** · Publisher's Note · Announcement · Introduction ·
  **frontispiece (verso) facing Chapter 1**. A frontispiece is the plate facing the title page by
  definition, but for a subject cut (not an author portrait) placing it to face the opening of
  Chapter 1 is common and stronger — the image introduces the *text*, not the title.
- **Frontispiece across the front/interior PDF merge**: front is its own roman-folio PDF merged
  before the arabic interior. To make the frontispiece face Chapter 1 (interior p1, recto), it must
  be the LAST front page on a VERSO → front total must be even → **the parity blank goes BEFORE the
  frontispiece** (not trailing), so toggling the pad keeps the frontispiece on a verso either way.
- **Every chapter opens recto**: `section.chapter { break-before: right; }`. This trades random
  blanks for intentional chapter-facing blank versos (the correct convention) and costs ~1 page per
  chapter — rebuild the cover for the new spine after (page count jumps noticeably).
- **Short bylineless interstitial note** (e.g. a one-page "stable-tie" filler between two essays):
  give it `chapter-flow` → `break-before: page` (its own clean page, folio lands true) AND
  `section.chapter-flow + section.chapter { break-before: page; }` so the *next* real essay comes
  right after it instead of jumping to the next recto (which would strand a blank). The following
  essay then legitimately opens on a verso — the one sanctioned exception to recto-opening.
- **Folio anchor rides the `<header>`, not the `<section>` box**: TOC page numbers come from the
  page of the id'd element; a section box can begin at the bottom of the *previous* page (esp. a
  flow section) and report one low. Put `id` on `header.ch-open` where the title actually renders.
- **Genuinely small/tall source cuts** (source-width hint ≤200px, e.g. a 300×800 rope diagram):
  size by HEIGHT — `figure.fig.fig-narrow { min-width:0 } img { max-height:~2.3in; width:auto }` —
  or the `min-width` forces it wide, blows it up tall, and it claims a lonely full page. And the
  figure-width divisor (`px / N`) is the master "how full-page do plans read" knob — dropping N
  (700→570) widens every stable plan toward the measure without touching the full-page plates.
- **Contents spread**: open it on a verso (`.pg-toc { break-before: left }`), bind each title to
  its byline in one `break-inside: avoid` wrapper (else the byline widows to the next column/page),
  and put the inter-entry space on that wrapper, not the inner `<p>`.
- **More air after tables**: bump the `.ledger` bottom margin (~0.28in) and the welded-unit
  `margin-bottom` (~0.24in) — period ledgers otherwise butt straight into the next paragraph.

- **Old Standard TT (fontsource woff2) is the 1880s face** — Scotch Modern revival; body
  ~10.6/14.4pt justified. Centered small-caps subheads, thick-thin rule devices (pure CSS —
  never dingbat glyphs like 🙠: they tofu or render color emoji in print).
- **Running heads: folio BOTTOM-CENTER, head alone in `@top-center`** (final doctrine after a
  corner-box detour Charlie rejected — corner folios sit visibly high/outside). With
  `@top-left`/`@top-right` left EMPTY, Paged.js gives top-center the full measure; when those
  side boxes are in play the center box shrinks to ~1.9in on a 5in trim and heads wrap at ~28
  characters. Long titles still need a short-form map, set via a hidden in-flow
  `<span class="rh">` carrying `string-set` (height:0; overflow:hidden; font-size:1px;
  color:transparent — `display:none` would not fire). Strip trailing periods from running-head
  strings and keep verso/recto the same size/style (small-caps, title-case content — an
  ALL-CAPS content string defeats `font-variant: small-caps`).
- **Ledger/account tables** (period Dr./Cr. money tables): pass the source `<table>` HTML
  through raw with classes (`tdr` right, `tdc` center, `lp` italic-right label, `total`
  top-rule, `db` double rule, `ditto` marks). `white-space:nowrap` on amount cells.
  House rule (Charlie): **tables never break across pages** — so absorb the side effects:
  (1) WELD short colon lead-ins (≤130 chars ending `:`) to their table in one
  `break-inside:avoid` unit, or the lead-in strands at a page bottom; (2) **multi-part
  ledgers (interior `<th>` rows: Dr./Cr., Expenses/Returns) become SIBLING tables split at
  the part headers** — Paged.js will NOT fragment a table that fits on one page (row-level
  `break-after:avoid` hints and per-part `<tbody break-inside:avoid>` groups both just push
  the whole table; sibling divs fragment correctly, and part alignment drift is minor since
  the money columns dominate); (3) accept up-to-~1in-short pages before big unbreakable
  blocks — and MEASURE an apparent gap against the text area before chasing it (the bottom
  margin makes gaps look ~0.6in bigger in page proofs).
- **Clamp `th colspan` to the real column count** (max `<td>`s in any row). PG tables carry
  colspans wider than the grid; the phantom columns steal width from the description column.
  For genuinely 5+-column tables add a `.wide` class → drop ~0.4pt and tighten padding.
- **Engraving restoration** (scan JPGs → print PNGs): grayscale → per-image percentile levels
  (black = p0.5 − 4, white = p88 — paper sits ~247, ink ~20-60) → 2× Lanczos upscale → PNG
  (re-encoding to JPEG adds fresh haze). 700px-wide Gutenberg scans ≈ 200dpi at a 3.7in
  measure — acceptable for wood-engraved line art, note it in the delivery.
- **Original title page is reproducible as pure type** + the publisher's device (small logo
  image cleaned like the plates). Reproduce imprint and copyright entry verbatim; add one
  new-matter paragraph (this edition © year) under it.
- **Publisher's note discipline**: research first (prize contests, editors, context), verify
  against the BOOK ITSELF before trusting secondary flags — a researcher marked a chapter
  "unverified" that was plainly in the source text. Frame modern-lineage claims as tradition,
  not citation, unless an acknowledgment is documented.

## Cover (period-faithful via image gen)

- Victorian cloth-binding covers regenerate remarkably well with Nano Banana Pro
  (`gemini-3-pro-image-preview`, REST recipe in [[reference_gemini_imagegen_rest]]): STYLE
  block = "1880s publisher's binding translated to dark ink on light paper, nested-rule frame,
  scrollwork corners, arched letterpress title"; CONTENT block = exact short all-caps text
  lines ("Spelling must be exact"). Short caps titles come out letter-perfect.
- Generations arrive as *photographed objects* (page-stack edges, corner shadows) — crop
  ~3.5% inset past the physical edge, then center-crop to the exact trim ratio (2:3 gen →
  5:8 trim) and resize to 300dpi (1500×2400 for 5×8).

## Cover, plan C: the book's OWN engravings (validated 2026-07-11 — Charlie's final pick)

The most faithful, fully-deterministic cover: compose it from a restored interior engraving.
Build like the interior — an HTML file + headless-Chrome screenshot, zero AI tokens per rebuild
(`cover/engraving/cover-final.html` in the reference impl: `sed` the `<img src>`, screenshot at
`--window-size=1500,2400` for a 5×8 @ 300dpi front). Reproduce the period title page in the book
face (Old Standard), keep the original imprint as a relic. Layout rules Charlie converged on:
**no thick rule under the title** (a delicate florette `&#10086;` or nothing), **stacked
multi-line subtitle**, a large medallion (circular cut in a double-ring border) or framed plate,
diamond corner ornaments, generous cream margins.

### Upscaling low-res engravings — Gemini restore, NOT photo super-resolution

Gutenberg engraving scans are tiny (pg68093 = **400×400px**), too soft to enlarge on a cover.
- **Photo SR models destroy line art.** fal `esrgan` / `RealESRGAN_x4plus` crushes fine
  parallel-line hatching into harsh black blobs — it's trained on photos, not wood engravings.
  Never use it on hatched/engraved art.
- **Gemini image-to-image restores them faithfully.** `gemini-3-pro-image-preview`
  ([[reference_gemini_imagegen_rest]]) with an inlineData image + prompt: "recreate as a clean,
  high-resolution 19th-century wood engraving in the SAME composition/subjects/framing/pose, fine
  parallel-line hatching, pure black ink on white, no grey wash, no gradients; only increase
  resolution and sharpen the linework." Returns a print-sharp 1024² that preserves every element —
  it redraws in-style rather than inventing. Verify by eye against the source (it's a redraw, so a
  purist facsimile wants the real scan instead).
- **Non-generative purist path**: the original high-res book scan lives on archive.org
  (find the identifier via `advancedsearch.php?q=title:(...)`; pg68093 = `keepingonecowbei00newyrich`,
  an 83MB `_jp2.zip` / 169MB `_raw_jp2.zip`). Pull the plate page, crop the cut — real ink at high DPI.

### Composing the cover — CSS `multiply`, engraved-frame generation, full wrap (validated 2026-07-11)

- **"Melt the engraving into the cream" = `mix-blend-mode: multiply`** on the `<img>`, NOT an alpha
  knockout. White paper → the cream page shows through, black ink stays. One CSS line does what a
  PIL white→transparent pass does, and it's exact when the page bg is a flat cream. Same trick drops
  a black-on-white generated border/wreath onto the cover with no matte.
- **Generate period frames/ornaments with Gemini** (black line on flat white, then multiply-blend):
  a rectangular engraved border, corner pieces. Constrain the prompt ("THIN engraved double-rule
  border, compact flourish ONLY at each corner, straight plain sides, enormous empty white center")
  or scrollwork eats the layout. Then **two mandatory post-passes on every generated asset**:
  (1) **crop to the ink bbox** — gen'd art ships with fat internal white padding (~50px on 848px =
  ~90px at cover scale), so positioning the PNG edge leaves the frame floating ~0.4in inside trim;
  (2) **normalize background to pure white** (levels: ≥235→255) — gen'd "white" is near-white, and
  under multiply it tints the cream, showing seams against any true-white region. Position the INK
  relative to trim (~0.2in inside), never the PNG edge.
- **Promote the long Victorian subtitle** ("Management of a Single Milch Cow") to near-title size when
  the author asks — it becomes a second headline; break it onto 2 lines; keep the "Being the
  experience of…" lead-in as a small-caps line above it.
- **Full wrap is one wide HTML canvas** screenshotted at the KDP pixel size — don't stitch panels.
  Math (5×8, cream): spine = pages × 0.0025in; full = bleed(.125) + trim_w + spine + trim_w + bleed
  wide × trim_h + 2×bleed tall; ×300dpi. 206pp → 0.515in spine → **3230 × 2475 px**. Lay out three
  absolutely-positioned panels (back left / spine center / front right); reuse the finished front PNG
  as the front panel and let the shared cream bg fill the bleed seamlessly. Spine text `rotate(90deg)`
  (US reads top→down). Back = epigraph + blurb + a restored roundel. **NEVER draw a barcode box or ISBN
  placeholder** — KDP stamps its own white-backed barcode over the art. Its zone: **2×1.2in with the
  right edge 0.25in from the spine fold, bottom edge 0.25in above bottom trim** (back panel, lower
  spine-side). Keep that zone plain background — if a frame's corner ornament reaches into it, erase
  the ornament (keep the rules; redraw any nicked rule straight through). Reference impl:
  `cover/engraving/{cover-v4.html,wrap.html}` + `assets/border2-back.png`.

### Back-cover spacing — the industry-standard grammar (validated 2026-07-11)

All px are on a 300dpi 1500×2400 panel (5×8 trim). The art is margin discipline, not type size.

- **Side margins are the fix, not bigger type.** Text column inset **~250px per side (≈17%)**
  inside the frame. When a back cover looks wrong, add side margin and SHRINK the body first.
- **One-line epigraph.** Bring the opening quote DOWN (~280px from panel top, clear of the frame's
  corner flourishes) and size it so it fits on ONE line (`white-space:nowrap`, shrink font until it
  fits — 43px worked for a 44-char line). A one-line epigraph reads as a headline; a wrapped one
  reads as a paragraph.
- **Body smaller than instinct**: blurb 32px/1.5 justified with 1.2em indents (period register);
  praise quotes 30px italic; attributions 25px small-caps; contributors 24px small-caps `nowrap`.
- **The full stack, top→bottom**: epigraph → attribution → short rule → 2-para blurb → shorter rule
  → praise quotes (each with —small-caps attribution) → contributors roster → **roundel device** →
  italic modern-edition note. The device sits BETWEEN the period matter and the modern note — it
  separates the 1880 voice from ours.
- **No verified external praise? Mine the book's own front matter.** Period publishers' announcements
  read exactly like blurbs ("the reader's interest is sustained to the last." —The Publishers'
  Announcement, 1880) and the contributor roster (names + institutions) is verified authority. Never
  invent reviews; attribute in-book quotes honestly (—The Introduction).
- **Use ALL the blank space — the bottom band.** Left of the barcode zone is where trade paperbacks
  put the **publisher device + category lines**: a compact row (`logo 88px` + two small-caps 23px
  category lines, `nowrap` — SHORTEN the wording rather than let it wrap). Keep the block's right
  edge clear of the barcode's x-range OR fully above/below its y-range, and above the border art
  (`bottom:~255px`). Categories in industry style: "Agriculture · Home Dairy / Sustainable Living".
- **The barcode zone is the floor.** KDP's stamp zone (2×1.2in, 0.25in off spine fold + bottom
  trim → on a 1500×2400 panel: x 825–1425, y 1965–2325) caps the content column; budget the stack
  against its top edge BEFORE rendering. **Verify, don't eyeball**: script an overlay that draws
  trim / safe (0.25in) / barcode-zone guides on the rendered wrap and LOOK — the KDP previewer's
  dotted lines are exactly these, and hitting them in the previewer means a re-upload round-trip.
- **Spine gets the subtitle, publisher device at the foot**: main rotated line = TITLE bold +
  ornament + subtitle italic; publisher **device** (not text) small at the spine foot. The ornament
  between title and subtitle can be a **small circular cropped engraving** (e.g. a cow-head roundel,
  `~56px`, `border-radius:50%; object-fit:cover; mix-blend-mode:multiply; background:<cream>`) — put
  the `<img>` INSIDE the `rotate(90deg)` `.spine-text` flex and it rotates with the text for free (no
  per-image transform). A restored cut beats a glyph dingbat. Title top, publisher foot = trade convention.
- **Micro-adjust cheaply — the render is zero-token, so iterate freely.** Two recurring tweaks:
  (1) **Center a decorative rule between two text blocks** by equalizing *effective* gaps, not the
  rule's own margins: gap-above = preceding block's `margin-bottom` + rule `margin-top`; gap-below =
  rule `margin-bottom` + following block's `margin-top`. Set the rule's asymmetric margins so the two
  sums match (here `.brule.sm { margin:8px 0 22px }` balanced a 20px-above / 6px-below neighbourhood).
  (2) To move any element "higher/lower a little," nudge a single `top`/`margin` value ~40–80px and
  re-screenshot — don't rebuild. Crop the changed region (PIL) for a fast close-up check.

- **Listing copy in period register + a modern-edition flourish**: write the blurb old-school (lead
  with a line from the book — here the Introduction's "There are books on cows, but none on one cow"),
  then a clearly-marked "About this new edition" paragraph that states what was updated (reset type,
  restored engravings, re-keyed index) and what was NOT (the writers' words/prices/wisdom). Full KDP
  field set (author-field handling for a "Various" compilation, keywords riding the live "family cow /
  house cow" demand, BISAC, pricing off KDP print cost) in `amazon-listing-package-YYYYMMDD.md`.

## Cover, plan B: classic-painting art + playground picker (validated 2026-07-11)

When the user wants real period art instead of generated pastiche ("find classic paintings
with a single cow"), the working pipeline:

- **Hunt via the Wikimedia Commons API, not page scraping**: `action=query&generator=search&
  gsrsearch=<query> filetype:bitmap&gsrnamespace=6&prop=imageinfo&iiprop=url|size|extmetadata&
  iiurlwidth=1400` returns direct thumb URLs + object metadata in one call. Full recipe:
  [[reference_wikimedia_commons_api_image_hunt]]. Commons 429s bursts even at thumb sizes —
  space downloads ~10s with backoff, and spread load across the unthrottled museum APIs
  (Met open access, AIC IIIF, SMK) for half the set.
- **NEVER trust search hits sight-unseen** — Read every downloaded image. A "Van Gogh koe"
  query returned *The Bedroom*; a Potter query returned a herd scene with skinny-dippers.
  Titles from `extmetadata.ObjectName` carry wikidata `QS:` cruft — strip it.
- **Manifest-first**: every candidate gets `{file,title,artist,year,source,note}` from the
  source page, never fabricated; "n.d." when the source gives none.
- **Picker = a playground** (`cover/build_playground.py` in the reference impl): gallery +
  live 5×8 cover preview with layout treatments (cream bands / framed plate / full-bleed
  overlay / title-at-base), crop-focus slider, Copy-pick prompt. Embed the manifest INLINE
  in the generated HTML (file:// blocks fetch) and reference images by relative path.
  Natively-vertical canvases are gold — flag them in the notes.
- **Delegating the hunt to a subagent**: require incremental writes (files land as found,
  manifest last) and give it an output path the main session will NOT write to — this
  session's agent went 10 silent minutes with zero files (all research, no downloads), the
  main session took over via the API in ~2 minutes, and the agent's late delivery then
  overwrote the main session's manifest. Same-folder collision is the avoidable half of
  that failure.
