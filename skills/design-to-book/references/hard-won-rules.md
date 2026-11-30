# Hard-won rules (typography, layout, pagination)

Accumulated production rules from real books (OLR, Guide Abrégé, RPD, Intuitive Shepherd, Hamerton-Kelly, Cross & Plough, Ten Commitments). Merged 2026-07-01 from the home-dir skill copy (`~/.claude/skills/design-to-book`, preserved at `design-to-book.merged-into-root-20260701`). Some overlap the SKILL.md gotchas — kept here in full because the phrasing carries detail. **Do not relearn these.**

## Rendering engine

- **Headless Chrome renders `@page` margin boxes** (running heads + folios via literal content
  + `counter(page)`) — no Prince/Paged.js needed for a basic book. But native Chrome does NOT
  do page-group `:first` (headless chapter openers), `break-before:right`, or
  `counter-reset: page` — a full book (per-chapter verso heads, recto part openers,
  roman→arabic folio restart) needs the **Paged.js print path**:
  `playwright-core` drives Chrome, waits for `window.__pagedDone` (set in `PagedConfig.after`),
  then `page.pdf()`. Plain `--print-to-pdf --virtual-time-budget` truncates mid-pagination with NO error.
- **Paged.js print path gotchas:** (1) inline the CSS into the HTML — Paged.js re-fetches
  `<link>` stylesheets with fetch(), which file:// blocks (silent ProgressEvent, 1-page PDF);
  (2) ONE `string-set` rule per string name — a second rule for the same name silently replaces
  the first's selector (running heads go blank); combine selectors instead;
  (3) front matter (roman) and interior (arabic) as separate documents merged at the end
  beats `counter-reset: page` (off-by-N in Paged.js) — and lets you extract REAL TOC folios from
  the interior render's `data-page-number` attributes, then rebuild the front matter once;
  (4) **Paged.js does NOT discard `margin-top` at the top of a page** — a crosshead that falls at a
  page top keeps its full space-above (looks like a stray gap under the running head). Bookwork rule:
  that space is discarded. Fix with a handler registered after the polyfill: `afterPageLayout` →
  if the page's first rendered block is the head, `style.marginTop='0'` (safe: runs before the next
  page lays out, page count stable). Then scan the PDF per page (pdftotext) for heads that are the
  LAST line of a page — `break-after: avoid` on heads handles most, but verify, don't trust.
- **MERGE WITH `pdfunite` (or `qpdf --pages`), NEVER Ghostscript `-sDEVICE=pdfwrite`.** gs
  *re-distills* the inputs into a new PDF and **silently drops embedded image XObjects** (logos,
  QR codes, cover art) on some runs — the standalone part-PDFs keep their images, the merged file
  loses them, and a poppler proof of the *standalone* part hides the bug. `pdfunite a.pdf b.pdf
  out.pdf` copies pages losslessly. Verify after merge: `pdfimages -list merged.pdf` must list
  every expected image. (Our Lady's Ranch, 2026-06-17 — cost a full debug cycle.)
- **Chrome `--print-to-pdf` + paths with spaces (Code de la Force, 2026-07-22):** headless Chrome
  can `SIGABRT` when the `file://` URL or `--print-to-pdf=` path contains spaces (e.g. `Creative
  Intelligence Agency/…`). Workaround proven: write cover/interior to `/tmp/…` then `pdfunite` into
  the project `out/`. Prefer staging through tmpdir in `pdf.mjs` when the book lives under a spaced
  path.
- **Cover = its own margin-0 1-page PDF, merged in front (pdfunite).** Chrome's named-page
  `page:` is unreliable; in Paged.js it blanks on big images (resize a web copy).
- **Paged.js (live preview) crashes** ("item doesn't belong to list") on adjacent-sibling
  selectors (`h1 + p`) and `@import` — in `build-preview.mjs` strip the named `@page`, rewrite
  the sibling rule to a `.flush` class, and load fonts via `<link>` not `@import`.
- **Fixed-height boxes clip silently** (no overset warning). **Auto-flow by default**; hand-lay
  only pages you've confirmed fit (cover, title).

## Typography

- **Header hierarchy pops via typeface contrast** (Didone display heads vs Garamond body), not
  size alone.
- **Standard book gutter**: inner margin ~1.0″, outer ~0.65″, mirrored per recto/verso.
- **Body-size floor (validated 2026-06-14, RPD interior):** headless Chrome renders CSS `px` at 96/inch, so `font-size:12px` = **9pt — too small for a trade interior.** Trade body wants ~10.5–12pt (≈14–16px). When a reviewer says "text too small," you're usually under ~11pt — convert px→pt before nudging margins.
- **Trade body must be JUSTIFIED + `hyphens:auto`** — ragged-right (`text-align:left`) reads amateur; justification is the single biggest "industry-standard" tell. (Ten Commitments interior, 2026-07-01.)
- **Margin sidenotes / citations (Tufte pattern):** for a "citations in the outer margin" book, float each note into the outer margin with a negative `margin-right` ≈ (note width + column gap); on a **verso the outer margin is LEFT, on a recto it's RIGHT** — mirror them. A 6×9 trim with a *wide* citation margin forces a narrow measure: big body text and wide notes pull against each other, so either bump the trim (7×10) or slim the margin if both must be large.
- **Two-voice typographic distinction** (anthology / "in their own words" books): set the editor voice and the subject's verbatim in visibly different treatments (editor = italic + thin left-rule / different face; subject = the body face) so a reader never mistakes editorial framing for the subject's words.
- **Running-head house default (Charlie, 2026-06-10): AUTHOR on the verso (upper-left), TITLE
  on the recto (upper-right)** — `@page:left { @top-left { content:"AUTHOR NAME" } }` /
  `@page:right { @top-right { content:"BOOK TITLE" } }`. Chapter-title running heads are the
  opt-in variant, not the default.

## Figures & plates

- **Constrain figures** `max-height` so a tall plate can't overflow + push its caption off-page.
- **Illustration fidelity audit when rebuilding from a source PDF** (validated Guide Abrégé
  2026-06-10): BEFORE trusting an extracted image set, inventory the ORIGINAL page-by-page
  (render + look) and classify every figure FULL-PAGE / LARGE / INLINE — full-page plates in
  the original must be full-page in the rebuild (`.plate-full`: own page, no running head).
  Check three failure modes: (1) figures the extraction MISSED entirely (Guide Abrégé had 2
  full-page plates with no manuscript reference at all); (2) the scan itself missing page
  ranges — verify via running heads/folios, since redrawn figures may trace to pages absent
  from your copy and can't be fidelity-checked; (3) redraws that silently ADDED modern
  annotations not in the original — period fidelity review per figure. Stage recovered
  source crops as `NN-name-SCAN.png` next to the clean set.
- **Wikimedia Commons placeholders**: original-file URLs 429 under curl regardless of UA;
  use the thumb endpoint (`…/commons/thumb/<h>/<hh>/<File>/1280px-<File>`) — first try.
  Name placeholder files for their final subjects so real photos drop in with no code change.
- **Gallery plates** = bare named pages (no running heads/folios), image grids with generous
  white margins + small-caps captions; "PLACEHOLDER — …" prefix in captions until real art.
- **Download X/Twitter images** via `curl` with a browser UA (urllib/default UA → 403).

## Pagination & flow control

- **`hyphenate-limit-chars` is NOT reliably enforced under the Paged.js path** (Nona 2026-07-17:
  splits like "reall-y" and "chann-el" violating a `7 4 3` rule survived rebuilds). It still
  *reduces* hyphen density (ladders 39→4 pages), so set it — but never trust it to eliminate
  turn-hyphens. The reliable order: global levers (limit-chars + orphans/widows 3) → rebuild →
  turn-hyphen scan → wrap each surviving word in a `.nh { hyphens:none }` span globally → rebuild
  → rescan. Converges in 1–2 rounds on a 340pp book (~12 words total).
- **Eager-conversion trap in the rethread**: if a marker (e.g. `***` → ❦ ornament) is converted
  the moment it's encountered, a later "drop the trailing marker at chapter end" check that tests
  for the RAW form never fires. Test for the converted form at flush, or defer conversion.

- **Orphan/widow pass is a LAST step, every book**: after content + design lock, set
  `p { orphans: 2; widows: 2 }` (Chrome honors these in print), then render pages to PNG and
  scan page tops/bottoms for stranded lines and lonely heads; fix stragglers with targeted
  `break-inside`/`break-after` rules, never by editing the manuscript. The scan is scriptable:
  `pdftotext -layout`, split on `\f`, flag pages whose first body line matches an attribution/
  caption pattern (`^— \(`) or whose last line is a known head.
- **Weld keep-with-next pairs in the RETHREAD, not just CSS**: a quote block + its attribution
  (or image + caption) must be wrapped in one `<div class="msg-unit">` with `break-inside:avoid`
  — `break-before:avoid` on the second element alone is not reliably honored (a date stranded
  at a page top reads as a typo to the author).
- **The density lever — one knob fixes a whole cluster** (OLR, 2026-06-23). When an author wants
  "quotes to sit with their lead-in text," "fill these gaps," and "fewer pages," the highest-leverage
  move is NOT per-page nudging — it's trimming the reading-page `margin-bottom` by ~1 line (e.g. the
  roomy 1.01in → 0.78in on `@page chapter`/`@page intro`). One change: indented quote blocks
  (`break-inside:avoid`) that were a hair too tall to fit after their lead-in now fit and pull up,
  page-bottom gaps fill, the whole book reflows shorter (−8pp on a 273pp book), AND word-breaks
  across page turns disappear. A quote stuck at the top of the next page is almost always "1–2 lines
  too tall for the space left," not a rule bug — give the page those lines.
- **Keep-with-next (`break-after:avoid`) must be SHORT-lead-ins only.** Gluing a colon lead-in to its
  quote is right for "Isaiah beautifully wrote:" but DISASTROUS for a long narrative ¶ that happens to
  end "…and read:" — it drags the whole ¶ + quote to the next page and leaves a half-empty one. Gate on
  text length (≤~120 chars) in the post-process that tags the lead class.
- **Word-breaks across a page turn ("plann-/ing")** have no direct CSS control and are whack-a-mole —
  they shift every reflow. Don't chase them per-instance; the density lever above clears them in bulk.
  Scan with `pdftotext -layout`, split on `\f`, flag any page whose last non-folio line ends in `-`.
- **Blank page before a back-matter section**: push `<section class="pg pg-blank">&nbsp;</section>`
  (bare, no folio) immediately before the section in the rethread — clean "skip a page" separator.
- **TOC on one facing spread (house default, Charlie 2026-06-10)**: chapters + parts + back
  matter only — chapter-level subheads make a TOC sprawl to 3+ pages; keep them in the book,
  drop them from the contents. Start the TOC on a VERSO (`break-before: left`) so its two pages
  face each other as one spread. If a chapters-only TOC UNDERFILLS the spread (small trim,
  few chapters), balance with entry leading/margins — don't reintroduce subentries.
- **Front-matter parity pad only flips one way** (validated Intuitive Shepherd 2026-06-10):
  the `!folios.frontPad` guard in the OLR pdf.mjs loop is load-bearing — once padded, never
  un-pad on the next pass or the state oscillates (pad → even → removed → odd → …).

## Author collaboration

- **An author's marked-up print proof — triage by category before touching anything** (OLR,
  Phil Zeiter, 2026-06-19): STRUCTURAL + TEXT marks port across a rebuild — recto chapter
  starts (`#ch-N { break-before: right }` on the section id; the renderer inserts blank versos
  automatically), word edits, spacing, quote-format fixes. But page-position line-nudges ("move
  the bottom line to the next page") are *aesthetic page-density* calls tied to line positions
  that DON'T survive re-pagination — they're not widow bugs (`orphans/widows:3` already bars
  1–2 line strands), and the moment any structural change reflows the book those page refs are
  dead. Don't port them: apply the structural/text edits, rebuild, ask the author to re-mark the
  nudges on the NEW PDF. Exception: **front matter (roman folios) paginates independently of the
  interior**, so an author's roman-numeral refs (Introduction, etc.) DO survive interior changes
  — act on those directly.
- **Author-controllable spacing markers** (cheap, no CSS edit): a standalone `[[NEWPAGE]]`
  manuscript line → `break-before:page`; `[[GAP]]` → one blank line (`p.vskip{text-indent:0;margin:0}`).
  Mirror the same handler in the rethread loop. Lets the author rebalance a page or separate a
  list of short quotes by editing the markdown, not the stylesheet.

## Manuscript preprocessing

- **Script gotcha — `re.M` + `\s*$` eats the next block.** When regex-converting per-line markup
  in a manuscript (e.g. lifting an inline `(date)` out to its own attribution line), `\s*$` is
  greedy and swallows the trailing blank line(s), gluing the following block (it once ate a
  `# Heading`). Match the token and INSERT `\n\n`; never let the pattern consume trailing whitespace.
- **Headingless pandoc exports (Atticus/Word)**: promote chapter titles to `#` by EXACT-line
  match walked in document order with a sequential pointer — never "short line" heuristics
  (one-word titles like "Culling" collide with note fragments). Renumbering corrupted Word
  list numbers positionally is the one sanctioned exception to "emit the SOURCE number."
- **Scrape-sourced prose is garbled — normalize in the rethread, not by hand.** Archive/Wayback
  text doubles opening quotes (`"'…` → one curly `“`), glues numbered books (`1Thessalonians`),
  and mixes `--`/em-dash. Fix all of it in `inline()`/helpers so one rule covers 100+ chapters.
- **pdftoppm zero-pads page numbers to the doc's digit count** — glob outputs, never
  construct `p-53.png`-style names.
- **Verify, don't assume** — every change, render to PNG and look. This is the real token cost;
  iterate on ONE chapter (`FROM=... TO=... npm run flow`) to keep it cheap.

## Collected-talks template (sermon / lecture / homily) — validated

A talk collection = one talk per `# Title` (each opens on its own page via `.sermon-open
{break-before:page}`), with a metadata line (`date · venue`) and scripture/citation. Two rules
earned on the Hamerton-Kelly sermons (133 talks, 2000–2010):
- **Treat the opener as a "lection zone."** After the title block, a run of *citation lines* and
  *one verse quote* precede the prose. Gate it: `zone=true` until the first prose paragraph;
  only the FIRST quote-leading paragraph inside the zone becomes the `.epigraph` (later quotes
  are ordinary block quotes in the body).
- **Two roles, two consistent styles.** ALL scripture **citations** (the appointed reading under
  the title AND every standalone ref in the body) share one style (centered small-caps); the
  **verse quote** is the other (centered italic, curly quotes). A reader's "why is the Acts line
  different from the Luke line?" means a citation leaked into the wrong bucket.
- Citation detection must be a *whole-line* match anchored with `$` (so prose isn't caught) yet
  tolerant of: space after the colon (`Luke 3: 15-17`), comma/verse lists, trailing period,
  leading dash, a `Scripture:`/`Text:` label, and inline `--Book c:v` attributions split off the
  end of the quote onto their own citation line.

## Facsimile variant (page-for-page reproduction of a scanned original)

When the job is a faithful **facsimile** of an existing scanned publication (not a fresh layout),
the bar changes: each column must **start and end on the same word** as the scan with ~the same
line count. Reference implementation + full method:
`CIA/publishing/CLM Publishing/Cross & Plough/_facsimile_css/` (`LEARNINGS.md`, `MANIFEST.md`).
Key deltas from the normal flow:
- **Explicit columns, never CSS auto-flow** — author the real column break in the content md
  (`+++COL+++`); auto-flow picks its own break and can never be faithful.
- **Markdown threading**: `content/<issue>.md` (marked-up, seeded from the source OCR — don't
  retype) → `src/rethread.mjs` → HTML between THREAD markers. `node render.mjs` runs rethread +
  Chrome→PDF + a **clip-guard** (every HTML word must appear in the rendered PDF raw text — catches
  silent `overflow:hidden` clipping a vision pass misses; normalize hyphenation + folio digit glue).
- **Calibrate type to the scan's line density** (measure lines/column; tune size+leading). A 1930s
  octavo enlarged to 8.5×11 KDP ≈ Cardo 11.8/1.05 body, Libre Caslon display caps.
- **Graphics from a Gemini clean-render**, not PDF crops: screenshot/crop → near-white→transparent
  → drop in `images/`. Keep TEXT as text; only genuinely graphic elements become images.
- **QA workflows**: `facsimile-transcribe.js` (scan+OCR → column markup, one agent/page) and
  `facsimile-wordcheck.js` (STRICT per-column start/end-word + line-count gate). A vision checker
  can false-pass a 1-line clip → the deterministic clip-guard is the backstop.

## Sibling skills (same engine, different template)

`whitepaper`, `one-pager`/`sell-sheet`, `cookbook`/`recipe-card`, `chapbook`/zine, `workbook`,
`bulletin`/program/menu. Pairs with **`kdp-cover-wrap`** (interior → final page count → spine
width → cover). Print-shop layer (crop marks / CMYK / imposition) is a `print-prep` add-on.

## Gaps / next (not yet built into the engine)

Per-chapter auto-switching running heads (needs Paged.js `string()`), footnotes floating to
page bottom in flow, auto-TOC/index, CMYK + crop marks for offset/KDP-print. All bolt onto the
same design/content split via one heavier renderer (Prince/Paged.js).

## Toolchain gotchas (2026-07-18, keeping-one-cow blank-page session)

- **Never import playwright-core by absolute path** — install `playwright-core` in the book
  folder (`npm i playwright-core`) and import the bare specifier so builds stay portable across machines.
- **Cover-wrap PNG → PDF: use img2pdf with `get_fixed_dpi_layout_fun((300,300))`.** `sips -s format pdf`
  writes pixels-as-points (a 3232px wrap becomes a 44-inch-wide PDF page); img2pdf's `dpi=` kwarg
  also silently used 96dpi — only the fixed-dpi layout_fun produced the true 10.77×8.25in page.
- **Paged.js footnote divs get a fresh random UUID id every render** — an extract-all-ids folio
  convergence loop sees them as "changed" forever and never reports stable. Skip `note-*` ids in
  the changed-comparison.
- **Headless Chrome `--window-size` clamps width at 500** — a "390px" mobile screenshot silently
  renders at 500 and fakes right-edge clipping. It's a capture artifact, not overflow. Verify true
  narrow layout via DevTools MCP (`window.innerWidth`) or a fixed-width iframe embed.

## Paged.js page-bottom footnotes — the clip/number/rule triad (2026-07-21, education-whole-man)

Three coupled failure modes in `float: footnote`, all root-caused in the polyfill source. The old
cow recipe (`.pagedjs_footnote_area:has(.fn) { border-top…padding-top… }`) carries a LATENT CLIP —
it looked fine on Old Standard only because of shallow descenders.

1. **Bottom-of-note clipping.** Paged.js hard-sets the footnote area's height to the CONTENT's
   measured scrollHeight (`--pagedjs-footnotes-height`) with zero slack, `overflow: hidden`, and
   `box-sizing: border-box`. Any border/padding/margin styled onto `.pagedjs_footnote_area` is
   therefore UNMEASURED and comes straight out of the text — the last line loses its bottom few
   points (descenders amputated; with margin-top, half the line). NEVER put box properties on the
   area. Also add `overflow: visible !important` on `.pagedjs_footnote_area` + its `_content` /
   `_inner_content` wrappers as a rounding-slack backstop (page bottom margin absorbs 1–2px).
2. **Separator rule silently dropped.** Paged's author-CSS rewriter (csstree re-serialize) DROPS
   rules that target notes inside its footnote area — both `.pagedjs_footnote_inner_content >
   .fn:first-of-type` and the `[data-note="footnote"]:first-of-type` variant vanish from the
   emitted stylesheet (neighbor rules survive). Diagnose with `el.matches(sel)===true` +
   `getComputedStyle` showing the rule inert + the selector absent from all `<style>` textContent.
   Fix: inject the rule POST-pagination in `PagedConfig.after`, before signaling `__pagedDone`
   (styles added after layout are never parsed by Paged): border-top + padding-top on
   `.pagedjs_footnote_inner_content > [data-note="footnote"]:first-of-type`. Keep the note's
   `display: list-item` — the number is its `::marker`; `display: block` deletes the number.
3. **Every note on a page shows the same number.** `::footnote-marker { content: counter(footnote) }`
   is wrong: `footnote` is the CALL counter, and the notes sit after all calls on the page, so each
   marker reads the LAST call's value ("2, 2"). Markers must use the polyfill's per-note counter:
   `content: counter(footnote-marker) '. '`. For per-page numbering (period style), reset both:
   `@page { counter-reset: footnote footnote-marker; }`.

Verification gate: rasterize a page whose LAST footnote line has deep descenders (g/p/y) at 300dpi
and crop the foot band — a 130dpi full-page glance false-passes this clip.

## OCR flips curly quotes — re-curl from context, don't trust the source (2026-07-21)

Gemini/OCR output routinely renders CLOSING double quotes as an opening “ (U+201C) — `wrong.“`,
`ken“—` — and leaves some quotes straight (`'honours'`). Counts skew (in one 47K-word book: 402 “
vs 376 ”). Never ship the source quotes; re-curl deterministically from context in the rethread:
a quote is OPENING only when the preceding char is open-context {space, newline, ( [ {, — –,
another opener, start}; otherwise CLOSING. Single quotes: opening ‘ only when open-context AND a
letter follows; EVERY other ' → ’ — which correctly collapses apostrophes/possessives/trailing
(ma’am, you’d, man’s, Awa’) and closing single-quotes to the same glyph, so no exception list is
needed. Verify there are no `'tis`/`'em` elisions first (they'd false-open); dialect quotes like
‘more’ ‘soft’ are legitimate openers, not elisions. Run recurl BEFORE the spaced-punctuation and
BEFORE esc (so it sees real quotes, not entities). Reference impl: education-whole-man
`src/rethread.mjs` → `recurl()`.

## Deep, dark black text (KDP print quality, researched 2026-08-03)

Complaint this addresses: printed text that looks faded/gray, "you can see the dots" — not
firmly pressed, not deep black. KDP's toner press screens ANY non-100%-K value into visible
halftone dots. Three rules, all mandatory for interiors:

1. **Text color is pure `#000000`, nothing else.** Screen-mock "warm ink" near-blacks
   (`#1d1b15`, `#222`, 90% gray) read beautifully on screen and print as ~90% halftone — dots.
   The cream/warm feel comes from the PAPER choice (cream stock), never from graying the ink.
   Amazon's own fix list: set the K value to 100% and remove anti-aliasing on halftones.
2. **Text must stay live vector in the PDF.** Rasterized "black" (flattened transparency,
   text-in-image, PNG logos) prints sprayed/perforated gray even at nominal 100K; vector text
   prints smooth solid. So: no CSS filters/opacity/transparency over text blocks (they force
   rasterization in print engines), keep ornaments and insignia as vector where possible, and
   spot-check the emitted PDF by zooming 1600% — glyph edges must stay crisp, not pixelate.
3. **Export grayscale, don't let KDP convert.** RGB→KDP conversion is where rich-looking
   blacks quietly become 4-value grays. Emit the interior as grayscale (or verify with
   pdfimages/ghostscript that text objects are pure K), and convert any grayscale plates
   yourself with the contrast you intend.

Gate (TWO halves — the CSS half alone is not enough):
1. **CSS.** grep the design CSS for body/text `color:` values — any text color that is not `#000`
   (or `black`) on an interior is a defect, full stop.
2. **The embedded raster.** `pdfimages -list out/book.pdf` on the BUILT PDF. Every image must be
   `gray` (or 1-bit), carry **no `smask` row**, and sit at ≥300 ppi. This half is not optional:
   on the CLM set the CSS gate passed clean while the pamphlet shipped seven Hagreen engravings
   as **ICC 3-component RGB with alpha soft-masks at 154–277 ppi** — line art, in colour, with
   transparency, at half the required resolution. A gate that reads the stylesheet cannot see the
   assets; the defect lives in the PNGs, not the CSS. Flatten over white, strip alpha, reduce to
   bitonal, and re-source from the highest-resolution scan available rather than upscaling. Decorative grays are allowed only on
elements ≥ 8pt equivalent stroke (rules, ornaments), never on reading text.

## Reprint-set review lessons (CLM reprints, 2026-08-02)

Defect classes found in a shipped-as-"correct" three-title set that the existing gates did not
catch. Each is cheap to check; add them to the standing audit list.

- **Class-coverage audit — a design class the rethread never emits fails SILENTLY.** RN's
  `.encyclical-close`/`.encyclical-signature` were styled centered in the CSS, but the manuscript
  never tagged the dateline/signature, so *Given at St. Peter's…* and LEO XIII printed flush-left
  and no gate noticed: the text layer is intact, the geometry is legal. Zero-token check per build:
  extract every class selector from the design CSS, grep the emitted flow HTML, and report classes
  with **zero matching elements** — every hit is either dead CSS (delete it) or an untagged
  manuscript passage (the bug).
- **Plate-facing-blank check.** The parity-blank scan (SKILL.md) says only conventional blanks may
  remain — sharpen it: a `plate-verso` exists to FACE its part opener, so a blank recto opposite
  any plate is always a misthread even though it's "just one blank." CLM shipped the Hagreen
  "And God Said" plate facing an empty recto. For each plate page N, assert page N+1 is the opener
  (pdftotext: N+1 non-empty and starts with the part title), not merely "not unexpected-blank."
- **Runt back-matter page.** A final Notes/endnotes page carrying <~25% of a text block (RN: three
  one-line endnotes alone on the last folio'd page) is a leaf you can usually buy back — tighten
  notes leading within grid multiples or recover one line upstream via the density lever. Check the
  LAST page of every back-matter section, not just chapter tails.
- **Never justify+hyphenate a narrow display block.** Any measure under ~2.8in (closing prayers,
  colophon paragraphs, caption blocks) sets with balloon gaps and absurd breaks ("merci-fully").
  Display blocks that narrow are centered/ragged with `hyphens:none` — justification is for the
  body measure only.
- **Front matter carries no book-title running heads.** A preface verso reading the book's title
  (RN p12) is web-header logic; classically front matter is bare or self-labelled (PREFACE). Give
  front-matter sections their own named page with heads off, or a `string-set` of the section's
  own name — never let them inherit the interior's verso/recto title heads.
- **SUPERSEDED 2026-08-03 — see the `text-wrap: pretty` section below.** The patched renderer snaps
  every page break to a word boundary, so page-turn hyphens are now impossible *by construction*:
  verified 0 across all three books, where the `.nh` loop had previously left two. The `.nh` markers
  already sitting in those manuscripts are inert; leave them (harmless) but do not add more, and do
  not run an `.nh` loop on a patched build. Keep the SCAN as a cheap regression check on the final
  PDF. The original rule, kept for the reasoning:
- **Turn-hyphen limits are line-breaker hints, not fragmentation law** (re-confirmed: `7 3 3` +
  `hyphenate-limit-last: always` still shipped `nudit-/y` and `outp-/ouring` ACROSS page turns —
  one-letter tails, forbidden twice over). Treat the limits purely as density levers; only the
  turn-hyphen scan + `.nh` loop (references/pagination-pass.md) actually clears page-turn breaks.
  Corollary: the scan must run on the FINAL handoff PDFs — these two survived because the last
  reflow post-dated the last scan.

## Style-guide decisions locked (CLM reprints session, 2026-08-03)

House spec, approved on the full style-guide review; treat as defaults for the imprint:

- **Fonts (Variation B):** EB Garamond 12/17pt body; Gill Sans-class humanist sans (Cabin as
  web stand-in) for running heads, folios, subheads, part titles, note numbers, ¶ numbers.
- **Text block:** gutter 0.78″ / outer 0.58″ / top 0.70″ / bottom 0.76″ at 6×9 — tighter than
  the classical spec, approved against KDP minimums. Running heads at 0.44″ from trim;
  folios centered at foot, 0.42″ from trim.
- **Drop caps are exactly TWO lines, including their whitespace.** The float box (font-size +
  padding) must not push a third line of indent — size the cap so line-height ≈ 2× body leading
  and keep padding inside that (at 17px/24px body: cap ≈ 50px/44px line, 1px top pad). A cap
  whose FLOAT clears three lines while the glyph spans two is a defect (seen: "F" in Foreword).
- **Extracts/blockquotes stay at BODY size**, italic, indented ~30px both sides — never a
  smaller font; small-looking quotes were exactly this misread. Justified (they're at full
  measure minus indents, still > 2.8″).
- **Copyright page:** block sits bottom-left of the text block (flex column justified to the
  end), 10.5pt, no folio, no head.
- **Front-matter openers:** section name in the sans, roman folios, drop cap + small-caps
  run-in like body openers, ~1/3-page sink.
- **One divider ornament** per book (six-point star ✶), centered, one blank line each side;
  also the tailpiece when a section ends in the top third of its final page.
- **Encyclical close:** centered italic dateline + letterspaced signature (LEO XIII), tagged
  `.encyclical-close`/`.encyclical-signature` in the manuscript (see class-coverage audit).

## GATE 0 — content integrity. The only gate that can see missing text (2026-08-03)

**A book can be missing whole sentences while every other gate is green.** On the CLM reprints,
five passages of Leo XIII and Pius XI were painted on *neither* page at a page turn — gone from
the printed book. Thirteen geometry/typography gates passed over them, because the text layer is
intact, the margins are legal, the register is exact, and the turn-hyphen scan reports clean —
the line carrying the evidence is the line that was deleted.

**So: assert the manuscript survives, every build, before any other gate.** Ship
`assets/content-integrity.py` into `<book>/src/` and run it as the first gate:

```bash
python3 src/content-integrity.py out/book.pdf manuscript.md   # -> "N blocks, 0 incomplete"
```

It compares each manuscript prose block to the PDF text layer as a **letters-only** stream, so
justification, hyphenation, wrapping, small caps and folios are invisible to it. Two things the
checker must do or it cries wolf — both cost a session to learn:

- **Strip page furniture per page.** A paragraph spanning a turn otherwise has the running head
  and folio injected into the middle of it and every long paragraph "fails".
- **Compare letters only.** Endnote superscripts and run-in ¶ numbers are digits the PDF has and
  the manuscript does not; leaving digits in produces a wall of false positives.
- Known residual false positive: a **footnote printing between the two halves** of a paragraph
  that spans a turn. Verify by eye before believing any hit; the check is a tripwire, not a verdict.

**Per-book adaptations the checker will need — these classes recur (2026-08-04, Strength Code;
worked example: `CIA/publishing/Code de la Force/book/src/content-integrity.py`):**

- **Running heads set as small-caps-over-lowercase extract as LOWERCASE**, so an all-caps
  furniture heuristic never sees them and they inject into paragraph streams as false "extra"
  text. Strip the book's known head strings explicitly (the build's `runheads.css.json` is the
  source of truth) rather than trusting a caps test.
- **Long footnotes legitimately split across two page feet** under the patched polyfill.
  Consume each note definition by **greedy longest-prefix deletion** from the collected
  page-foot stream instead of single-containment matching — otherwise every split note flags
  as missing when both halves are present.
- **Tables with injected band rows can never be stream-contiguous** in the text layer. Verify
  tables **per-cell with digit-preserving normalization** instead of expecting the manuscript's
  rows as one contiguous run.
- **Ordered-list markers extract clustered or reordered at page turns.** Fall back to
  **sentence-level matching** before flagging a list block incomplete.

**Corollary: a fix that only moves the symptom is not a fix.** Pagination shifts with every edit,
so re-run the gate on the FINAL PDF, and confirm the mechanism, not the disappearance.

## `text-wrap: pretty` silently deletes content under Paged.js — patch the renderer (2026-08-03)

**This supersedes the earlier flat instruction to always set `text-wrap: pretty`.** The property is
still wanted (it is the cheapest fix for gappy justified lines), but under Paged.js it is only safe
on a **patched** renderer, and never without GATE 0 above.

The mechanism, because it will recur with any late-scoring line breaker:

1. Paged.js paginates by putting the flow in a CSS multi-column box; overflow lands in column 2,
   off-page, clipped by `.pagedjs_page_content{overflow:hidden}`.
2. It **measures** the cut with the whole remaining flow still in the box, then **mutates** —
   `Range.extractContents()` lops off the tail.
3. It assumes the cut cannot change the text it *keeps*. Chrome's `text-wrap: pretty` scores a
   paragraph's breaks **from its end**, so the shortened paragraph re-wraps and can need *more*
   lines than the prefix that was measured. The surplus lines flow into the clipped column, while
   the break token still points where the measurement said. Result: content on neither page.

**Fixes, both in `assets/paged.polyfill.patched-0.4.3.js` — drop it into `<book>/vendor/`:**

- `Layout.findBreakToken`: after extracting the overflow, **re-measure and cut again until what is
  kept genuinely fits** (bounded ~20 passes; each pass can only move the break earlier, so it
  terminates).
- `Layout.renderTo`: `nodeAfter()` skips whitespace-only text nodes as "insignificant" — correct
  between block siblings, **wrong inside a paragraph**. Once breaks land earlier they fall between
  inline elements, the paragraph is rebuilt child-by-child, and the only space between two spans is
  swallowed: the PDF printed `non-owningworkers`. If the element just cloned lays out inline, walk
  that whitespace instead of jumping it.

**The second bug was exposed by fixing the first** — expect that, and re-verify with a
*whitespace-sensitive* variant of GATE 0, since the letters-only oracle cannot see a lost space.

A related, separate defect the same class of break produces: breaking inside a **hyphenated word**
returned a mid-word letter offset; snapping to `word.startOffset` keeps breaks between words and
removes turn hyphens by construction. That patch is in the same file.

## Paged.js traps found on Science and the Person (2026-08-11)

Four failures in one build, each of which presents as something other than its cause.

**`text-align-last: justify` is inherited, and Paged.js sets it.** This is the expensive one.
A justified body means every left-ranged element — contents entries, notes, bibliography,
standfirsts — still stretches its *final* line, and a one-line entry is nothing but final
line. The tell is maddening: `getComputedStyle(el).textAlign` reads `"left"` while the page
renders fully justified, so the CSS looks correct and the output disagrees. Diagnose by
reading `textAlignLast`, not `textAlign`. Fix by stating `text-align-last` explicitly on
every element you range left or centre — it is not implied by `text-align`.

**Under Playwright, serve over http; `file://` silently never finishes.** The same document
that paginates fine when opened in a normal browser will never fire Paged's `after` hook from
a `file://` URL in a Playwright-driven Chrome, so `waitForFunction('window.__pagedDone')`
times out with no error to explain it. Start a `python3 -m http.server` rooted at the book and
point the renderer at `http://localhost:<port>/`. (The existing rule against
`--print-to-pdf --virtual-time-budget` still holds and is a different failure: that one
captures a half-composed document and truncates the book to one page.)

**A named page on a heading alone forces a break between the heading and its own content.**
`h1.contents-title { page: opener }` with the entries outside that rule puts "Contents" alone
on one page and everything under it on the next, because the following content belongs to a
different page context. Put the named page on the *container* and the heading inside it.

**Do not style contents entries as list items.** `<li>` does not survive pagination reliably
— a query for `li` inside the composed pages can come back empty — so rules written against
it apply to the hidden source and not to what prints. Convert list entries to paragraphs in
the rethread step and style those.

**The `after` hook is necessary but not sufficient — wait for the page count to stop growing.**
On a long book Paged.js can fire `after` while it is still emitting pages. Capturing at that
moment writes a silently truncated PDF: a 327-page manuscript came out as a 25-page file, with
no error, no warning, and a build that reported success. Nothing downstream catches this
either — the PDF is valid, it is just missing most of the book.

After `__pagedDone`, poll `document.querySelectorAll('.pagedjs_page').length` until it is
unchanged across several checks, and only then call `page.pdf()`. Treat the stabilized count
as the real page count. And sanity-check the result against the manuscript: words ÷ ~330 is
the expected page count for 6×9, so a build that lands wildly under that has truncated,
whatever it reported.

**Template the render URL, not just the output paths.** When a build script grows a second
mode (sample vs full book), the `page.goto()` URL is the line most likely to keep pointing at
the first one. The failure is convincing rather than obvious: the full manuscript is converted,
the full HTML is written to disk, and then the *sample* is rendered and saved under the book's
filename. Both files exist, both look plausible, and the page count is the only tell. Check
that the composed page count is in the right order of magnitude for the word count before
believing any build.

## Hyphenated word inside an inline run at a page turn drops the rest of the flow (2026-10-27, Benedict Challenge)

Even on the patched renderer, `hyphens: auto` let a page turn fall inside a hyphenated word that
sat in an `<em>` (`(*jejunium amare*)` printed as `jeju‐` at a page foot), and Paged.js silently
discarded everything from there to the next forced break — roughly 20 pages across five chapters,
150 pages printed where 168 belonged. GATE 0 caught it; nothing visual did. Fix that held:
`p em, p strong, li em, li strong, blockquote em, blockquote strong { hyphens: manual }` — body
text still hyphenates, inline runs do not. Tell: page count jumps when you toggle hyphenation off.
Also: letterspaced uppercase running heads extract as `H U N G E R ,` and evade GATE 0's
furniture stripper, producing false "lost" hits at every turn; a per-book checker that drops the
first line when it is spaced caps (see `Benedict Challenge/book/interior/src/integrity.py`) settles it.
