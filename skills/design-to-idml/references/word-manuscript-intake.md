# Word manuscript → InDesign

The job: someone hands over a `.docx` and wants files their designer can open in InDesign.
This file is the intake half — getting from their Word file to a clean, styled story. The
SKILL.md router covers everything after that.

## Decide what they actually need before converting anything

| They said… | They need | Effort |
|---|---|---|
| "flow it into our template" | **ICML** — one pandoc command | minutes |
| "we don't have a template / make it look like a book" | **Interior IDML** (SKILL.md procedure) | hours |
| "just send me the cover as InDesign" | **Cover IDML** | hours |
| "we just need a proof / a PDF" | Don't build InDesign files at all — `design-to-book` | hours |

Most requests that arrive as "can you send me InDesign files" are the first row. Ask which
one before doing anything else; building an IDML for someone who has a house template
means they throw the layout away and keep the words.

## The chain

```
their.docx ──pandoc──► manuscript.md ──(clean here)──► pandoc -t icml ──► story.icml
                            │
                            └──► design-to-idml SKILL.md ──► full .idml
```

**Markdown is the middle, always.** Going straight `.docx → .icml` carries Word's mess into
InDesign, where it is far more expensive to remove. Markdown is where you can see and fix
what is wrong.

```bash
pandoc their.docx -t markdown --wrap=none --extract-media=./media -o manuscript.md
pandoc -s manuscript.md -t icml -o story.icml
```

`--extract-media` pulls embedded images out to real files; nothing in the InDesign lane can
place an image that only exists inside the .docx. `--wrap=none` keeps paragraphs on one line
so later diffs stay readable.

Verify before moving on — these three numbers should match what the author expects:

```bash
grep -c 'ParagraphStyleRange' story.icml     # paragraph count
grep -oE 'ParagraphStyle/[A-Za-z0-9 ._-]+' story.icml | sort | uniq -c   # the style inventory
grep -c '<Footnote' story.icml               # footnotes survived
```

Footnotes convert as live InDesign footnotes, not as text — confirmed on pandoc 3.6.3.
Styles arrive as `Header1`, `Header2`, `Paragraph`, `Blockquote`, `Footnote`, and auto-create
on File > Place. Tell the recipient that: designers expect to map incoming styles by name.

## What Word manuscripts always have wrong

Fix all of these in the markdown, before ICML. Each one is cheap here and expensive later.

- **Manual formatting standing in for structure.** A chapter title that is 18pt bold rather
  than Heading 1 arrives as a bold paragraph, not a heading. Scan for short bold-only
  paragraphs and promote them. This is the single most common defect and the one that most
  changes the outcome, because the whole InDesign lane keys off structure.
- **Straight quotes, double hyphens, three-period ellipses.** Normalize to curly quotes,
  true em dashes, and single ellipsis characters. `manuscript-finisher`'s
  `scripts/normalize_typography.py` does this pass.
- **Empty paragraphs used as spacing.** Delete them; spacing belongs to the style. They
  become stray empty `ParagraphStyleRange`s that shift the composition.
- **Tabs and manual line breaks inside paragraphs.** Strip. Indentation is a style property.
- **Section breaks used for page breaks.** Note where they were — they usually mark chapter
  starts, which the InDesign build needs to know — then remove them.
- **Tracked changes and comments.** `pandoc --track-changes=all` shows what is pending. Never
  silently accept or reject them; ask the author, because a rejected change can be a real
  edit they meant to keep.
- **Two spaces after a period.** Collapse to one.

## Fonts are the handoff's most common failure

The .docx names fonts the recipient may not have licensed, and IDML does not carry fonts.
Decide the faces deliberately, then tell the recipient exactly which ones and where to get
them. A missing font opens with pink highlighting — the file works, it just looks alarming,
and an unwarned recipient reads it as a broken deliverable.

## Round-trip warning

There is no path back. Once the designer edits the InDesign file, the .docx and the markdown
are historical, and regenerating overwrites their work with a new untitled document. Say so
in the handoff README, in one sentence. If edits will keep coming from the author, ship ICML
(which re-places into their existing layout) rather than IDML.

## Package to hand over

```
<title>.idml            or  <title>.icml
Links/                  images, if any, as real files
<title>-proof.pdf       what it looks like composed
README.md               fonts needed + regeneration one-liner + the round-trip warning
```
