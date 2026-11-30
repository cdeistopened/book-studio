# paginator — optimal pagination for CSS → Paged.js book interiors

InDesign-class page planning for the design-to-book pipeline: widows, orphans,
stranded heads, lone list items, hyphens at page turns and uneven page bottoms
are avoided **as a rule while threading** — every page break in the book is
chosen at once by a global optimiser — not found afterwards and repaired.

Built 2026-09-22 on *The 10 Commitments* (5.5 × 8.5 in, 10.75/15.4 pt, 144
interior pages). On the real book: 0 widows/orphans/stranded heads, 0 pages
turning on a hyphen, 113 of 131 full pages ending exactly on the baseline grid,
2 residual uneven spreads (one is an opener page with 11 body lines, below the
feather's minimum), 60 nudged paragraphs of which 2 strong, 14 s end to end.
The greedy repair loop it replaces took ~60 s over 16 passes, left a widow, and
by the corrected bottom measure had 21 uneven spreads.

## The idea in one paragraph

Paged.js paginates greedily: it fills a page, breaks, and moves on, with no
memory of what that break costs downstream. The engine instead lays the whole
interior out **once, as a continuous galley** at the exact column width, records
every block's real height and every paragraph's real line count (in five
tracking variants), and then runs a dynamic program (Plass 1981 — Knuth–Plass
applied to page breaks instead of line breaks) over the block stream to pick
every page start and every paragraph's variant so that a single global cost is
minimised. The chosen breaks are then *forced* in the HTML (paragraphs and lists
are physically split at the planned line), Paged.js renders exactly that plan,
and a verifier proves it did.

## Files

| file | job |
|---|---|
| `galley.mjs` | enumerate blocks (`ENUMERATE_JS`), grid-snap non-paragraph units, clone per variant and measure (`MEASURE_JS`), `measureGalley()` |
| `solver.mjs` | `solve(model, opts)` — the DP; `DEFAULT_WEIGHTS`; `describePlan()` |
| `apply.mjs` | `APPLY_JS` — apply variants, split paragraphs/lists at planned lines, stamp page starts; `ENGINE_CSS` |
| `verify.mjs` | `VERIFY_JS` — prove the Paged.js render matches the plan; per-page leftover |
| `index.mjs` | `paginate({...})` — galley → solve → apply, returns the HTML to render |
| `bottom-report.py` | facing-page bottom check with a `band` argument (see traps) |
| `compose.mjs` | **paragraph composer** (2026-09-22): `COMPOSE_JS` — Knuth–Plass total-fit line breaking for every justified paragraph, rendered as pre-set lines; `COMPOSER_CSS`; `DEFAULT_COMPOSE`; `variantCost()` |
| `vendor/hyphen-en-us.js` | hypher 0.2.5 + TeX en-US patterns (Liang), injected into the galley page before composing |
| `space-metrics.py` | line-spacing quality metrics measured on the PDF (`pdftotext -bbox-layout`): gap ratios, loose/tight lines, hyphen ladders, rivers, runts |
| `worst-crops.py` | before/after PNG crops of the N worst-spaced lines of one build located in another |

(The pipe table above is for a reader of this file; do not paste it into a Workbench card.)

## Wiring it into a book's production.mjs

```js
import { paginate, VERIFY_JS, ENGINE_CSS, COMPOSER_CSS } from './paginator/index.mjs';

// 1. geometry, from the @page rules — Chrome rounds layout to 1/64 px
const lu = (x) => Math.round(x * 64) / 64;
const COL_W = lu((5.5 - 0.62 - 0.42) * 96);       // page width − inner − outer margin, in px
const COL_H = lu((8.5 - 0.62 - 0.60) * 96);       // page height − top − bottom margin, in px

// 2. build the interior body ONCE (a single <div class="flow"> of <section>s) and the head
const flowHtml = `<div class="flow">${convertInterior(md)}${backMatter()}</div>`;
const headHtml = `${fontsHtml}<style>${css}${ENGINE_CSS}${COMPOSER_CSS}</style>`;   // COMPOSER_CSS also goes in the render document

// 3. plan
const browser = await chromium.launch({ executablePath: CHROME, headless: true });
const eng = await paginate({ browser, head: headHtml, flow: flowHtml, width: COL_W, height: COL_H,
  galleyPath: join(root, 'prod-galley.html'),      // must sit where fonts/ resolves
  modelPath: join(out, 'engine-model.json'),       // optional: cached model for weight sweeps
  compose: true });                                // paragraph composer (compose.mjs); an object overrides DEFAULT_COMPOSE

// 4. render the returned HTML with Paged.js as usual, then verify BEFORE feathering / page.pdf()
writeFileSync(interiorHtmlPath, wrap(eng.html));
// ... in render(): await page.waitForFunction('window.__pagedDone === true')
const verify = await page.evaluate(`(${VERIFY_JS})(${eng.plan.pages.length})`);
if (verify.mismatches.length) console.log('MISMATCH', verify.mismatches);
// then FEATHER_JS (vertical justification), then page.pdf()
```

What the engine expects of the markup (all true of the design-to-book emitter):

- one `.flow` containing `<section>`s; each chapter section holds a `.chapter-open`
  (or `.bm-open`) opener block and a `.body` (or `.bm-body`) container;
- the body's children are `<p>`, `<h2>`, `<ol>/<ul>` of `<li>`, `<dl>` of items,
  `<hr>`, `<blockquote>`; anything else is treated as an unsplittable block;
- `section.chapter { break-before: page }` so openers start pages (the engine
  never adds its own break to an opener);
- a `.sec:first-child { margin-top: 0 }` rule for heads at a page top (doctrine);
- `p.dropcap` on drop-cap paragraphs (the engine keeps ≥ 3 lines beside the cap).

Every block gets `data-eid`; the engine's classes are `pgtop` (planned page
start: `break-before: page; margin-top: 0`), `cont` (tail of a split paragraph:
no indent, no drop cap) and `splt` (head of a split paragraph: last line stays
justified via `text-align-last`). `data-fix="tt|lo|TT|LO"` carries the tracking
variants (±1.2 % / ±2.5 %), the same classes the old repair loop used.

## The model

`measureGalley()` returns `{ blocks, lh }`:

```
block = { eid, kind: 'p'|'li'|'item'|'head'|'quote'|'hr'|'opener'|'atomic',
          splittable, dropcap, chapterStart, list: {id, idx, len} | undefined,
          gap,                      // px from the previous block's bottom (collapsed margins)
          v: [ { name, cost, h, n, lines: [line-box tops rel. to block top], hyph: [per line] } ] }
```

`v[0]` is the normal setting; `p`/`li` also carry `tt`, `lo`, `TT`, `LO`.
`lines[k]` is the exact height of the first k lines (line-box tops, normalised),
so a head fragment is `lines[k]` tall and a tail fragment `h − lines[k]`.
`hyph[k]` is true when line k ends in a hyphenated word (a range over a word
returns rects on two lines) — the solver never turns a page there.

## The solver

State `(b, l, v)`: the next page starts at line `l` of block `b`, block `b` set
in variant `v`. From a state, a page is filled block by block; an inner DP over
`(Σ line delta, lines-since-last-head)` keeps the per-paragraph variant choice
tractable, because a page's height is `base + Σdelta × lh`. Transitions: end the
page after a whole block, or inside a splittable paragraph at line `k`.
Transitions only move forward, so states are processed in `(b, l)` order and
each cost is final when expanded. 992 blocks solve in ~0.3 s.

Hard constraints: no overflow (tolerance is *negative*, −0.3 px — see traps);
≥ `minFrag` (2) lines on each side of a split, ≥ 3 beside a drop cap; no page
turn on a hyphen; a head is never last and always has ≥ 2 body lines under it;
a list never leaves one item on either side of a break; list items, practice
items, quotes, scene breaks, openers never split; an opener always starts a page.

Soft costs (`DEFAULT_WEIGHTS`): `short` 3 × (empty lines at the foot)² on
non-chapter-final pages; nudged paragraph 1 (tt/lo) or 9 (TT/LO — a ±2.5 %
paragraph is visible next to its neighbours, so it must beat a ~1.7-line hole;
`variantCost` option); `split` 0.2;
`twoLine` 0.5 per 2-line fragment; `hrEdge` 3 for an ornament at a page edge;
`stub` 2 × missing lines when a chapter's last page has < 5 lines; `page` 1.

The trade-off knob is `short` (sweep on the 10 Commitments model, TT/LO at 4):

```
weights                 nudges  strong  pages ≥1 line short  mean leftover (lines)
short=0                    0       0         104                 3.12
short=0.5                 25       2          43                 0.46
short=1                   59       3           6                 0.16
short=3 (default)         66       4           1                 0.11
short=6                   67       5           0                 0.10
```

and the strong-nudge cost (same model): TT/LO at 4 → 5 strong nudges, 1 page ≥ 1
line short; at 9 → 2 strong, 4 short (max 1.42 lines, all inside feather range);
at 100 → 0 strong but one 4.6-line hole nothing can fill.
Pass `solver: { weights: { short: 1 } }` or `variantCost: {...}` to `paginate()`;
`SOLVER_OPTS='{"weights":{"short":1}}'` in the 10 Commitments build.

## Grid snap (why pages end on the leading)

Body text sits on a baseline grid only if every non-paragraph unit advances the
flow by a whole number of lines. Measured on the 10 Commitments: a mid-page `h2`
footprint was 2.80 lines, chapter openers 14.7 / 16.6 / 11.3 lines, list units
x.25 / x.63. The engine snaps in two places:

- **Openers, epigraphs, scene breaks, whole lists** — per instance, in the galley
  DOM: the unit's trailing margin is moved to the *nearest* grid line (≤ ½ line
  either way, never below zero), reported in the log as `grid: N unit(s) snapped`.
  The inline margin travels into the rendered HTML, so the render matches.
- **Heads** — in the book's CSS, because a head's top margin is dropped at a page
  top and a per-instance pad cannot serve both positions: `.sec { margin: 1.7em 0 8.7pt }`
  makes 21.25 + 16.25 + 8.7 = 46.2 pt = exactly 3 lines mid-page; a page that
  *starts* with a head still ends 0.38 line short, which the feather absorbs invisibly.

Anything still fractional (a list split across pages, a head at a page top) is
handled by the existing feather (vertical justification), which now has 0.6 px of
headroom — see traps.

## Traps found on the way (each cost a build)

1. **Galley width is the un-rounded column width.** Paged.js sets `column-width:
   Math.round(width)` but the real column is the content box (428.15625 px here,
   not 428). At 428 px two paragraphs of 885 broke differently. Compute widths
   with `Math.round(x * 64) / 64` (Chrome LayoutUnit).
2. **Floor tolerance must be negative.** A plan that put a page 0.4 px over the
   column height (eps = +0.6) had its last block thrown into Paged.js's invisible
   overflow column. `eps = −0.3`.
3. **Paged.js stamps `data-split-from/to` on the wrapper chain** (`section`,
   `.body`, `.flow`) of every page. Count only content elements when checking
   that Paged.js split nothing on its own.
4. **Split list items make Paged.js split the `<ol>`** and confuse every
   detector. List items are atomic (`liSplitMin: Infinity`).
5. **Feather needs headroom.** Spreading exactly `L` px over `n` lines rounds to
   1/64 px per line and can land a hair over the column height — the containment
   check then correctly reverts the whole page and it stays short. Feather
   `L − 0.6` px. (Also: the feather's "chapter-final" test must recognise
   back-matter openers, `.bm-open`, not just `.chapter-open`.)
6. **`bottom-report.py`'s folio band must be below the text-block floor.** With a
   0.60 in bottom margin the old 0.62 in band discarded the real last line of every
   full page and compared the 33rd line instead — 12 "uneven" spreads that were
   flush. Pass the band explicitly: `bottom-report.py book.pdf 14 0.58`.
7. **A "retry with a 2 px safety margin" is not a fallback.** 2 px turned 34.04
   lines into 33.94 and cost a line on every page. A mismatch means the model is
   wrong at one place; the verifier names the page — fix the model.

## Limits and next steps

- **Facing-spread balance is not an explicit cost.** With flush-bottom pressure
  and the feather, every full page ends on the floor, so spreads are balanced by
  construction; an explicit term would need page parity in the state (chapters do
  not open recto here, so parity is path-dependent).
- **Chapter-final pages are free** except for the < 5-line stub penalty. A hand
  sink/balance of the last spread of a chapter is still a typesetter's call.
- **Line breaking** is no longer Chrome's greedy breaker — see the paragraph
  composer section below (built 2026-09-22, the day after this note estimated it).
- **Two-line heads** would need `lines` per head in the CSS snap; every head in
  this book is one line.
- Runs Chrome via playwright-core; the galley pass is ~2 s for 1000 blocks, the
  apply pass < 0.1 s.

## The paragraph composer (compose.mjs, 2026-09-22)

InDesign/TeX-class line breaking for every justified paragraph, on top of the page
planner. Built on *The 10 Commitments* in `interior-composer/`; the canonical
`interior-engine/` build is untouched and is the "before" in every number below.

**What it does, in order.** Inside the galley page, after `ENUMERATE_JS` and before
`MEASURE_JS`, every `.body p` / `.bm-body p` whose computed `text-align` is
`justify` (and, with `ragged: true`, every list item — ragged-right, TeX's
`\raggedright` with a 2 em right-skip) is:

1. **tokenised** into TeX items — boxes (words, or word fragments at the hyphenation
   points hypher finds with the TeX en-US patterns, leftmin 2 / rightmin 3, words of
   5+ letters), glue (a space: width w, stretch w/2, shrink w/3), penalties
   (hyphenation 50 with the hyphen's width; explicit hyphen/dash/solidus 50; NBSP is
   glue that cannot break; the end is infinitely stretchable glue + a forced break);
2. **measured with the real webfont**: a clone of the element inside a clone of its
   ancestor chain (so `blockquote p`, `em`, `strong`, `ol.ord > li` resolve) sits in a
   hidden `white-space: nowrap; width: max-content` rig and every box is a Range whose
   `getBoundingClientRect().width` is Chrome's own shaped width, kerning and
   ligatures included; the hyphen glyph and the space are measured per text node;
3. **broken by Knuth–Plass** over the state (breakpoint, line number, fitness class,
   hyphen run): linepenalty 10, doublehyphendemerits 10 000, finalhyphendemerits
   5 000, adjdemerits 10 000, a **hard cap of two consecutive hyphenated line ends**,
   a runt penalty (last line under 3 em, 20 000), and a tolerance ladder
   `[{r:1},{r:2},{r:2,ls:.012},{r:4,ls:.012},{r:10,ls:.012}]`: the first two rungs
   are pure word-spacing (rung 1 = InDesign-tight, spaces 0.67×–1.5× normal) and are
   **both** solved with the lower total demerits winning (TeX's own pass structure
   would let a runt survive rather than accept one line at |r| = 1.1); the later rungs
   add an InDesign-style **per-line letter-spacing allowance of ±1.2 %** — the level
   already accepted as below notice for paragraph tracking — for the paragraphs a
   60-character measure defeats (`…cortisol. And | chronic…` cannot fit "chronic" and
   six spaces cannot shrink 10.7 px). Keeping the line number in the state gives
   TeX's `\looseness` for free: the best −1 and +1 line settings fall out of the same
   run. A greedy first-fit is the last resort (never reached on this book);
4. **rendered as pre-set lines**: the paragraph becomes one block-level
   `<span class="ln">` per line — `white-space: nowrap`, `text-align-last: justify`,
   an inline `word-spacing` that brings the line's natural width to measure − 1 px
   (Chrome's justification fills the last pixel, so rounding never wraps or
   overflows), `letter-spacing` only on emergency lines, `text-indent` on the first
   line, a real U+2010 at a hyphenated end (what `hyphens: auto` renders and what
   `pdftotext` emits, so drop-audit needs no change), `.last` ragged. The drop cap
   becomes an explicit `<span class="dc">` float (book CSS copies its
   `::first-letter` rule to `p.dropcap.kp > .dc`; `COMPOSER_CSS` neutralises the
   pseudo-element) and the lines beside it are composed to the shorter measure. A
   list item's marker (`.ord-n` or the `::before` dash) moves into its first line as
   an inline-block in the hanging indent — **nothing is positioned**, because a
   positioned box paints in a later phase and puts the item's text out of order in
   the PDF text layer (that broke drop-audit on the first try).

**Integration with the planner.** `measureGalley({ compose })` injects the
hyphenation bundle, runs `COMPOSE_JS`, then measures once. For a composed block the
normal setting is what was measured and each `\looseness` variant is the same
block with ±1 line (height h ± pitch, line tops extended, `hyph[]` from the
composition), so no per-variant clone is needed and the render cannot differ. The
variants live in `window.__kp[eid].variants` as ready-to-swap HTML; `APPLY_JS`
swaps them in and splits a composed paragraph at a page turn by moving `.ln`
spans into the tail — no glyph search. `VERIFY_JS` additionally proves that no
`.ln` re-broke (height > 1.5 × line-height) and reports any line whose last glyph
passes its box by > 0.5 px (`lnOverflow`; 0 on this book).

Variant costs (`variantCost()`), in solver units where a 1-line hole costs 3: a
looseness variant whose worst line is still |r| ≤ 1 costs **0.5** (only the breaks
change, not the colour); |r| ≤ 1.5 → 2; ≤ 2 → 5; beyond 2 it is not offered;
plus the increase in mean |r| over the normal setting, plus 1.5 if it ends in a runt
the normal setting does not have. Tracking re-compositions (`tt`/`lo`, ±1.2 % —
widths adjusted analytically, letter-spacing on every character including the
space, the class's word-spacing is irrelevant because every composed line sets its
own) are made only where looseness cannot deliver that direction, cost 1 more at
every rung, and never stack the per-line letter-spacing rung on top (that stacking
produced 0.42× spaces on the first try). TT/LO are gone.

**Measured on the book** (`space-metrics.py`, both interiors measured by the same
rule from `pdftotext -bbox-layout` word boxes; normal space = the font's U+0020
advance, 2.56 pt at 10.75 pt; a line is justified if it reaches the text-block edge):

```
                                  canonical (Chrome)   composer (Knuth–Plass)
justified lines                        3113                 3047
widest gap, worst line                 6.00×                2.52×
widest gap, 95th percentile            2.44×                1.73×
widest gap, mean                       1.56×                1.16×
lines with a gap > 1.5× normal         1386 (45 %)           430 (14 %)
lines with a gap < 0.67× normal           1                   91  (min 0.46×: period kerning on shrunk lines)
hyphenated line ends                    575                  612
longest hyphen ladder / ladders ≥ 3     4 / 10               2 / 0
rivers (3+ aligned gaps, cheap proxy)   721                  420
runts (one short word on the last line)  62                   63
paragraphs nudged (tracking)             60 (58 mild, 2 strong)   1 tracking + 52 looseness
widows / orphans / stranded heads         0                    0
plan mismatches / residual defects      0 / 0                0 / 0
uneven spreads (bottom-report, band .58)  2                    0
interior pages                          144                  142
engine time (galley+solve+apply+render) 5.4 s                8.1 s   (composer itself 1.8 s)
```

Tolerance rungs used: 488 paragraphs at |r| ≤ 1, 271 at ≤ 2, 76 needed the
letter-spacing rung, 0 beyond; 355 lines carry a letter-spacing (most under 0.3 %).

**Traps found on the way.**

1. `getComputedStyle(el).textAlign` is `start` for list items in this design — they
   were never justified, so the composer's justify filter leaves them ragged
   (composed ragged only with `ragged: true`).
2. The `.dc` span's glyph is a text node; every `textRects()` (galley, apply,
   verify, feather, detect) now skips it or the drop-cap paragraph counts one line
   too many and the model is off by a line.
3. Chrome breaks after a solidus (`observing/noticing/witnessing`); a tokeniser
   that does not produces a 213 px box and a 6× line two lines earlier.
4. A last line may legitimately shrink (TeX lets it); render its word-spacing when
   it is over the measure, and keep the DP's letter-spacing on it — dropping the
   letter-spacing and putting the whole shortfall into word-spacing made 0.27× gaps.
5. The feather's half-leading: a page feathered by a whole line ends with its last
   glyph d/2 higher than the facing page (1.5 pt). Spread L over n + ½ lines and give
   the first block the odd half as `padding-top` (in the book's `FEATHER_JS`).
6. `bottom-report.py` without the band argument still lies (trap 6 above).

**Limits.** Word-spacing only, no glyph scaling; the ±1.2 % per-line letter-spacing
is used on 8 % of paragraphs (report `lsLines`). Spaces after a period on shrunk
lines measure as low as 0.46× because of the font's period kerning — visible in a
metric, not on the page. Runts are penalised but not banned (62 → 63: most sit in
`l+` variants the planner chose to fill a page; raise `runtCost` to trade holes for
runts). Hyphenation is dictionary-only (no exceptions list); proper nouns are left
whole. `leadin` paragraphs (`::first-line` small caps) are skipped. The composer
sets what the page planner is given; it does not re-open a paragraph once the
planner has chosen its page — a true joint optimum (line breaks and page breaks in
one DP) is the next step and would need the KP run inside the solver's inner loop.
