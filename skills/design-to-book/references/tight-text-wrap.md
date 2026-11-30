# Tight text wrap: text that follows a drawing's outline

*Load when a drawing with an irregular outline (a horn, antlers, a stem, a jet of flame) should
have the text run up to it line by line, instead of sitting in a rectangle of white. Source:
Physica Book I and Book VII proofs, 27 Oct 2026 (Charlie: "a unicorn or a dragon, and we wanted
the text to wrap around the horn").*

## The method (works in any HTML/CSS pipeline: Paged.js, the Physica engine, a web page)

1. **Cut the drawing out.** Flood-fill the white ground from the image's edges to transparent;
   white *inside* the drawing (a unicorn's face, pearl dots) stays opaque because the fill never
   reaches it.
2. **Measure the ink.** Slice the cut-out into ~120 thin horizontal bands and record where the ink
   starts (and ends) in each.
3. **Step it to the line grid.** For each text line, take the ink in that line's band *plus the air
   above and below it*, and put the text edge `air` short of the leftmost ink. The result is a
   `shape-outside: polygon(...)` with one step per line.
4. **Float a full-column box** carrying that polygon, with the picture absolutely positioned inside
   it. Text in the host paragraph runs up to each step.

`assets/tight-wrap/tight_wrap.py` does all four and prints the HTML snippet:

```bash
python3 <skill>/assets/tight-wrap/tight_wrap.py drawing.png --col 205.5 --lh 13 --lines 11 \
        --width 200 --side right --cutout drawing-alpha.png --demo /tmp/wrap-demo.html
```

Put the printed `<span class="tight-wrap …">` at the very start of the paragraph the drawing should
sit in, and add `p:has(> .tight-wrap) { text-align: left; }` to the book CSS. `--demo` writes a
preview page with sample text on the baseline grid; open it before placing the drawing in a book.
The Physica engine has the same logic built in (`--wrap tight`, `engine.js tightPolygon`, per-spot
height in `assets/spots/bookN/sizes.json`).

## Rules (each one was a visible defect first)

- **One side only.** CSS wraps text down one side of a float. Text on both sides of a horn in
  mid-column needs hand-computed lines (every line set as its own block); don't. Instead draw the
  picture with an open, irregular side facing the text and set it against the column's outer edge
  (`--side right` on a recto, `--side left` on a verso, or mirror the art).
- **Commission for the wrap.** Tell the image model which side is open: "weight the drawing to the
  right; its left side open and irregular so a column of text can follow its outline." A drawing
  that is wide at the bottom (a stag standing on a clump of plants) leaves blank lines there.
- **Step per line, not a smooth contour.** `shape-outside: url(cut-out.png)` with `shape-margin`
  follows every pixel: lines start at ragged sub-line positions and slivers appear. Stepping on the
  baseline grid, with the air applied above and below each line, reads calmer.
- **No slivers.** A line shorter than about three words (66 pt at 10/13) is left empty rather than
  set (`--sliver`).
- **Set the host paragraph ragged.** Justified two-word lines beside a drawing open rivers. The
  ragged paragraph is a few lines and does not show against justified text around it.
- **Keep the drawing's shape when the width is capped.** If the width limit binds, take the height
  from the width (`h = w × aspect`). Stretching the ink profile over the full float height puts
  every step on the wrong line (the first Physica unicorn build did this).
- **Floats taller than their paragraph can jump columns.** A float (a tight-wrap box, a three-line
  drop initial) that does not fit at a column foot is carried to the next column while its text
  stays behind. Check that the float and its paragraph's first line share a column; if not, keep
  the paragraph with the next (`break-after: avoid`) and re-lay (Physica `fixInit`).
- **Paged.js:** a float cannot split across pages. Keep tight-wrap drawings out of the last lines
  of a page, or let the paginator move the host paragraph.

## When not to use it

Small spots (a roundel, a corner sprig) read fine in a plain rectangle of air. Save the tight wrap
for large drawings whose outline is the point: horns, antlers, necks, flames, tall stems.
