# Classical Typesetting Best Practices — 6×9″ KDP Reprint, Cormorant Garamond

> **READ THIS FIRST (added 2026-08-03).** This document is the *research and derivation* — how to
> reason about size, leading, measure and margins — worked through with **Cormorant** as the example
> face. It is **not** the house default. The **locked house spec** for the CLM imprint is
> **Variation B: EB Garamond 12 pt on 17 pt leading**, with a Gill Sans-class humanist sans for
> running heads, folios, subheads, part titles and numbers — see "Style-guide decisions locked" in
> `hard-won-rules.md`, which wins on any conflict. In particular the "13.5 pt Cormorant" row below
> is Cormorant-specific compensation for a *display* Garamond and must NOT be applied to EB
> Garamond, which is a text face with a normal x-height and sets correctly at 12 pt.
> Everything else here — measure, justification, tracking, vertical rhythm, margins, KDP floors —
> is face-independent and still governs.

Reference for the CLM encyclical/pamphlet set. CSS → Paged.js → PDF → KDP paperback, B&W ink on cream paper, under 150 pages. Compiled 2026-08-02.

---

## House defaults for this set

| Property | Recommended value | Why |
|---|---|---|
| Body size | **13.5pt Cormorant Garamond** (optically ≈ 11pt of a normal book face) | Cormorant's x-height is tiny — Thalmann designed it as a display Garamond. Print classic target is 10–12pt *apparent* size ([Butterick](https://practicaltypography.com/point-size.html)); Cormorant needs +20–30% to hit it. Proof at 12.5–14pt and pick by eye. |
| Leading | **18pt** (line-height: 1.33) | Bringhurst norm is 120–145% of point size; Cormorant's long extenders and small x-height tolerate tighter ratios, but 18pt on 13.5 keeps ~66 chars/line readable on a 4.4in measure. Set as fixed pt, not unitless, so the baseline grid holds. |
| Measure | **~4.4in (26–28 picas)** → 60–70 chars/line | Butterick: 45–90 chars; Bringhurst ideal 66 ([summary of key rules](https://practicaltypography.com/summary-of-key-rules.html)). Verify by counting a sample line; adjust size before adjusting margins. |
| Margins (6×9, <150pp, no bleed) | **inner 0.75″ · top 0.85″ · outer 0.6″ · bottom 1.0″** | Classical proportion (inner < top < outer < bottom, roughly 2:3:4:6 spirit) while clearing KDP minimums (gutter 0.375″, others 0.25″) with room for running heads/folios ([KDP](https://kdp.amazon.com/en_US/help/topic/G201834180)). |
| Justification | `text-align: justify; hyphens: auto; hyphenate-limit-chars: 6 3 3; hyphenate-limit-lines: 2` | Justified without hyphenation = rivers. Limit to 2 consecutive hyphenated lines; no breaks in words <6 chars. |
| Small caps/all-caps tracking | `letter-spacing: 0.06em`–`0.1em` on small caps, running heads, title lines | Butterick: 5–12% extra with caps ([letterspacing](https://practicaltypography.com/letterspacing.html)). **Never** track lowercase (Bringhurst/Goudy). |
| Running head + folio | **9.5–10pt** (≈70–75% of body), small caps, tracked, centered or outer-aligned | Page furniture must whisper. Verso: book title; recto: chapter/section. |
| Space before heads | **2 blank lines (36pt) before, 1 line (18pt) after** | Multiples of the 18pt leading keep the baseline grid — facing pages stay in register. |
| Drop cap | **3 lines tall**, top-aligned to first line's cap height, baseline sits on line 3 | Classical size for devotional/encyclical reprints; 2 lines if space is tight. |
| Block quotes | **12.5pt / 18pt leading**, indented 1.5em both sides | One notch down from body, same leading = grid intact. |
| Footnotes/endnotes | **10.5–11pt / 13.5pt** | ~80% of body; check against KDP's 7pt floor (well clear). |
| Widows/orphans | `widows: 2; orphans: 2` (CSS default — set explicitly) | Never a lone line at top/bottom of page ([PrintCSS](https://printcss.net/articles/widows-and-orphans)). |
| Minimum ink | Font ≥7pt, lines/rules ≥0.75pt, text ≥ ~30% grey (prefer 100% K) | KDP B&W print gate; thin hairlines drop out on toner-based POD. |

---

## 1. Body type: size and leading

**Targets.** Print body text: 10–12pt apparent size ([Butterick, Point size](https://practicaltypography.com/point-size.html)); line spacing 120–145% of point size ([Butterick, Line spacing](https://practicaltypography.com/line-spacing.html)); 45–90 characters per line, ~66 ideal (Bringhurst, *Elements of Typographic Style* §2.1).

**Cormorant compensation.** Cormorant (Christian Thalmann, 2015) is a *display* Garamond: x-height ≈ 0.42–0.44 of em vs ≈ 0.48–0.50 for a text Garamond like EB Garamond or Adobe Garamond. Nominal 12pt Cormorant reads like ~10pt. So:

- **13.5pt Cormorant ≈ 11pt apparent** — the sweet spot for a 6×9 devotional reprint.
- Its hairline strokes are also thin; on cream POD paper this is a feature (warm, classical) up to a point — do **not** go below ~12.5pt or hairlines start breaking up. If a proof shows anemic strokes, use Cormorant's **Medium (500)** weight for body instead of Regular.
- Leading: 18pt (ratio 1.33). Cormorant's small x-height creates generous built-in white between lines, so avoid ratios above ~1.4 — the page goes grey-striped.

**Chars per line check.** At 13.5pt on a 4.4in measure, Cormorant sets ~62–68 characters/line — inside the ideal band. If a proof shows >75, bump size, not margins.

## 2. Justification, hyphenation, rivers

Justified text is correct for this genre (encyclicals were always set justified). Rules:

```css
p {
  text-align: justify;
  hyphens: auto;
  hyphenate-limit-chars: 6 3 3;   /* min word 6, min 3 before/after break */
  hyphenate-limit-lines: 2;       /* Chrome 109+; Paged.js honors it */
  hyphenate-limit-last: always;   /* no hyphen on last full line — partial support */
  text-wrap: pretty;              /* Chrome 117+: better rag/river avoidance */
}
html { lang: en; }                 /* hyphens:auto needs a lang attribute */
```

- **Rivers** come from wide word spaces. CSS gives coarse control: `word-spacing: -0.02em` tightens slightly; the real lever is hyphenation + adequate measure. `text-justify: inter-word` is the default and correct; never `inter-character` for Latin text.
- Chrome (Paged.js's engine) uses a first-fit line breaker, not TeX-style paragraph optimization; `text-wrap: pretty` is the closest available and worth setting.
- Latin passages: tag `lang="la"` — Chrome ships Latin hyphenation patterns; unmarked Latin gets English breaks, which are wrong.
- Manually kill bad breaks in proofs with `&shy;` or `<span style="hyphens:none">`.

Sources: [MDN hyphenate-limit-chars](https://developer.mozilla.org/en-US/docs/Web/CSS/hyphenate-limit-chars), [PrintCSS](https://printcss.net/), [Laying Out a Print Book with CSS (HN thread)](https://news.ycombinator.com/item?id=26591114).

## 3. Kerning and tracking

- **Enable kerning + ligatures everywhere:** `font-kerning: normal; font-feature-settings normal; font-variant-ligatures: common-ligatures;` Cormorant has good kern tables and lovely ligatures — use them.
- **Track caps and small caps only.** Butterick: add **5–12%** letter-spacing to all-caps and small-cap runs ([Letterspacing](https://practicaltypography.com/letterspacing.html)). Bringhurst: "letterspace all strings of capitals and small caps"; Goudy's dictum — a man who would letterspace lowercase would steal sheep ([via superfinedesign.net](http://superfinedesign.net/pdf/rules_of_typography.pdf)).
  - Title page display lines (all caps): `letter-spacing: 0.08em–0.12em`, more at larger sizes looks *less* — err generous on the title.
  - Running heads (small caps): `font-variant-caps: small-caps; letter-spacing: 0.06em`.
  - Cormorant has **real small caps** (Cormorant SC / `smcp` feature) — use them, never synthesized.
- **Never letter-space lowercase body text**, including to fix justification.

## 4. Vertical rhythm / baseline grid

CSS has no true baseline grid; you fake it by making **every vertical dimension a multiple of the leading (18pt)**:

- Body `line-height: 18pt` fixed.
- Heads: `margin-top: 36pt; margin-bottom: 18pt;` head's own line-height also a multiple (e.g. 24pt head text on 36pt line box, or simply 18/36pt combos).
- Block quotes, lists, footnote blocks: total top+bottom space = n × 18pt.
- Section breaks (fleurons/asterisms): one full blank line box (18pt) above and below, glyph centered.
- Payoff: lines back up across the leaf and facing pages align — the visible mark of a professionally set book.

## 5. Page furniture: running heads and folios

- Size **70–75% of body** (here 9.5–10pt), spaced small caps.
- Convention for this genre: **verso head = book/document title, recto head = chapter or section**; folio in the head line at the outer margin, or centered at the foot.
- Head baseline sits ~2 line-spaces (36pt) above the first text baseline; if folio is at the foot, ~24–36pt below last baseline, inside the bottom margin.
- **Suppress head + folio** on: chapter openers, title page, copyright, blanks, and all display front matter. In Paged.js use named pages (`@page chapter-opener { @top-center { content: none } }`).
- Blank pages are truly blank — no furniture at all.

## 6. Drop caps

- **3 lines** is the classical height for this material (2 for a modest look, 4+ only for very display-driven openings).
- Alignment rules: **top of the drop cap aligns with the cap height of line 1; its baseline sits exactly on the baseline of line 3.** Text lines 1–3 indent around it; line 4 returns to the margin.
- Modern CSS: `initial-letter: 3;` works in Safari and Chrome 110+; Paged.js output via Chrome supports it. Fallback: floated span with hand-tuned `font-size`/`line-height`/`margin` — verify against the baseline rule in the PDF, not the browser.
- Follow the drop cap with the **first word (or 2–4 words) in spaced small caps** — standard classical treatment and right for an encyclical.
- Kern the drop cap: letters like "T", "V", "W" need the adjacent text tucked under the overhang (negative right margin on the float).

## 7. Margins: classical canon vs KDP minimums

**Classical.** Van de Graaf / Tschichold's canon on a 2:3 page gives margins in the ratio **inner : top : outer : bottom = 2 : 3 : 4 : 6** with a text block 2/3 the page dimensions ([Canons of page construction, Wikipedia](https://en.wikipedia.org/wiki/Canons_of_page_construction); [Retinart](https://retinart.net/graphic-design/secret-law-of-page-harmony/)). Applied strictly to 6×9 that yields inner 0.67″, top 1″, outer 1.33″, bottom 2″ — beautiful but wasteful for a page-count-priced POD book.

**Compromise house values** (keep the *ordering* inner < top ≤ outer < bottom, soften the ratios):

| Edge | Value | KDP minimum (<150pp, no bleed) |
|---|---|---|
| Inner (gutter) | 0.75″ | 0.375″ ([KDP](https://kdp.amazon.com/en_US/help/topic/G201834180)) |
| Top | 0.85″ (incl. running head) | 0.25″ |
| Outer | 0.6″ | 0.25″ |
| Bottom | 1.0″ (incl. folio if footed) | 0.25″ |

Text block: 4.4″ × ~7.15″ wide/tall → ~38 lines at 18pt leading. If the set crosses 150pp, KDP gutter minimum rises to 0.5″ (151–300pp) — house 0.75″ already clears it.

- Note the "top/bottom includes furniture" trap: KDP measures margin to the **nearest ink**, running head included. A head at 0.5″ from trim with a 0.25″ requirement is fine; at 0.2″ it fails preflight.
- No bleed for a text-only interior; if any image bleeds, page size becomes 6.125″ × 9.25″ and outer minimum becomes 0.375″.

## 8. Front matter conventions (recto/verso)

Rectos (odd, right-hand) carry everything important; count *every* leaf even if unfolioed:

| Page | Content |
|---|---|
| i (recto) | Half title (title only, no author) |
| ii | Blank (or series/frontispiece) |
| iii (recto) | **Full title page** |
| iv | Copyright/imprint (edition note, ISBN, printer's note) |
| v (recto) | Dedication or Contents |
| — | Preface / publisher's note, **starts recto** |
| 1 (recto) | First page of the text proper — arabic numbering starts here |

- Front matter folios are **lowercase roman**, and by convention display pages (half title, title, copyright, dedication) show **no folio at all** — roman numerals appear, if ever, only from contents/preface onward.
- **Every major division starts recto**; insert blank versos as needed. For a multi-document set (several encyclicals/pamphlets), each document opens recto, ideally with its own part-title leaf.
- Paged.js: `break-before: right` on document/chapter containers handles the recto-start and auto-blank versos.

## 9. Widows, orphans, quotes, notes

- `widows: 2; orphans: 2;` explicitly on `p` (it's the CSS initial value but set it anyway; some resets clobber it). Book standard: never fewer than 2 lines stranded ([DiDoesDigital](https://didoesdigital.com/blog/css-print-styles/), [PrintCSS](https://printcss.net/articles/widows-and-orphans)).
- `h1–h3 { break-after: avoid; }` — never a head at page-foot.
- Last line of a paragraph should not be shorter than the paragraph indent; fix stragglers by editing or `&shy;` nudges in the proof pass, not by tracking.
- **Block quotes:** ~1pt down from body (12.5pt here), same 18pt leading, indented 1.5em left and right, no quotation marks, one blank half-line or full line above/below (grid multiples). Encyclicals quote Scripture constantly — this style does heavy lifting; keep it quiet.
- **Footnotes:** 10.5–11pt / 13.5–14pt, separated by a short 0.75pt rule ~1/3 measure long. Paged.js supports `float: footnote` via its footnote polyfill; test early — it's the flakiest part of the pipeline, and **endnotes per document are the safer fallback** for a reprint set.
- Note markers: superscript arabic; classical alternative for sparse notes is * † ‡ — appropriate for a 1930s pamphlet facsimile flavor.

## 10. Optical margin alignment / hanging punctuation

- `hanging-punctuation: first last;` — **Safari only** ([MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/hanging-punctuation)); Chrome (Paged.js's renderer) does not support it, so full optical margin alignment (hanging hyphens, protruding periods/commas à la InDesign) is **not available** in this pipeline. Declare it anyway (harmless, future-proof), but design as if you don't have it.
- Practical partial: hang opening quotation marks on block quotes and epigraphs manually — `blockquote p:first-child { text-indent: -0.45em; }` (tune per glyph). This covers the most visible case.
- Accept unhung line-end hyphens; at 13.5pt with limited hyphenation they're not conspicuous.

## 11. KDP print gotchas (B&W, cream)

Source: [KDP Paperback Submission Guidelines](https://kdp.amazon.com/en_US/help/topic/G201834190) and [Set Trim Size, Bleed, and Margins](https://kdp.amazon.com/en_US/help/topic/G201834180).

- **Minimum font size 7pt** — footnotes, copyright page, imprint lines all clear at house sizes.
- **Line/rule weight ≥ 0.75pt at 100% K.** Hairline rules (0.25pt) and light-grey rules band or vanish on toner POD. This also argues for watching Cormorant's hairline strokes at proof (see §1).
- **All text 100% black (K only)**, no rich black, no greyscale text below ~30%. Export PDF with fonts **embedded** (Paged.js → Chrome print-to-PDF embeds subsets automatically; verify in Acrobat → Properties → Fonts).
- **Cream paper** is 0.0025″/sheet (white: 0.002252″) — affects spine width, not interior. Cream slightly reduces contrast; another nudge toward not undersizing the type.
- **6×9 B&W-on-cream page range: 24–776 pages**; page count must be even, ≥24. Pad with blanks if a pamphlet runs short.
- No crop marks, no printer's marks in the uploaded PDF; PDF page size = trim size exactly (no bleed) — set `@page { size: 6in 9in; }`.
- Ink coverage: avoid large solid blacks in the interior (ghosting/offset on POD); for a facsimile-style ornament use line art, not heavy fills.
- Always order a **physical proof**: gutter tightness, hairline dropout, and cream-paper contrast are only judgeable in hand.

---

*Primary sources: Butterick's Practical Typography ([summary](https://practicaltypography.com/summary-of-key-rules.html)); Bringhurst, The Elements of Typographic Style (2.1 measure, 2.2 leading, caps letterspacing); Canons of page construction ([Wikipedia](https://en.wikipedia.org/wiki/Canons_of_page_construction)); KDP help ([margins](https://kdp.amazon.com/en_US/help/topic/G201834180), [submission](https://kdp.amazon.com/en_US/help/topic/G201834190)); PrintCSS ([printcss.net](https://printcss.net/)); Paged.js docs ([pagedjs.org](https://pagedjs.org/documentation/)); MDN ([hanging-punctuation](https://developer.mozilla.org/en-US/docs/Web/CSS/hanging-punctuation), [hyphenate-limit-chars](https://developer.mozilla.org/en-US/docs/Web/CSS/hyphenate-limit-chars)).*
