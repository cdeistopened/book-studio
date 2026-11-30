# Spread balancing & copyfit — making facing pages bottom out together

**Scope:** the CSS→Paged.js→Chrome book pipeline (`design-to-book` flow builds). No InDesign.
Run this pass **after** the words are locked and after `pagination-pass.md`'s rules 1–3 are green.
It implements rule 4 ("facing pages bottom-align"), which that file previously declared
irreducible by hand. It is not irreducible. It is a search problem, and the search is cheap.

Everything below was measured on the three CLM reprints (Rerum Novarum, Quadragesimo Anno,
Catholic Land Movement), 2026-08-03. Numbers in this file are measurements, not estimates.

---

## VERDICT (read this and nothing else if you are in a hurry)

1. **Yes — drop `orphans`/`widows` from 3 to 2.** Not because it fixes the imbalance (it does
   not reduce the *number* of unbalanced spreads — it slightly increases it) but because it
   **caps the severity of every defect at one line**. Measured on Rerum Novarum: at `3/3` the
   book carries four **two-line** shortfalls; at `2/2` the maximum shortfall anywhere in the
   book is **one line**. A one-line gap is closable by an invisible copyfit nudge; a two-line
   gap is not. Setting 3 also contradicts `reference/typography-defaults.md`, which already
   specifies `widows:2; orphans:2` as the book standard.
2. **Then run the copyfit solver.** On Rerum Novarum it took 8 unbalanced spreads to 1, using
   three paragraph adjustments, none larger than 0.006 em, with no change in page count and
   Gate 0 clean (`66 blocks, 0 incomplete`).
3. **The lever is `letter-spacing` on a single paragraph. `word-spacing` does not work** in
   justified text and must not be used — measured efficacy 3% vs 54%. See §5.
4. **Two premises in the brief were wrong; correct them before implementing.** Standard body
   depth is **31 lines, not 33** (§2), and each book's committed `out/book.pdf` is **stale** —
   rebuilding Rerum Novarum from unmodified sources yields 53 pages, not the 58 in the
   committed file (§10). Measure a fresh build; never measure the committed PDF.

---

## 1. What "balanced" means, and the tolerance

The professional standard is **baseline alignment across the spread**: lay the open book flat
and every line on the verso lines up with its opposite number on the recto, on every spread in
the book ([Self-Publishing Advice, *10 Typesetting Rules for Books*](https://selfpublishingadvice.org/10-typesetting-rules-for-books/)).
Since this pipeline is already on a strict 17 pt baseline grid, the top of every page is in
register automatically. Only the **foot** can disagree, and it disagrees only in whole lines.

**Running long / running short.** A spread may run one line shallower than standard depth —
but **both pages do it together**. The unit of decision is the spread, never the page. This is
the rule the r/indesign practice statement encodes: *"Track until both pages on the spread have
one blank line at the bottom, then change vertical alignment of text boxes to justify."* The
tracking comes first and does the real work; the vertical justification only mops up.

| Spread state | Verdict |
|---|---|
| both pages at standard depth **S** | ideal |
| both pages at **S − 1** (spread runs short together) | **acceptable**, unremarkable in trade books |
| both pages at **S + 1** (runs long together) | acceptable if the design has bottom slack; this pipeline has none, so do not use |
| one page **S**, the other **S − 1** | **the defect.** This is what Charlie is seeing as "blank space" |
| difference of **2+ lines** | never ship |

**Numeric tolerance.** Compare the *last bottom* of each page, in points from the content-box
top. Measured on these builds, a balanced spread differs by **0.8–2.2 pt** — that is pure
descender variation (whether the final line happens to end in a `g` or a `y`), not a defect.
A real one-line defect measures **15.8–18.0 pt**. The two populations are cleanly separated, so:

```
Δ ≤ 6.0 pt   → balanced (descender noise)
Δ > 6.0 pt   → defect
```

Do **not** compare raw line counts as the primary test. Measured counter-example, Catholic Land
Movement spread 30|31: line counts `31|28`, Δ = **0.0 pt** — perfectly balanced. The counts
differ because one page carries a plate and a caption at other leadings. Line count is a useful
diagnostic; **last-bottom is the metric**.

---

## 2. Measured reality (correcting the brief)

Standard body depth is **31 lines**, not 33. Derivation from a real page (Rerum Novarum p.25):
first baseline 62.25 pt, last baseline 573.75 pt, span 511.50 pt ÷ 17.05 pt = 30 advances =
**31 lines**. Text measure is **334.09 pt** (4.64 in), carrying a mean of **71.7 characters**
per full line.

Defect census on the committed PDFs, full-text spreads only:

| Book | Pages | Standard depth | Unbalanced spreads | Worst |
|---|---|---|---|---|
| Rerum Novarum | 58 (stale; 53 fresh) | 31 | 7–12 | 2 lines |
| Quadragesimo Anno | 68 | 31 | 9–17 | 2 lines |
| Catholic Land Movement | 44 | 28 | 10 | 2 lines |

Charlie's page notes flag RN 26, 35, 38, 40 and QA 40. All five are short pages in the
measurement, and no page he did *not* flag is short by 2. The metric matches his eye exactly;
trust it.

---

## 3. Root cause — verified, and more interesting than the hypothesis

The hypothesis was: `orphans:3; widows:3` in `design/clm.css` is stricter than the book standard
and forces lines off the foot of a page. **Mechanically confirmed**, with a textbook example.

Rerum Novarum p.26 is 2 lines short. Its last line ends mid-paragraph on a hyphen
(`…and their ly-`), so paragraph 18 straddles the turn. Page 27 opens with **exactly three**
lines of ¶18's tail, and then ¶19 begins. Three is the `widows:3` floor. Naturally only one line
would have landed on p.27; to satisfy the floor the engine pushed **two more lines off the foot
of p.26**. The gap Charlie sees is the widow floor, printed.

**But relaxing it does not, by itself, balance the book.** Controlled experiment — same commit,
same manuscript, only the CSS differing, both rebuilt from scratch:

| | `orphans:3 widows:3` | `orphans:2 widows:2` |
|---|---|---|
| Pages | 53 | 53 |
| Unbalanced full-text spreads | 11 | 13 |
| Defects of 2 lines | **4** | **0** |
| Worst single defect | 2.07 lines | **1.01 lines** |

The count goes *up* and the severity goes *down*. That is the correct trade and the whole reason
to make the change: more paragraphs are now free to straddle a turn, so more spreads end up one
line out — but **nothing is ever more than one line out**, and one line is exactly what an
invisible copyfit nudge can absorb. Two lines is not.

**So: `orphans:2; widows:2` is a precondition for this pass, not a fix on its own.**

---

## 4. Measurement

Two measurements, for two purposes. Build them both.

### 4a. Inner loop — paginate in Chrome, read the DOM (`src/cf-measure.mjs`)

This drives the search. It is richer than any PDF extraction because it can see *which
paragraph* owns each line, and it skips the PDF write entirely.

```js
// cf-measure.mjs — paginate flow-main.html and report per page:
//   depth (lines), first/last content edge (pt from content-box top), and the
//   data-cf paragraphs having any line on that page.
import { chromium } from 'playwright-core';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const LEAD = 17, PX = 4/3;                       // CSS px per pt
const browser = await chromium.launch({
  executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless:true });
const page = await browser.newPage();
await page.goto('file://'+join(root,'flow-main.html').replace(/ /g,'%20'));
await page.waitForFunction('window.__pagedDone === true', null, {timeout:300000});
const data = await page.evaluate(({LEAD,PX})=>{
  return [...document.querySelectorAll('.pagedjs_page')].map((pg,idx)=>{
    const area = pg.querySelector('.pagedjs_page_content');
    if(!area) return {i:idx+1, depth:0, last:null, cf:[]};
    const box = area.getBoundingClientRect();
    const cf = {}; let maxBottom = -1, minTop = 1e9;
    const MIN_H = 0.55*LEAD*PX;                  // discard superscript/marker rects
    for(const el of area.querySelectorAll('p,li,blockquote')){
      const r = document.createRange(); r.selectNodeContents(el);
      const rects = [...r.getClientRects()].filter(x=>x.width>0.5 && x.height>0.5);
      if(!rects.length) continue;
      const full = rects.filter(x=>x.height>=MIN_H);
      const use  = full.length ? full : rects;
      const tops = new Set(use.map(x=>Math.round(x.top/(LEAD*PX)*2)/2));
      const id = el.getAttribute('data-cf');
      if(id) cf[id] = (cf[id]||0) + tops.size;
      for(const x of use){ if(x.bottom>maxBottom) maxBottom=x.bottom;
                           if(x.top<minTop) minTop=x.top; }
    }
    const last  = maxBottom<0 ? null : (maxBottom-box.top)/PX;
    const first = minTop>1e8  ? null : (minTop  -box.top)/PX;
    return { i:idx+1,
             depth: last===null ? 0 : Math.round((last-first)/LEAD)+1,
             last:  last===null ? null : +last.toFixed(2),
             first: first===null? null : +first.toFixed(2),
             cf: Object.entries(cf) };
  });
},{LEAD,PX});
console.log(JSON.stringify(data));
await browser.close();
```

Two details that matter:

- **Derive depth from the grid, never by counting rects.** `depth = round((last−first)/LEAD)+1`.
  Counting `getClientRects()` directly inflates every count, because a `.para-num` run-in and a
  `.note-ref` superscript each contribute their own rect on a line that already has one. Before
  this correction the probe reported depths of 34–37 on 31-line pages.
- **`.pagedjs_page_content` is the reference frame.** Measuring from the page box instead folds
  the running head into the number.

### 4b. Authoritative gate — measure the shipped PDF (PyMuPDF)

The DOM is what Chrome intends; the PDF is what KDP prints. Gate on the PDF.

**Use PyMuPDF, not `pdftotext`.** `pdftotext` cannot report baselines — only text — so it cannot
measure where a page bottoms out, which is the entire question. PyMuPDF is already installed
(1.26.5). Running heads and folios are excluded geometrically, which is more robust than string
matching against heading text:

```python
import fitz, sys, collections
LEAD = 17.0
def measure(path):
    doc = fitz.open(path); out = {}
    for i, pg in enumerate(doc):
        H = pg.rect.height; ys = []
        for b in pg.get_text("dict")["blocks"]:
            if b["type"] != 0: continue
            for l in b["lines"]:
                if not "".join(s["text"] for s in l["spans"]).strip(): continue
                ys.append((l["bbox"][1], l["bbox"][3]))
        # running head sits above y=45; folio below H-45. Both fall outside the text block.
        body = sorted(r for r in ys if r[0] > 45 and r[1] < H - 45)
        out[i+1] = (body[0][0], body[-1][1], len(body)) if body else None
    return out

def report(path, FULL=30, TOL=6.0):
    P = measure(path)
    STD = collections.Counter(v[2] for v in P.values() if v).most_common(1)[0][0]
    print(f"{path}: {len(P)}pp, standard depth {STD} lines")
    for v in range(2, len(P), 2):                 # verso = even page, recto = v+1
        a, b = P.get(v), P.get(v+1)
        if not a or not b: continue
        if a[2] < FULL or b[2] < FULL: continue   # skip openers, plates, display pages
        d = abs(a[1] - b[1])
        if d > TOL:
            print(f"  spread {v}|{v+1}: {a[2]}|{b[2]} lines  Δ={d:.1f}pt ({d/LEAD:.2f} line)")
```

`FULL` excludes chapter openers, colophons and plate pages, which are *supposed* to be short and
must never be fed to the solver. Set it to `standard_depth − 1` and no lower; on the CLM pamphlet
(standard 28) a threshold borrowed from Rerum Novarum would silently drop half the book.

---

## 5. The lever

### Use `letter-spacing`. Do not use `word-spacing`.

Measured across all 63 body paragraphs of Rerum Novarum, sweeping ±0.012 em in 0.001 steps —
the fraction of paragraphs whose line count can be changed at all:

| Budget | `letter-spacing` −1 line | `letter-spacing` +1 line | `word-spacing` −1 line | `word-spacing` +1 line |
|---|---|---|---|---|
| ≤ 0.002 em | 3% | 16% | 0% | 2% |
| ≤ 0.004 em | 13% | 22% | 3% | 3% |
| ≤ 0.006 em | 22% | 29% | 3% | 5% |
| ≤ 0.012 em | 54% | 56% | **3%** | 14% |

**`word-spacing` is inert** because the text is justified: word spacing is already the free
variable the justifier solves for, so setting it just moves the starting point and justification
undoes it. Letter-spacing survives justification because Chrome does not letterspace to justify.

This also matches trade practice. Jim Godfrey's copyfitting sequence lists nine techniques
ordered least-invasive first, and **letterspacing is number one**: *"This is almost always the
first thing I try. Small adjustments are less perceptible to the eye when the type is less than
14 points in size."* ([jimgodfrey.com](https://jimgodfrey.com/copyfitting-text-in-indesign/))

### How much is invisible

InDesign measures tracking in **1/1000 em** ([Adobe](https://helpx.adobe.com/indesign/using/kerning-tracking.html)),
so a CSS value of `-0.005em` is exactly InDesign's `-5`. Godfrey starts at −5, steps by 5, stops
at −20: *"The human eye starts to notice type with letterspacing tighter than −20."* Body text
here is 12 pt, comfortably inside his "less than 14 points" band.

```
preferred  |δ| ≤ 0.006em   (≈ InDesign ±6 — inside the value a professional opens with)
hard cap   |δ| ≤ 0.010em   (half the published visibility threshold)
never      |δ| >  0.010em  → escalate to §8
```

The Bringhurst/Goudy prohibition — *"Don't letterspace the lower case without a reason"*
([webtypography.net 2.1.7](http://webtypography.net/2.1.7)) — is about tracking lowercase
**visibly, for effect**. It carries the qualifier "without good reason", and sub-perceptual
copyfit at a tenth of the visibility threshold is the reason the qualifier exists. Do not use it
to argue against this pass; do use it to hold the cap at 0.010 em.

### Targeting one paragraph

The pipeline has **no marker mechanism today** — the `[[W2]]`/`[[KEEP]]` levers described in
`pagination-pass.md` belong to the Our Lady's Ranch build and do not exist in `rethread.mjs` here.
Add a stable, content-anchored hook. Numbered encyclical paragraphs already carry a perfect id:
their own paragraph number, which survives every reflow.

In `src/rethread.mjs`, one edit:

```js
out.push(`<p class="npara" data-cf="${numMatch[1]}"><span class="para-num">${numMatch[1]}.</span>&ensp;${inline(numMatch[2])}</p>`);
```

For unnumbered runs (the CLM pamphlet), emit a monotonic ordinal instead — `data-cf="p47"` — and
regenerate it only when the manuscript changes, never between copyfit iterations.

In `src/build-flow.mjs`, append a generated sheet after the design sheet so the solver's output
is a separate, reviewable, throw-away-able artifact and `design/clm.css` stays hand-authored:

```js
const css = readFileSync(join(root,'design','clm.css'),'utf8')
  + (existsSync(join(root,'design','copyfit.css'))
      ? '\n' + readFileSync(join(root,'design','copyfit.css'),'utf8') : '');
```

`design/copyfit.css` is then nothing but:

```css
p[data-cf="6"]{letter-spacing:-0.003em}
p[data-cf="17"]{letter-spacing:0.004em}
p[data-cf="57"]{letter-spacing:0.006em}
```

That file is the complete, human-auditable record of every copyfit decision in the book. Commit
it. Delete it to revert the entire pass.

---

## 6. The decision rule

**Do not prescribe a direction analytically. Search both and score globally.** The temptation is
a rule like "always level down to the shallower page." It is wrong often enough to matter: the
validated Rerum Novarum run fixed one spread by *shrinking* a paragraph (−0.003 em) and two by
*growing* one (+0.004, +0.006 em). Which direction is cheaper depends on where the paragraph
boundaries happen to fall, and that is not knowable without trying.

What *is* worth prescribing is the order candidates are tried in, because it cuts the search.

**Candidate pool** for an unbalanced spread `(V, R)`: every `data-cf` paragraph with at least one
line on `V`, on `R`, or on the page immediately preceding `V`. (A change must land in the flow at
or before the break you want to move.) Typically 4–7 paragraphs.

**Ranking heuristic.** For a paragraph of `C` characters whose last line is `f` of the measure:

```
δ to lose a line  ≈  f × 334.09 / (12 × C)
δ to gain a line  ≈  (1 − f) × 334.09 / (12 × C)
```

Rank ascending by predicted `|δ|` and try in that order. **Use this to order, never to decide.**
Measured against the real sweep it is right within a step about half the time and badly wrong the
rest — ¶20 (last line 2.5% full, predicted ≈0.000) actually needed −0.006, because hyphenation
and word granularity dominate at these magnitudes. The prediction is a search heuristic; the
probe is the truth.

Two happy consequences fall out of the ranking, and they are the compositor's instincts:

- Paragraphs with a **runt last line** (one or two words) are the cheapest to shorten — and
  removing a runt is itself a typographic improvement, so the fix pays twice.
- Paragraphs whose last line is **nearly full** are the cheapest to lengthen.

**Acceptance test.** Apply the candidate, re-paginate, and accept only if:

1. total imbalance across the book strictly decreases by more than 0.5 pt, **and**
2. page count is unchanged, **and**
3. no paragraph carries more than one adjustment.

Rule 2 is what keeps the pass from quietly reflowing a chapter opener onto a verso or breaking
the front-matter parity gate. Rule 3 keeps the record auditable and prevents the solver from
stacking two nudges into a visible one.

**Scoring is global, not per-spread**, because every change cascades downstream. Score:

```
total = Σ over full-text spreads of Δ, counting only Δ > TOL
```

Work spreads in **document order**, earliest defect first. Each accepted fix perturbs only later
spreads, which the next iteration re-measures. This is what makes the greedy loop converge
instead of chasing its own tail.

---

## 7. The loop, and why it terminates

```
ensure orphans:2; widows:2
map ← {}                                  # paragraph id → δ
measure once; basePages ← page count
for round in 1..12:
    defects ← unbalanced spreads, document order, minus frozen
    if none: break
    target ← defects[0]
    for candidate in ranked pool(target):        # skip any already in map
        for δ in [±0.002, ±0.003, ±0.004, ±0.005, ±0.006]:   # |δ| ascending
            map[id] ← δ; write copyfit.css; re-paginate; score
            keep the best improving candidate; early-exit on a full one-line win
            unset map[id]
    if a winner: commit it to map
    else: freeze(target) and continue            # §8
write copyfit.css; full build; run the gates
```

**Why it terminates.** Three independent bounds, any one of which suffices:

1. **Round cap** — 12, hard.
2. **Monotone score** — a round is only committed if `total` strictly drops by > 0.5 pt, and
   `total` is bounded below by 0. Non-improving rounds cannot commit.
3. **Monotone candidate pool** — one adjustment per paragraph, so each commit permanently
   removes a paragraph from the pool.

**Why it does not oscillate.** Oscillation would require re-touching a paragraph, which rule 3
forbids, or accepting a non-improving move, which the strict-decrease test forbids. The 0.5 pt
deadband stops descender noise from registering as improvement. Frozen spreads are never
reconsidered, so a spread that cannot be fixed cannot be attempted forever.

**Cost.** A `build-flow` + Chrome re-pagination is ~3 s. The validated Rerum Novarum run — 8
defects, ~60 candidate evaluations — took **4 min 55 s** wall clock. This is cheap enough that
the loop should be a real search; do not hand-tune.

**Do not write the PDF inside the loop.** Only `build-flow.mjs` + `cf-measure.mjs`. Render the
PDF once, at the end. `rethread.mjs` does not need to run at all during the loop, since only CSS
changes.

---

## 8. When a spread cannot be balanced — the escape hatch

Freeze it and move on. Do not exceed the cap to force it.

Order of escalation, stopping at the first that works:

1. **Widen the budget to `|δ| ≤ 0.010em`** for that spread only, and only if the winning
   candidate is a paragraph with a runt last line (where the tracking also kills the runt).
2. **Let the spread run short together.** Push one line off the *deeper* page so the spread reads
   `S−1 | S−1`. Costs a one-line cascade downstream, which the next round absorbs. This is the
   traditional answer and it is invisible — a spread that is level at `S−1` looks deliberate;
   a spread that is `S | S−1` looks like a mistake.
3. **Accept a single one-line residual** and log it. One residual in a 53-page book is below
   the noise floor of trade typesetting.

**Forbidden fixes — never, whatever the deadline:**

- **Leaving the gap.** The defect being reported.
- **Altering leading on one page only.** Breaks the baseline grid, so the *next* spread
  mis-registers too — it moves the defect and doubles it. If leading must move, it moves for the
  whole spread, and only by a percentage point or two ([Jericho Writers](https://jerichowriters.com/how-to-typeset-your-novel/):
  *"Adjusting the line spacing of a spread (two facing pages) — again, never more than a few
  percentage points"*).
- **Letterspacing to a visible degree** (> 0.010 em here; Godfrey's eye-detection threshold is
  0.020 em).
- **Vertical justification / feathering** — spreading inter-paragraph space to fill the leaf.
  InDesign offers it; this pipeline must not imitate it. It destroys the baseline grid, which is
  the thing that makes the spread align in the first place.
- **Editing the author's words.** Not available on papal encyclicals at all.
- **Touching `vendor/paged.polyfill.js`.** It is patched against the silent text-drop bug. Any
  copyfit work that appears to need an engine change is a copyfit failure, not an engine bug.

---

## 9. Gates — run all of these after the pass

Copyfit changes line breaking, so it can resurrect defects the earlier passes fixed.

1. **Gate 0, content integrity** — `python3 src/content-integrity.py <abs-pdf> <abs-manuscript>`,
   must report `0 incomplete`. (Pass **absolute** paths; the script derives a label via
   `pdf.split('/')[-4]` and throws `IndexError` on a relative one.) The CLM pamphlet's one known
   false positive at the p25/26 turn still stands; any other hit is real text loss.
   Validated: the Rerum Novarum copyfit run reported `66 blocks, 0 incomplete`.
2. **Turn-hyphen scan** — retracking re-breaks lines and can create a new hyphen at a page turn.
   Check all hyphen codepoints including U+2011.
3. **Spread report** (§4b) on the final PDF, not the DOM.
4. **Page count and parity** unchanged from the pre-pass build.
5. **Landmark re-verification** — any hand-placed page decision, anchored by text not folio.

---

## 10. Validated result

Rerum Novarum, `orphans:2 widows:2` + solver, fresh build from committed sources:

```
start:  pages=42 (main)  unbalanced=8  totalΔ=136.08pt
  fixed via ¶6  letter-spacing:-0.003em  → unbalanced=3  totalΔ=53.28pt
  fixed via ¶17 letter-spacing:+0.004em  → unbalanced=2  totalΔ=36.27pt
  spread 17|18 (32|31, Δ=17.8pt): NO SAFE FIX → frozen
  fixed via ¶57 letter-spacing:+0.006em  → unbalanced=1  totalΔ=17.76pt
FINAL   pages=42 (unchanged)  unbalanced=1  Gate 0: 66 blocks, 0 incomplete
```

Three declarations in `design/copyfit.css`, largest 0.006 em — under a third of the published
visibility threshold. In the shipped PDF every full-text spread now measures Δ ≤ 2.2 pt
(descender noise) except one, which is one line out.

**Also found while measuring: the committed `out/book.pdf` files are stale.** Rebuilding Rerum
Novarum with *no* source change produces 53 pages against the committed 58, and the fresh build
trips the odd-page parity gate. Whoever implements this must rebuild all three books from source
and re-baseline before trusting any page-level note — including Charlie's folio references,
which were taken against the stale render.

---

## 11. Implementation checklist

- [ ] `design/clm.css`: `p { orphans:2; widows:2 }` in all three books
- [ ] `src/rethread.mjs`: emit `data-cf` on every body paragraph
- [ ] `src/build-flow.mjs`: append `design/copyfit.css` when present
- [ ] `src/cf-measure.mjs`: the DOM probe (§4a)
- [ ] `src/copyfit.mjs`: the solver (§6–7)
- [ ] `src/spread-report.py`: the PDF gate (§4b), wired into the audit suite
- [ ] Rebuild all three books; re-baseline page references; then run the pass
- [ ] Gate 0 + turn-hyphen + spread report green on all three
- [ ] Commit `design/copyfit.css` per book as the decision record
- [ ] CLM pamphlet only: leave `assets/plate-g.png` untouched (unresolved forgery question)
