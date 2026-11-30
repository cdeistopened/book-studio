# Plates & images in print interiors

*Load when the book carries plates, diagrams, photographs, or illustration spreads.
Sources: Catholic Land Movement pamphlet (2026-06-30), Guide Abrégé image rounds
(2026-08-04/05). Scan acquisition itself: `scan-sourcing.md`.*

## Sizing and placement (the author's recurring asks, now defaults)

- **Fill the measure.** Diagrams and plates sit as large as the margins allow; a plate
  floating small in white space reads as an error. Enlarge to the text-block width/height
  minus caption, verify with the bbox sweep.
- **Captions go BELOW the image, small and centered — never beside it.** Side captions
  steal image width. (Guide Abrégé p54: side-caption cards → stacked full-width images,
  approved immediately.)
- **Facing pages sharing a component match exactly.** If a spread's verso and recto both
  carry plate-cards, restyle both when you restyle one — a spread is one design surface.
- **Center plates truly** — compute against the text block, not the page; a `translateY`
  nudge that "looks right" at one zoom is a hack that drifts. Fix the geometry.
- **When a plate looks wrong on the page, suspect the ASSET before the placement.** A plate
  cut from a magazine scan carries whatever the crop box decided months ago, and a crop that
  clipped the subject is invisible once the file is named and filed — it just looks like a
  layout bug. CLM pamphlet, 2026-08-05: the St Benedict divider was reported as "truncated at
  the sandals"; the placement code was correct and the *asset* was cropped at the ankles,
  discarding a whole bird that the source filename literally named
  (`..._Saint_with_PAX_book_shovel_bird.jpg`). Check: open the source scan, find the ink bbox
  (`np.array(img) < 120`, rows/cols with ink), compare against the recorded crop box in the
  staging `SOURCES.txt`. Re-cut with ~20px of paper margin rather than nudging the frame.
- **Every plate a book uses must be traceable to its scan and crop box.** The re-cut above was
  possible only because `_hires-*/SOURCES.txt` recorded `source scan → crop box → out px` per
  file. Keep that table; a plate with no provenance line cannot be repaired, only replaced.
- **Crop dead borders out of the render canvas, not the drawing.** A plate with 5–8% white
  border renders smaller than its box suggests; crop at the generator (regenerable) rather
  than editing source art.
- **Period plates print 1-bit pure K** — no alpha, no soft masks (RGB+softmask "line art"
  sprays gray on KDP's press). Composite onto white, level the light point.
- Plate resolution floor: 300 ppi at printed size. An archive-ceiling image (e.g. 245 ppi)
  must shrink until it clears, or ship with the compromise documented.

## Facing-page illustration spreads (validated 2026-06-30)

- **Art on verso / text on recto:** illustration `<section>` gets `break-before: left`,
  opener-text section `break-before: right`. Frontispiece-facing-title works the same.
- **Parity blanks are the trap.** Two consecutive forced-side breaks insert a blank whenever
  the prior section ends on the "wrong" side. Fix: end-of-section tailpieces flow IN-COLUMN
  (`<figure class="tailpiece">`, `break-inside: avoid`, emitted inside the section body) —
  they sit below the last text when they fit; no forced break, no blank. Keep a plate
  full-page only where it lands cleanly. Then run the blank census (gate battery) — only
  conventional blanks should remain.
- **Drop caps:** Paged.js renders `::first-letter` unreliably off the first child — wrap the
  letter in an explicit `<span class="dropcap">` and float it.

## Honesty rules

- **Plate provenance:** read the artist off each plate/source archive — don't assume one
  artist for a whole set (C&P: Philip Hagreen, *John* Hagreen, and H.R. = Harold Robbins all
  present).
- **No fabricated epigraphs:** grep the corpus before printing a quotation under a name — a
  popular paraphrase is not a verbatim quote.


## Restoring scanned plates

Gray, muddy or low-resolution period art: run the `print-reimpression` skill (faithful black-on-white re-ink via Codex image_gen). Never use photo super-resolution on line art.
