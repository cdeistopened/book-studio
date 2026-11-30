# The Pagination Pass — page-quality doctrine for CSS→Paged.js book interiors

Distilled from the Our Lady's Ranch proof cycle (2026-07, ~300 author corrections implemented and verified). Run this AFTER all content edits are final — pagination work done before the words are locked is thrown away.

## The four page-quality rules (enforce mechanically, in this order)

1. **No dropped text.** Paged.js has a silent data-loss bug: when a hyphenated word (or a `white-space:nowrap` span) lands exactly at a page break, the preceding line(s) can vanish from the render. The manuscript is intact; the PDF is not. **This is the only rule whose violation destroys content — gate every rebuild on it.**
2. **No hyphenated word at any page turn** (`…word-` ending a page). Check ALL hyphen codepoints: `-` U+002D, U+00AD soft, U+2010, **U+2011 non-breaking** (Chrome emits this for auto-hyphenation — a scanner that misses it reports false-clean), U+2012, U+2013.
3. **No orphan/widow fragments**: ≥2 lines of a paragraph on each side of a page break (authors often accept 2, prefer 3 — `orphans:3; widows:3` as base, relax per-paragraph only by explicit request). No single-word final lines of paragraphs.
4. **Facing pages bottom-align.** Grid-snap helps (below) but cannot fully achieve this — see "Fragmentation slack".

## PRE-FLIGHT: does the manuscript actually have paragraphs? (RLM Ten Commitments, 2026-07-31)

**Run this before any pagination work. It is not a typography question — it is a data question, and it is invisible in every editor.**

In Markdown, a **single newline is a soft wrap, not a paragraph break**. A manuscript whose paragraphs are separated by single newlines looks perfectly paragraphed in every editor, in `wc -l`, and in a naive line count — and renders as a handful of enormous `<p>` blocks. With `text-indent` styling and `margin:0` (correct book typography), there is then *nothing at all* to mark where one paragraph ends and the next begins. Half the book prints as unbroken grey.

This shipped undetected into a 236-page "upload-ready" interior. It was caught by the author's eye — *"I literally don't see any indents or paragraph breaks until commitment six"* — after an agent had already "diagnosed" the same complaint as an indent-depth problem by **counting lines instead of blocks**. Counting lines is the trap: the line count looks healthy and the file passes.

```bash
python3 - <<'EOF'
import re
s = open('MANUSCRIPT.md', encoding='utf-8').read()
for part in re.split(r'\n(?=# )', s):
    title = part.split('\n')[0][:44]
    body  = '\n'.join(part.split('\n')[1:])
    lines  = [x for x in body.split('\n') if x.strip() and not x.startswith('#')]
    blocks = [b for b in re.split(r'\n\s*\n', body) if b.strip() and not b.strip().startswith('#')]
    if lines:
        flag = '  <-- COLLAPSED' if len(blocks) < len(lines) / 3 else ''
        print(f'{title:46} lines={len(lines):4} paras={len(blocks):4}{flag}')
EOF
```

**`paras` far below `lines` means the chapter has no paragraph breaks at all.** Healthy chapters show the two numbers within a few of each other. Expect the defect to be *partial* — it tracks how each section was authored, so a book can be broken through chapter 5 and clean from chapter 6 on, which is exactly what makes it easy to miss.

**The fix** — insert a blank line between consecutive non-blank lines in the affected range only, then collapse any run of blanks back to one. Inventory the block types first (`grep` for `^>`, `^[-*+] `, `^\d+[.)] `, `^|`) so you know whether list items and blockquotes are in the range; separating tight list items converts them to loose lists, which changes their rendering. Match the convention the *healthy* chapters already use rather than inventing one.

**Expect the page count to rise** after the fix — real paragraphs each end with a partial line. Ours went 246 → 256, which moved the spine and invalidated the cover wrap. That is the correct outcome, not a regression.

**Corollary, general:** when the author reports "no paragraph breaks," check the *source* before touching CSS. Indent depth is the second hypothesis, never the first.

## The audits (run after EVERY rebuild — a reflow can break what a previous build fixed)

- **Dropped-text audit** (the real gate): normalize manuscript and `pdftotext` output to a flat alphanumeric stream (NFKD first — font ligatures fi/fl otherwise break comparison; strip running heads by matching against heading names *including the post-colon part of "Chapter N: Title"*, strip folio lines incl. roman numerals). Then check every manuscript paragraph ≥120 chars for containment. Expect a small stable set of extraction artifacts (footnote-marker digits, citation lines split by layout) — investigate anything beyond it by binary-searching the divergence point.
  - **Ligature normalization must be boundary-proof** (Nona, 2026-07-17): some fonts' fi/ff ligature glyphs extract LOSSILY ("finely"→"fnely", "office"→"ofce") — NFKD can't restore letters the ToUnicode map never emitted. Canonicalize BOTH sides: delete every `i` and `l`, then collapse repeated chars (`(.)\1+`→`\1`). Do NOT use an f-run regex collapse (`f[fil]*`→`f`) — spaces are already stripped, so it eats the next word's leading i/l across a word boundary ("himself It"→"himselft") and produces phantom gate failures.
  - **Letterspaced running heads extract with spaces between letters** ("H I L A I R E  B E L L O C") — strip head lines by space-collapsed comparison, or they leak into the stream mid-paragraph and every page-spanning paragraph fails containment.
  - **Fix confirmed drop sites with word-level `hyphens:none` spans applied to EVERY occurrence of the trigger word** (a `NH_WORDS` list in the rethread), not a per-site marker — the global span survives reflows, and identifying the word is mechanical: the dropped span always ends at a hyphen tail (`negligib|le`, `vitiat|ed`) that pdftotext resumes mid-word. Verify the word against the manuscript before adding it (one Nona site was "measurable", not the guessed "sensible" — the gate stays red until the RIGHT word is pinned).
- **Marker-leak sweep**: grep the extracted PDF text for every literal marker token (`\[\[[A-Z0-9]+\]\]`). A marker system WILL eventually print a marker: the OLR case was a match regex widened (W2–W11) while the separate strip regex stayed at W[2-8] — class applied, literal `[[W10]]` printed. Prevent the class of bug by deriving the strip from the match (`slice(match[0].length)`), and gate every build on the sweep anyway.
- **Turn-hyphen scan**: last body line of each page matched against the full hyphen-codepoint class. NOTE: this scan is *blind to already-dropped lines* (the hyphenated line is the one that vanished) — it complements the dropped-text audit, never replaces it.
- **Landmark re-verification**: keep a content-anchored list of every hand-placed page decision ("p.203 opens with 'Entry, Exit…'") and re-check all of them after any reflow. Anchor by TEXT, never by folio — content drifts pages when words change.
- **Bottom-alignment measurement**: extract last-line baselines per page (PyMuPDF), report facing spreads with Δ > 0.8 line where both pages are substantially full.

## The lever kit (for moving lines without touching the author's words)

Markers live in the manuscript (they travel with the text through reflows — CSS positional tweaks don't):

| Lever | Effect | Gotchas |
|---|---|---|
| `[word]{.nh}` → `hyphens:none` | stops a word hyphenating at a turn | adding `white-space:nowrap` also stops hard-hyphen compounds breaking, but a nowrap span AT a page break can itself trigger the dropped-line bug — remove the span if a later reflow obviates it |
| `[[W2]]`…`[[W11]]` para prefix → `widows:N; orphans:2` | W2 pulls a line back (or pull-enables a fragment onto the previous page); **higher N pushes lines forward. Set N = current-tail + lines-to-push, exactly** — count the tail as ALL of the element's rendered lines on the next page (an inline scripture quote inside the paragraph counts) | **EVERY wN class must set `orphans:2`** — the default `orphans:3` silently vetoes any push that would leave a 2-line fragment, and the engine refuses partial pushes (all-or-nothing), so the marker looks like a no-op. This masqueraded as "Chrome ignores widows ≥7" and as "anchor-pinned boundaries" until root-caused (OLR, 07-09): high widow values work fine. If the demand is unsatisfiable, the engine best-effort pushes down to the orphan floor — so never leave a sloppy high N; overshoot follows. A push that re-breaks a line mid-word creates a fresh turn-hyphen — re-run the scan and `{.nh}` it |
| `[[KEEP]]` para prefix → `break-inside:avoid` | paragraph moves whole instead of splitting | overshoots single-line requests; page above ends short |
| `[[NEWPAGE]]` | hard page break before next paragraph | permanent; use only for author-mandated breaks |
| `[[SPLIT]]` in a blockquote | lets a keep-together quote flow across the turn | for pulling a long quote up onto a page with room |
| `[[GAP]]` | one visible blank line | must be blank-line separated on both sides or it prints literally |
| `[[BR]]` inline | hard line break (e.g., citation on its own line) | marker replacement must run AFTER inline em/strong conversion, and needs a space before a following `*…*` or the italics regex misses |
| `[[VT]]` on a blockquote → strip its top air | fits a whole quote+attribution onto a page it just barely misses (chapter openers, quote-heavy pages) | grid-safe only if the shave is a leading multiple. **Inverse use:** on a page with several quotes, a `[[VT]]`'d one reads as visibly tighter than its neighbors — removing the marker is the fix when the author says "the spacing isn't consistent" (OLR folio 35, 07-23). **But `[[VT]]` on a chapter-opener page is usually load-bearing**: it is the line that lets the quote+attribution fit at all, so removing it alone dumps the whole quote onto the next page and strands the colon lead-in behind (`p.lead break-after:avoid` does not always hold it). Pair the removal with a one-line shave of that chapter's opener sink (`#ch-N .ch-open { margin-bottom: −1 leading }`) to fund the restored air — this is what an author means by "move the text above the quote up a little" (OLR folio 97, 07-23) |
| `[[FIT]]` on a reference entry → `nowrap` + negative tracking + ~96% size | forces a citation that runs a hair over the measure onto ONE line — kills an orphaned year/page-number stranded alone on line 2 | only viable when the line is ≲10% over measure; past that the shrink reads visibly smaller than its neighbors. **`nowrap` alone will push text past the trim and clip it** — always pair with the tracking/size shave and verify in-render. If the shrink shows, prefer a clean 2-line entry (bind the last two words with `&nbsp;` so the tail isn't a lone runt) (OLR folio 235, 07-23) |
| Chapter-opener sink (`#ch-N .ch-open { margin-bottom }`) | shifts a whole chapter's line grid down/up | use EXACT leading multiples (1 line = leading pt; anything else rounds unpredictably); the shift gets **absorbed by paragraph-fit slack** at intermediate page boundaries — always verify at the TARGET page, then iterate ±1 line |

## Baseline grid

All vertical air on reading pages (quote-block margins, attribution margins, section-head blocks) must total exact multiples of the body leading, or every quote knocks the page off grid. Snap them. This fixes within-page rhythm but NOT page-bottom leveling, because…

## Automatic pass: widows, orphans and flush bottoms (The 10 Commitments, 2026-09-22)

Charlie, marking a proof: *"orphan. let's find a way to fix this programmatically and encode it in the skill"* and *"bottoms are not flush with each other - need a programmatic fix."* The hand-lever kit below is now the fallback, not the default. **Paged.js ignores `widows`/`orphans` and has no vertical justification**, so the fix is a loop around the render, reference implementation in `assets/auto-paginate.mjs`:

1. **Stable ids.** Every body `<p>`, `<li>` and `h2` gets `data-pid` in source order at HTML build; a `FIXES` map (pid → class, persisted to `out/pagination-fixes.json`) adds `data-fix`.
2. **Detect in the paginated DOM** (after `__pagedDone`, before `page.pdf()`): widow = page's first body block is a `data-split-from` fragment of 1 line; orphan = last block is a `data-split-to` fragment of 1 line; list widow/orphan = a lone `li` cut off from its list; stranded head = an `h2` with < 2 body lines under it at the foot. **Count lines from TEXT-NODE rects** (TreeWalker over text nodes), never `range.selectNodeContents(el).getClientRects()` — that includes block wrapper boxes and every page reads as full.
3. **Nudge one paragraph per defect, re-render, repeat** (≤16 passes, keep the best pass). Each defect walks its own ladder: widow → tighten it, loosen it, tighten a paragraph above, loosen one above, then 2.5% last resorts; orphan → loosen/tighten above; lone list item → tighten the whole list's item spacing on the page above; stranded head → `break-before: page`. Movers are ±1.2% tracking with a small word-spacing change (`[data-fix="tt"|"lo"]`), below what a reader notices; ±2.5% only when that fails. **CSS specificity trap:** a list nudge must be `ol.ord > li[data-fix]`, or the list's own `ol.ord > li` margin wins and the nudge silently does nothing.
4. **Feather** (vertical justification): on every page that is not a chapter's last, share the space under the last line (≤ 2.5 lines) as extra leading across that page's body lines — a fraction of a point each. It runs after pagination, so no line changes page. **Measure the floor from block line boxes, not glyph rects** (glyphs stop half a leading short). **Paged.js lays a page out as a CSS column: overflow wraps into an invisible second column to the RIGHT and is clipped, not pushed below the floor** — so the overflow check is containment in both axes plus an unchanged text-rect count, and any failing page reverts. The first version checked only the bottom and silently deleted text from 60+ pages while every other gate stayed green.
5. **Gate every build on `assets/drop-audit.py`** (every manuscript paragraph, in 24-char overlapping chunks, must appear in `pdftotext -raw`; strips letterspaced heads, joins U+2010 turn-hyphens, skips the drop-cap letter) and report `assets/bottom-report.py` (facing full pages whose last lines differ > 1 pt).

Result on the 158-page 5.5 × 8.5 interior: 17 automatic nudges, 63 pages feathered, all widows/orphans/list and head strandings cleared but one, uneven full spreads 65 → 12 (the remainder are opener and chapter-end pages), zero dropped text. A lone residual shows in the build log as `best pass left N defect(s)`; level it by hand with the kit below.

## Fragmentation slack (the honest limit)

Unsplittable units (`break-inside:avoid` quote blocks, orphan/widow constraints) leave 1–2 line gaps at page bottoms that Paged.js cannot redistribute — it has no vertical justification (Vellum/InDesign feather; Chrome doesn't). Residual facing-page imbalance of ~1 line on quote-heavy spreads is irreducible without hand levers, and each hand fix cascades. Budget one manual leveling pass on the final printed proof, and expect the author to mark a handful of arrows.

**When a W marker looks like a no-op, suspect the orphan floor first — not the engine.** The failure mode that cost a full iteration cycle on OLR: markers "randomly" working on some paragraphs and not others. The pattern was never randomness — pushes that would leave a 3+ line fragment succeeded (satisfying the default `orphans:3`), pushes that would leave 2 were vetoed wholesale. Before inventing a theory (engine bug, pinned boundary, ignored property), verify the arithmetic: fragment − push ≥ orphans, and tail counted over the element's FULL next-page line count. Two true limits remain: air-based levers (VX/GAP/sinks) only bite on full pages — on short pages they eat slack invisibly, and a chapter-sink shift can be fully absorbed by slack pages before reaching the target (verify at the target, not the opener); and a completed paragraph (no straddle) can't be split-pushed by widows at all — its lines only move via a cascade from upstream.

## Author-markup interpretation conventions (proof-mark vocabulary)

Arrow with horizontal crossbeam at page top/bottom = move the lines between crossbeam and page edge to the adjacent page (crossbeam = boundary). Right-margin tick = "something on this line" — pair it with the nearest strikethrough/caret. "Raise higher"/"move up" near a heading = reduce space above. "Not bold" = de-bold run-in lead-ins (but numbered list lead-ins keep bold AND indent). Circled block + "space"/"italics" = formatting for the block. Detect marks mechanically first (ink color-mask, completeness contract), interpret second, verify anchors against the source third.

## Display & front-matter craft (typesetter judgment)

Distilled from the CLM pamphlet proof cycle (2026-07-11). These are *display-level* decisions a good typesetter makes by eye — encode them so the author doesn't have to re-flag them each proof.

- **Title line breaks — open the second line with a capitalized substantive, never a preposition or conjunction.** For a multi-word display title, break so the turn line starts on a strong word. "Rights and Duties of / Capital and Labor" (line 2 opens "Capital") beats "Rights and Duties / of Capital and Labor" (line 2 opens "of"). Hard-break with `<br>` in the rethread emitter (survives every rebuild); never rely on auto-wrap for a display title. Same rule for the running-head band and section subtitles.
- **Drop cap — size it to FILL exactly N lines, cap-top to line-N baseline, with the text hugging its right edge.** A drop cap that only half-fills its float height reads as a mistake. Target: `font-size` ≈ (N × body-leading) / cap-height-ratio (Cormorant/Garamond cap-height ≈ 0.62em, so a 2-line cap at 12pt/16.6pt ≈ 4.2–4.3em). Compress `line-height` to ~0.62 and cut right padding to ~0.05em so the body text sits close. Verify the render lands on exactly N lines (line N+1 returns to full measure); tune ±0.2em. Author's phrasing tell: "make the letter take up more of the white space" = it's undersized for its float, go bigger.
- **A subhead that begins a page has NO space above it.** It sits on the text-block top edge, exactly where a first line of body text would. A subhead's top margin exists to separate it from the paragraph *above* it; when there is no paragraph above it, that margin is dead space and the page starts a line low. Paged.js does not collapse `margin-top` against a page break, so this must be written as a rule.

  **Do it in CSS, not in a post-layout hook** (established 2026-07-30, *Ten Commitments* 5×8):

  ```css
  .sec{ margin: 1.7em 0 .45em; break-after: avoid; }
  .sec:first-child{ margin-top: 0; }        /* the whole rule */
  ```

  Paged.js rebuilds the ancestor chain on every page and moves *only the remaining* nodes into it, so `:first-child` is true exactly when the element is the first thing flowed onto that page — and false when a paragraph's tail preceded it. Nothing is keyed off a page number, a heading's text, or a pixel threshold.

  The CSS form is strictly better than the post-layout hook this file used to prescribe, for one reason: it is applied *during* pagination, so the freed line is **reflowed into** — one more line of body text lands on the page. A hook that zeroes the margin after layout only slides the block up and leaves an equivalent hole at the foot of the page, which is the same defect moved to the other end.

  Two side effects worth knowing, both benign: a subhead that is genuinely first inside a chapter body (immediately after the chapter opener) also loses its top margin — correct, since the opener's own `margin-bottom` already sets that gap — and `break-after: avoid` still does the separate job of keeping a subhead off the foot of a page.

  **Verify it, don't assume it.** Probe the paginated DOM rather than eyeballing pages: walk every subhead, test first-child up to `.pagedjs_page_content`, and assert its box top is within ~2px of the content-box top. See `src/probe-subhead.mjs` in the Ten Commitments build for a copy-able harness — it caught the rule holding on all 10 affected pages of a 235-page interior.
- **A first-line indent must be deep enough to READ as a paragraph break — and it never gets inter-paragraph space on top of it.** Indent-and-space together is a typographic error; it reads as a web page. At a narrow measure (5×8 trim ≈ 26 picas) in justified text, a 1.25em indent disappears into the grey and the reader reports "there are no paragraph breaks in this book" — which is what happened on the *Ten Commitments* 07-30 proof. **1.6–2em is the classical range**; judge it on the rendered page, not in the browser. Keep the flush-after-head exceptions (`p.flush, .sec + p, blockquote + p { text-indent: 0 }`).
- **A chapter opening page must still carry a decent block of body text — 8–10 lines minimum.** An opener whose display furniture (top padding, oversized numeral, kicker, title, rule, bottom margin) eats the leaf reads as a second title page, and the reader hits a page turn before any prose. Budget it as a sum and cut proportionally across all six values; when the chapter also carries an epigraph, set the epigraph a half-point *below* body size — it is the cheapest 2 lines available. Verify on the worst case (the longest title + an epigraph), not on a typical opener.
- **Vertical position of the whole page block is one lever: `@page { margin-top }`.** "Everything sits too high, bring it down (but the folio is fine)" = increase `margin-top` only; the body block drops by the full delta and the running head (centered in the top margin band) drops by ~half. Leave `margin-bottom` untouched so the folio holds. Expect +1–2 pages of reflow; re-run the full audit suite after.
- **A front-matter note must not orphan its closing line + signature onto a second leaf.** When swapping in a longer note (or any fixed single-page front-matter block), tune `padding-top` + `line-height` + the signature's `margin-top` until the whole block — final line AND attribution — sits on one page. `pdftotext`-check that the signature string is on the note page and the next page starts with different content; a bare page carrying only a 2-line signature is the tell.
- **Branded vs. unbranded editions = one env-var toggle in the rethread, not a forked file.** When the same interior ships under a co-imprint and under the author's own name, branch the publisher/imprint marks (logos, copyright lines, note voice + signature) on `process.env.<EDITION>` and parameterize the PDF output name. Build both in one pass (`EDITION=x npm run flow`). Keep the movement's/author's own emblem; strip only the *publisher* lockups.

## Workflow order (the whole reason this file exists)

1. Lock the words (author edits, proofread) — LanguageTool `--language en-US` on markup-stripped text; triage aggressively (proper nouns, KJV verbs, domain vocabulary are false positives; apply only unambiguous mechanical fixes).
2. Grid-snap the CSS.
3. Run all four audits; fix rule-1/2/3 violations (nh spans, marker levers).
4. Author's specific page moves, in page order, one rebuild+verify per move (cascades often satisfy later moves — re-check before acting).
5. Bottom-alignment report → hand-level only the worst spreads.
6. Final: full audit suite + landmark list + chapter-opens-on-recto check + regenerate review artifacts (flipbook PNGs, verify board) **with cache-busted image URLs** — browsers silently show stale page images otherwise and the author reviews the wrong build.

## Additions 2026-08-05 (five-book rework round)

- **Head/folio optical centering is measurable, not a feeling.** Measure ink gaps on a full
  page: running-head→body vs body→folio should be near-symmetric. A whole-book imbalance
  (22.4pt vs 35.2pt on the CLM set) reads as "content riding high" and fixes at `@page`
  with a top/bottom margin trade — block height unchanged, so zero reflow, every break
  identical, uniform vertical shift. Verify exactly that way: same last-words per page,
  uniform baseline delta.
- **Lists are an orphan class.** Forbid a break before a list's last item
  (`li:last-child { break-before: avoid }`-equivalent in the build's idiom) — a lone final
  list item at a page top is the same defect as a paragraph orphan.
- **A stale solve is worse than no solve.** Any edit postdating the last copyfit/spread
  solve silently invalidates it; re-run the solver instead of hand-nudging the visible
  symptom. See `rework-pass.md` → recurring root causes.
- **Deliberate sinks over post-layout stripping.** Display hooks that remove space after
  pagination leave dead slots at the foot. Exempt specific pages via stable slug classes so
  the space reads as an intentional sink — or strip at layout time and re-gate the count.
