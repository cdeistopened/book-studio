# Tables in print interiors

*Load when the book carries tables — scored charts, ledgers, catalogs. Distilled from the
Strength Code (5×8, 20+ scored performance tables, 2026-07-23 → 2026-08-05).*

## The prime rule: a table wider than the measure is a CONTENT problem

CSS buys a few points (header sizing, gutters) and then stops. If a table's content minimum
exceeds the measure, **split anything over ~7 columns into two captioned tables at the
manuscript-generation step** — the canonical source keeps the faithful wide original; the book
gets the split. This is what fixed the Strength Code after three failed CSS attempts
(widest page 362pt → 325pt).

## nowrap: the refined form (2026-08-04)

- **Blanket `white-space:nowrap` on all cells is forbidden** — it shipped six off-trim tables
  in one build.
- **The working form:** nowrap the scored **data** cells only; exempt long-content rows
  (`tr.record { white-space: normal }`). The real overflow culprits are Record/summary rows
  with long parentheticals. Mid-value wraps (`10.000 / km`) pull back to one line and the
  table stays inside the measure.
- Gate every use with the bbox sweep (`assets/gates/`). No exceptions.

## Sizing and layout

- **Size the headers, not the body.** Shrinking body font changes how headers wrap and can make
  the table *wider* (measured: 358pt → 365pt). A single unbreakable header word drags the
  whole table off the page.
- **One-page plates:** a scored chart that must not split gets its own page — running head
  suppressed, folio kept, table vertically centered. Book-wide consistency: if one chart is a
  plate, all its siblings are.
- **A chart spilling to a second page** usually means one exempt-row fix (above), not a layout
  redesign. Check the spill row's content first.
- **Check retypeset tables against the original scan.** Two real recoveries on one book: a
  "never photographed" scorecard plate that DID exist in the scan (its Performances/Points
  column structure had been silently dropped), and a stranded sentence fragment that the
  original's multi-page ledger plate had interrupted — the fragment belonged mid-sentence.
  When a table page reads oddly, the scan is the arbiter.

## Family/class headers (catalog books)

When a repeating family label heads each table group ("MARCHE.", "COURSE." …), set them
identically book-wide (centered small-caps head), and make a stranded label impossible with
`break-after: avoid` on the label class.
