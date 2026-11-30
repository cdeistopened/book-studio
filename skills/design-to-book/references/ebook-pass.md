# The Ebook Pass — designed reflowable EPUB from the same manuscript

Distilled from Our Lady's Ranch (2026-07-09): naive pandoc markdown→epub produced a
"super ugly" book (Charlie's words) despite passing epubcheck. Validity ≠ design.
The fix that worked: hand-assemble the EPUB with a sibling of the print rethread
script, so every classified structure gets a deliberate ebook treatment. Reference
implementation: `Our Lady's Ranch …/book/src/epub-rethread.mjs` + `design/ranch-ebook.css`
(build: `npm run epub`, validate: `npm run epub:check`).

## Doctrine

1. **The print rethread script is the design system — mine it first.** If a print
   edition exists, its rethread.mjs already encodes every author-approved design
   call (what's an ornament vs. content, how quotes attach to attributions, chapter
   opener anatomy, front-matter page layouts). The ebook inherits that taste;
   never re-derive it from the raw markdown, and never invent new ornaments the
   author didn't approve.
2. **Reflow inverts the print levers.** Strip ALL pagination markers (`[[W#]]`,
   `[[VT]]`, `[[KEEP]]`, `[[NEWPAGE]]`, `{.nh}`…) — there are no fixed pages. But
   keep the *semantic* ones: `[[BR]]` → `<br/>`, `[[GAP]]` → small vertical skip,
   asterisms stay asterisms. Strip with a leak-guard regex over the final text.
3. **Hand-assemble; don't fight pandoc.** pandoc→epub3 is fine for plain prose but
   makes three classes of ugly it can't be configured out of:
   *(If you DO take the pandoc lane for a plain-prose book — Nona 2026-07-18 — two
   gotchas: pandoc's `blank_before_header` means an assembly script that trims
   blank lines before emitting `# ` headings silently produces an UNSPLIT epub —
   chapters merge into giant files and the nav shows a handful of entries; emit
   headings as `\n# X\n`. Gate every build on `nav entries == expected chapters`.
   And `![](img)` with EMPTY alt avoids the visible-caption bug below; only give
   alt/caption text where a printed caption is wanted, e.g. a frontispiece.)*
   - `![Alt text](…)` alone in a paragraph → `<figure>` with the ALT TEXT AS A
     VISIBLE CAPTION ("An Image" printed in the book).
   - A raw-HTML block directly above a markdown list nests the `<ul>` inside the
     `<p>` → epubcheck RSC-016 fatals.
   - Every structural design decision (welded attributions, display pages)
     requires Lua-filter gymnastics anyway.
   A ~400-line assembler (parse sections → emit XHTML per chapter → nav.xhtml →
   OPF → `zip -X0 mimetype` + `zip -rX9 META-INF EPUB`) gives total control and
   validates clean.

## Design decisions that made it beautiful (reusable defaults)

- **Weld quote + attribution.** `> quote` followed by a `(date)`/`(citation)`
  paragraph = ONE `.msg-unit` div (`page-break-inside:avoid`), attribution
  right-aligned `— date`. Detached attribution paragraphs read as intros to the
  NEXT paragraph — the single worst artifact of the naive build.
- **Blockquotes rag left, never justify.** Justified text in a narrow indented
  block at reader font sizes = rivers of whitespace.
- **Chapter opener anatomy:** small-caps letterspaced kicker ("Chapter 7") +
  large italic non-bold title + hairline rule (`::after`, ~22% width, 35% opacity).
  Back-matter titles: same but upright.
- **Small-caps lead-in replaces the print drop cap.** Wrap the opener paragraph's
  first ~3 words in `span.lead-in { font-variant: small-caps }`. CSS
  `initial-letter` / float drop caps break at user font sizes; this never does.
- **Front-matter display pages** (epigraph, principles, dedication): centered,
  `text-indent:0`, labels as letterspaced small-caps, one XHTML file each.
- **Part openers:** own file, centered, pushed down ~30% with margin-top.
- **Ornament-strip images:** if print skips an image (decorative spacer), the
  ebook skips it too. Never let `![An Image](…)` reach the reader.
- **Links go LIVE in the ebook** (print strips them); inline `^[footnote]` →
  EPUB3 popup (`epub:type="noteref"` + `aside epub:type="footnote"`).
- **No embedded fonts, no fixed sizes.** Device serifs (Bookerly, Iowan) are
  good; all sizes in em, body font/size left to the reader. Structure (small
  caps + letterspacing + italic display) carries the design.
- **Styled inline Contents page** (parts as small-caps groups, linked chapters)
  IN ADDITION to nav.xhtml — the nav feeds the reader UI, the page is part of
  the book's design. Landmarks: cover / toc / bodymatter-begin-reading.
- **Cover:** 1600–2560px long side JPEG sRGB; from a wraparound print PDF, crop
  at the SPINE'S RIGHT EDGE (detect the dark band programmatically), not the
  geometric half.

## Second reference implementation (Keeping One Cow, 2026-07-11)

`keeping-one-cow/book/src/epub-rethread.mjs` — same doctrine, very different book
(bylined anthology + 36 engravings + subject index + marker vocabulary from
`convert_gutenberg.py`). Gotchas it added:

- **Raw `<br>` in source table HTML → RSC-016 fatal**, and the unparseable file
  CASCADES: every anchor in it reads as "fragment not defined" elsewhere. Self-close
  to `<br/>` wherever raw HTML passes through. Fix the fatals before believing any
  fragment errors.
- **A print index becomes a LIVE index.** Keep the `{{p:N}}` original-page anchors as
  invisible spans (`role="doc-pagebreak"`), link each index ref to its anchor, keep
  the original page numbers as labels (note "pages of the 1880 edition"). A referenced
  page with no anchor (fell inside a figure/table) links to the NEAREST EARLIER
  anchored page — never emit a dead fragment, and count remaps in the build output
  (silent fallbacks are how dead links ship).
- **"See page N" cross-refs** (`{{pg:id}}`) → resolve to `<a href="file#id">` via a
  two-pass placeholder (`@@PG:id@@`), since the target's file isn't known until all
  chapters are assigned.
- **Ebook cover from the wrap**: crop the front panel programmatically (bleed + back
  + spine offset at the wrap's dpi). Derive spine width from the interior page count —
  don't hardcode it (same staleness trap as the print cover).
- Engravings that are CONTENT (this book) all come along, sized by class
  (`fig-narrow`/`cut` max-widths); the ornament-strip rule only applies to decorative
  spacers the print edition also skips.

## Gates (run all three, every build — same discipline as the print pass)

1. **epubcheck** (brew install epubcheck) — 0/0/0; it is the exact validator KDP
   runs on upload.
2. **Dropped-text audit** — every manuscript paragraph ≥120 chars contained in
   the flattened (NFKD, alnum-only) concatenated XHTML. Expected miss: a
   paragraph whose inline footnote moved to an aside — verify its halves + the
   aside text separately.
3. **Marker-leak scan** — `\[\[[A-Z0-9]+\]\]|\{\.(nh|ul|smallcaps)\}` over the
   extracted text; also VISUALLY screenshot key pages in headless Chrome
   (`--headless --screenshot --window-size=560,860` on the XHTML files, which
   render standalone) — front-matter page, a quote-heavy page, a chapter opener.
   Validity does not catch ugly; only eyes do.
