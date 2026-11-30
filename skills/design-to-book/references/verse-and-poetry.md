# Verse and poetry interiors

Written 2026-07-30 from a real build (a 1927 Houghton Mifflin verse anthology, 5×8, 46pp). Before
that, this skill's only "verse" was *scripture* verse in the sermon-opener rules — nothing about
setting poetry. Everything here was derived on the job.

**The one-sentence version:** prose reflows and verse does not, so every rule below exists to stop
some part of the pipeline helpfully reflowing a poem.

---

## 1. One printed line = one element

Do **not** set a stanza as a paragraph with `<br>`, and do not rely on `white-space: pre-wrap`.
Each printed line gets its own element:

```html
<div class="verse"><div class="stanza">
  <span class="l">A Clerk ther was of Oxenford also</span>
  <span class="l" data-n="5">That unto logyk hadde long y-go.</span>
</div></div>
```

```css
.l { display: block; text-indent: -1.15em; padding-left: 1.15em; }
```

The negative text-indent is the whole point: a line too long for the measure **turns over and
hangs**, so it still reads as one line of verse instead of looking like two short ones. `pre-wrap`
cannot do this — it either overflows or wraps flush, and both are wrong.

**Never hyphenate verse.** `.verse { hyphens: none }`. Body text can hyphenate; a poem cannot.

## 2. Compute line numbers in the rethread, NOT with a CSS counter

Marginal numbers every fifth line look like a job for `counter-increment` + `:nth-child(5n)`. Both
fail:

- Wrapping stanzas in `<div class="stanza">` (which you must, for stanza spacing) **breaks
  `nth-child`** — the count restarts inside each stanza.
- Numbering has to **restart at each poem**, and a document-wide counter will not.

So count in the script and emit `data-n="5"`, then let CSS only *place* it:

```css
.l[data-n]::after { content: attr(data-n); position: absolute; right: -2.2em; }
```

**Reserve the number column inside the measure** — `.verse { padding-right: 2.6em }` — so the
number sits in reserved space rather than being pushed toward the trim. Numbers hung outside the
text block are the fastest way to fail the geometry sweep (§6b of SKILL.md), and KDP rejects
outside-the-margin objects outright.

**Check which margin the original uses.** Do not assume outer-margin alternation. The 1927
anthology puts numbers in the **right** margin on recto *and* verso. Read the scan before writing
the rule.

## 3. Source indentation is semantic

Leading spaces in a verse transcript are ballad measure, refrains, and turned-over lines — not
whitespace to collapse. Map leading spaces to indent steps (2 spaces ≈ 1 step) and **cap the
depth** (3 steps) so one stray deep indent cannot push a line off the measure.

## 4. Glosses are apparatus, not verse

Period anthologies carry foot-of-page word glosses (`yeven, give.  eke, also.`). Two failures,
both seen:

- A transcript will often drop them in as plain lines **wherever the original's page break fell**,
  which is frequently **mid-stanza**. They then get set as poetry and pick up line numbers. A
  gloss carrying line number 15 is the tell.
- Recover them by **shape** — `headword — definition`, one to three words before the dash — and
  hoist them to a `.gloss` block at the poem's foot.

**Only hoist runs of two or more consecutive matches.** Real verse does occasionally read
"word — something", and mis-hoisting a line of poetry is a worse error than leaving one gloss set
as verse. Take the conservative side.

Set the block small, two columns, `break-inside: avoid`, with a hairline rule above it.

## 5. Break control

```css
.poem-title { break-after: avoid; }   /* a title must never end a page */
.attrib     { break-before: avoid; }  /* the byline stays with its poem */
.l          { orphans: 2; widows: 2; }
```

A section/period divider gets `break-before: right` and becomes a full opener page.

## 6. Conditioning a transcribed manuscript is the real work

On a VLM-transcribed source, budget most of the effort here, not in CSS. Four defects showed up in
one document and all four are deterministic to fix in a pre-pass (see the reference implementation
below):

1. **Inconsistent block markup** — the same document wrapped verse three ways (tag on its own
   line, tag indented, tag opened-and-closed per line), and left some unclosed. **Do not try to
   balance the tags.** Decide line by line what each line *is*, discard the tags, and re-fence the
   runs. Make a heading always terminate a run — that is what stops an unclosed opener from
   swallowing the next title and setting `## TWO MEN` as a line of poetry.
2. **Running heads promoted to headings** — the section name appears atop every page, and the
   model will emit some of them as `#`. Keep the first occurrence, drop the rest, or you get a
   full-page opener every few pages.
3. **Duplicate captures** — spreads photographed twice. Catch with a similarity ratio against the
   previously kept spread (`difflib.SequenceMatcher`, ≥0.72 caught 0.99 and 1.00 and nothing else).
4. **Front matter that indexes a book you do not have** — a contents listing pages far beyond the
   scan. Cut it rather than promise content the volume cannot deliver.

**Watch the verse-line count across pre-pass changes.** It is the canary: a hoisting rule that
moved 298 of 1048 lines was a bug (a fence fused to its first line), not a very thorough cleanup.

## 7. Verify the source against the print PDF

The gate battery looks for each marked source line in the print PDF, including
one-word lines and repeated refrains. It reads `:::verse` and `::: verse` fences,
house `@VERSE: line one | line two` directives, and marked HTML inside Markdown.
Markdown code fences are examples and are skipped.
For a reprint, pass the independent source as `--verse-source original.html`
to `run-gates.sh`. Repeat the option in publication order for a collected edition.
The standalone check runs the same comparison.

```sh
python3 <skill>/assets/gates/verse-integrity.py interior.pdf first-source.html second-source.html
```

Supported masters are Gutenberg HTML with `.poem`, `.poem2`, `.stanza` or
`.verse` blocks, house HTML with `.verse-line`, `.verse-extract` or `.verse .l`, marked Markdown,
and plain `.txt` with one intended verse line per nonblank line. For an abridgment,
supply the selected lines in their intended order. Graphics, unmarked dedications
and other prose are outside this check.

Source lines must match whole printed lines on one page, in order. Each repetition
needs its own printed occurrence. A long line can turn over in print. The comparison
uses words and numbers, allowing typography to change punctuation and case.
The checker excludes the top and bottom 5% of each page. A repeated line more than
one page beyond the previous match also needs its next source line nearby.
These rules caught a dropped refrain reproduced in a running head and an isolated
entry several pages later in a first-line index. An identical line elsewhere in
the nearby page body can still be ambiguous. Review the spread when the exact
placement of a refrain matters, when verse prints in the outer margins, or when
the PDF's text extraction order differs from its reading order. With the Gutenberg
masters as the control, the checker found sixteen missing prefatory lines on page
6 of the archived *Book of Beasts*.

## 8. Reference implementation

`CIA/publishing/college-book-of-verse/book/` — parked project, working build.

- `src/build-manuscript.py` — the conditioning pre-pass (§6), zero tokens
- `src/verse-rethread.mjs` — fenced markdown → line-level HTML, computes `data-n`
- `design/verse.css` — the verse typography above, 5×8 Old Standard
- `src/verse-pdf.mjs` — render + automatic even-page parity pad

Rebuild is three commands and no model calls.
