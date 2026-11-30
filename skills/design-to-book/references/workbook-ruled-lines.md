# Workbooks, journals, planners — ruled lines and repeating spreads

For books built from a **repeating template** (a daily/weekly spread, a worksheet page) rather than flowing prose, not the markdown→Paged.js pipeline the rest of this skill describes. Build path: a small generator script (Python or Node) emits one static per-page HTML file with every page as a `.page{width:<trim-w>;height:<trim-h>}` div, rendered straight through headless Chrome `page.pdf()` — no Paged.js, no manuscript. Validated 2026-07-10 on a 209pp hardcover daily journal (Vision for You Journal).

## Ruled lines: never use `repeating-linear-gradient`

The obvious way to draw ruled lines is a CSS background:
```css
background: repeating-linear-gradient(to bottom, transparent 0, transparent 27px, #7a756c 27px, #7a756c 28px);
```
**Don't.** It only tiles cleanly when the container's height is an exact multiple of the pitch — which flexbox almost never guarantees (`flex:1`, `flex:N`, anything with `min-height`). The symptom isn't a build error, it's a **rendering artifact that only shows up in the PDF**: a stray partial line right under a heading, a "missing" line, lines that render at inconsistent weight/opacity page to page. It reads as a print-quality defect and is easy to miss in a quick self-check.

Use explicit bordered `<div>`s instead — one per line, `border-bottom:1px solid #7a756c` on a zero-height div. Deterministic, uniform weight, and the line *count* becomes a parameter you control directly (useful — see below, this project's client kept asking to add/remove exact numbers of lines).

## Never let the lines themselves stretch to fill space

The next-most-obvious fix is `flex:1;justify-content:space-between` (or per-block `flex:N`) directly on the ruled-line container, so N lines spread out to fill whatever height is available. This looks fine in isolation but breaks **consistency across blocks on the same page**: if block A's prompt text is one line and block B's prompt text is three lines, and both blocks get the same `flex:N` share of the page, block A's lines end up more widely spaced than block B's — the text height eats into the same flex budget differently per block. Client-visible symptom: *"the line spacing isn't equal"* — even though each block in isolation looks reasonable.

**The fix: fixed pitch everywhere, and only let the GAPS BETWEEN paragraph/prompt groups stretch — never the pitch inside a group.**

```python
PITCH = 26          # every line, every block, the whole book — one number
GAP_TO_FIRST = 17   # gap between a prompt's text and its first line - also fixed, also uniform

def qgroup(label_html, n_lines):
    """Prompt text + N ruled lines at a hardcoded pitch. This whole group is
    ONE flex child - it does not stretch internally."""
    lines = []
    for i in range(n_lines):
        gap = GAP_TO_FIRST if i == 0 else PITCH
        lines.append(f'<div style="margin-top:{gap}px;border-bottom:1px solid #7a756c"></div>')
    return f'<div>{label_html}{"".join(lines)}</div>'
```
Then the **page**, not the block, gets `justify-content:space-between` across the top-level groups (header block, qgroup 1, qgroup 2, …). Leftover vertical space distributes into the gaps *between* groups, filling the page edge-to-edge with zero dead space at the bottom — without ever touching the line pitch. This is the pattern that satisfies all three of: equal spacing everywhere, no cramped first line under a heading, and full page usage. Getting there took three iterations on this project (gradient → flex-grow-per-block → fixed-pitch-with-page-level-space-between) — start at the third one.

**A generator-script win from this project:** because line count is just an integer parameter (`qgroup(text, 8)`), "add a line to block 3, remove one from block 4" — the kind of layout note a client gives after seeing a proof — is a one-line code diff plus a rebuild, not a manual re-layout.

## Recto/verso gutter margins: compute from the page counter, not per template

A bound book needs a bigger margin on whichever side faces the spine (left margin on odd/recto pages, right margin on even/verso pages) — otherwise text on facing pages crowds the binding on one side and looks too airy on the other. It's tempting to hardcode this only on the page template that repeats the most (the daily spread, if that's the visual focus) and leave the rest of the front/back matter with plain symmetric margins. **Don't** — the client will notice the asymmetry the moment they view two front-matter pages as a spread, even if they can't immediately say why it looks off-center.

Track a running page-number counter through the whole build and apply the gutter side from *actual* parity, computed once, applied everywhere:
```python
def add(tpl_fn):
    counter[0] += 1
    side = 'left' if counter[0] % 2 == 1 else 'right'   # odd=recto=gutter-left, even=verso=gutter-right
    pages.append(tpl_fn(side))
```
Every page template becomes a `function(side) -> html`, not a pre-baked string — including one-off pages (title, copyright, worksheets) that don't visually repeat.

## Facing-spread parity is the trap that doesn't throw an error

If two templates are meant to face each other on the same physical spread every time they repeat (a Morning page and its Evening page, a left-question/right-question pair), the page count *before* the first instance determines whether they actually do. Get the parity wrong and the book still builds fine — it just silently pairs Evening(day N) with Morning(day N+1) instead of day N's own pair. Nothing about that shows up unless you render two consecutive pages side-by-side and check which content is actually facing which; it will not show up rendering pages individually.

- Work out which page number the *first* recurring template needs to land on (even/verso if it should be the left half of its spread, odd/recto if the right), then count backward through the front matter to confirm the page-count-so-far has the parity that produces it.
- If it's wrong, fix the parity by adjusting a page count in a **flexible, cosmetic section** (a bank of blank pages, e.g.) — not by breaking a structural convention like "the title page starts recto," because that just relocates the same bug into the front matter. On this project the fix ping-ponged between "remove a front-matter blank" (which flipped Title/Copyright/Preface onto the wrong sides) and "add a blank to the flexible Dream-Big section instead" (which fixed the daily spread's parity *and* kept the front matter's own convention) — the flexible section is always the right place to absorb a parity fix.
- Verify by rendering the actual two-page spread, not single pages.

## Content edits made for layout reasons

A client may explicitly authorize shortening specific prompt/label text so it fits a line budget ("just make it more concise, even use an ampersand"). Keep the edit surgical — cut redundant words, don't rewrite tone or voice — and show the literal before/after text in the response so it's an explicit, reviewable change, not an absorbed rewrite. This is a narrower authorization than "you may edit this copy generally"; it's scoped to the specific prompts named, for the specific layout reason given.
