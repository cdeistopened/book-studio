# The rework pass — applying an author's markup round

*Load whenever you are changing a book that has ALREADY been reviewed or shipped —
playground comment rounds, proof corrections, parity passes. This discipline is what made
the 2026-08-04/05 five-book rounds trustworthy: three agents, 28 comments, zero regressions.*

## The three laws

1. **Reproduce before you edit.** Rebuild the shipped PDF from the build tree and confirm
   it matches **byte-identical** (or raster-identical if packaging like qpdf salts bytes)
   BEFORE any change. If you can't reproduce it, you are in the wrong lane — STOP and find
   the true build tree. (Twice this round the "obvious" build was stale: an -KDP variant
   turned out to be the same file through `qpdf` repair; a superseded package looked
   canonical.)
2. **Never overwrite the reviewed baseline.** Output to a new dated package
   (`kdp-package-YYYYMMDD/`, `rework-YYYYMMDD/`); promotion into `current/`/uploads happens
   only on the author's approval, with the prior files archived first.
3. **Prove the blast radius by raster-diff.** Render every page of baseline and rework at
   ~60–90 dpi and diff: the changed-page list must equal the intended-change list. The
   strongest form of proof is a pair of *identical* renders bracketing the change
   ("BEFORE-p17 and AFTER-p17 are the same file") showing nothing downstream moved.

## The pagination lock

The author's imagery and page references are placed by hand; a casual +1 page shift
invalidates all of it, plus the spine, plus the cover wrap.

- **Absorb insertions against existing blanks.** New front-matter pages (a motto page, a
  publisher's note) trade against conventional blanks so the count holds and Chapter I
  stays put. Do the slot arithmetic explicitly before building.
- When absorption forces a compromise (an opener moving to a verso, an epigraph landing on
  the facing verso instead of its own recto), **take the compromise, flag it prominently,
  and document the escape-hatch version** (the +2-page literal build) in RESULTS. The
  pagination lock outranks literal placement wording — but the author gets the veto.
- If the count MUST move: even count, recompute spine (per the book's actual paper stock —
  read the locked spec, don't assume cream), rebuild the cover wrap, and say so first.

## Deliverable shape (per round)

- The new package: interior (+ cover if recomposed) + README + `RESULTS.md` with
  **per-comment dispositions** — including comments deliberately not chased, with reasons.
- `qa-evidence/`: BEFORE/AFTER renders of every commented page (and facing pages where
  alignment was the issue).
- Full gate battery green (`assets/gates/run-gates.sh`) plus the raster-diff.
- Anything discovered but out of scope → flagged in RESULTS, never silently fixed.

## Recurring root causes worth checking first

- **Stale copyfit:** any CSS/manuscript edit postdating the last copyfit/spread solve
  invalidates the solve — re-run the solver, don't hand-tune the symptom. (A one-line
  spread misalignment traced to an opener edit made after the last solve.)
- **Structural cuts shift splice indices:** rethread scripts that inject sections by index
  (a ToC, a frontispiece) break silently when an earlier section is removed — the injected
  block lands INSIDE a neighbor, stealing its recto and skewing ToC folios by one. After
  any structural cut, verify every splice anchor; prefer anchored-by-marker over
  by-index splices. `target-counter` folios self-correct once structure is right.
- **After-layout display hooks** (e.g. stripping a page-top subhead margin post-pagination)
  convert layout space into foot slack. Zeroing at layout time repaginates; the count-safe
  fix is exempting specific instances via stable slug classes so the space reads as a
  deliberate sink.
- Solver CLI traps: a `--rounds`-style flag whose absence yields `NaN` makes the solver
  silently do nothing — always pass it explicitly.

## Separate review and print exports (30 October 2026)

Retain the linked review/digital PDF and derive the annotation-free PRINT upload with
`assets/print-export.py`. Compare the new linked PDF to the reviewed baseline to identify
intended editorial changes, then prove linked-new → PRINT-new raster parity on every page.
Run `assets/gates/print-interactivity.py` on the actual upload path; zero remaining links,
named destinations, widgets, actions, and unsupported interactive objects is a hard gate.
A changed bio is an editorial difference; removing link metadata is not permission to alter
printed note markers or text. Preserve both previous exports in the dated rework package.
