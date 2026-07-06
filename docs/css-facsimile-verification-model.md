# CSS Facsimile — State of the Machine

*2026-07-06. What exists, how the dynamic workflow runs on the next issue, and where the verification burden actually sits (Claude vision vs. cheaper vision vs. plain code).*

**The short version:** the machine is real — a skill + rulebook + gate suite proven on 16/16 pages of v11n3, with five review rounds now distilled into written rules. Most verification is already **plain code, not vision** — and the highest-leverage next move is converting the remaining vision checks into code the same way the flush rule became `measure.py` arithmetic. Frontier vision (Fable) is only irreplaceable for one thing: *discovering defect categories that don't have a rule yet.* A cheaper vision model can take triage, but should never be the last eye.

---

## 1. What exists (the asset inventory)

| Asset | Where | Role |
|---|---|---|
| `css-facsimile` skill | `.claude/skills/css-facsimile` → `Root/.ok/skills/` | Method + staffing + quickstart for any new issue |
| RULEBOOK.md | `v11n3-run/` | The distilled per-page loop — a bench reads this and nothing else |
| PIPELINE.md / LEARNINGS-RUN.md / CALIBRATION.md | `v11n3-run/` | Architecture, rationale, measured exemptions |
| `measure.py` | `v11n3-run/` | Scan-derived arithmetic: cap-heights, flush deltas, gaps |
| Gate scripts | each `pages/folio-NN/build/` | Exit-code checks per page |
| Review studio | `v11n3-run/review-studio/` | Your pair-annotation playground (+ new 3-way `triple.html`) |
| Reference build to clone | `pages/folio-12/build/` | Freshest known-good page lane |

*(Housekeeping note: the skills-reorg had left `css-facsimile` and `facsimile-edition` as broken symlinks — wrong depth, `../../../` for `../../`. Fixed today; content was safe in `Root/.ok/skills/`.)*

## 2. The dynamic workflow for the next issue

Per the skill's quickstart + the phase policy (`book-workshop-intelligence-plan-20260704.md`):

1. **Inputs:** per-folio transcripts (facsimile-edition pipeline) + scans.
2. **Phase A — first 2–3 pages hot:** Fable close-in; every judgment becomes a rule or a measurement. For C&P specifically this phase is already paid — the rulebook covers the page types.
3. **Phase B — production:** Sonnet benches, batched 3–4 pages, sequential, each delivering PDF + PNG + comparison + ledger row. Haiku stays retired.
4. **Phase C — verify:** gates (code) → Fable one-look per page → your studio pass, once, at the end.
5. `pdfunite` + whole-issue gate sweep.

Fix-curve on the reference run: 4 → 1 → 0 → 0 bounces per page as rules accreted. Predicted for issue #2: near-zero Phase A surprises, one short review round for you.

## 3. Where verification actually sits today

**Tier 0 — deterministic code (no model, free, never hallucinates).** Already carries most of the load:

- page-anchor (first/last words match scan) · header-position · clip-guard · marker-guard · quote-parity · vector purity (`pdffonts`/`pdfimages`)
- `measure.py`: bottom-flush deltas (≤0.03in rule), display cap-heights (±0.5pt), gap measurements, title baselines

**Tier 1 — model vision (currently Fable).** Two distinct jobs that shouldn't be conflated:

- *(a) Comparative one-look per page* — "does the render feel like the scan": type color, leader rhythm, art bounding fields, spacing gestalt.
- *(b) New-category discovery* — noticing a defect class nobody wrote a rule for (the phantom column, the footnote overlap, the spurious tabs).

**Tier 2 — your eye.** Taste + the fidelity-vs-deviation calls (e.g. the JANUS gap ruling). Not delegable.

## 4. The edge-case ledger (what five rounds documented)

All in RULEBOOK/CALIBRATION, each with a deterministic check or recipe: multicol phantom-column overflow · pin-at-scan's-break exception · digital carding (per-column leading; killed every "irreducible floor") · footnote height reservation (absolute-position overlap bug) · footnote rules = source convention, not book convention · silently dropped quotation marks (quote-parity gate) · cross-page hyphen seams · one-word anchor drops slipping under clip-guard thresholds · VLM-style over-italicization in transcripts · swash-glyph contamination in measurements · opener-head house band (17.3–18.7pt) · drop-cap standardization · art knockouts (alpha corners, composite-QA on the page) · localStorage stale-annotation trap in the studio.

Round 5 (in flight — three Sonnet benches) is adding: spurious paragraph indents, header-top alignment, top-margin-follows-scan-bottom-stays-constant, footnote font sizing, plus a measured all-16-page flush sweep.

## 5. Cheaper vision: what I'd delegate down, and what not

**The honest finding: the cheap "vision model" is usually no model at all.** Every defect class you've flagged, once understood, became detectable by pixel arithmetic on binarized crops — ink-row profiles (flush, top margins, header heights), first-line left-edge x-positions (the round-5 tabs), column-edge scans. That's the pattern to continue: *each new defect class gets a Tier-0 check, not a standing vision task.*

Where a cheaper VLM (Gemini 3 Flash tier, ~free) genuinely fits:

- **Triage-only second opinion:** crop-pair "same/different/suspicious" flags across every page before Fable's one-look — cheap way to rank which pages deserve the careful eye.
- **Constraints from our own memory:** VLMs at full-page scale silently auto-correct text (they read what *should* be there), so never use them for glyph/text verification — crop + 3× zoom for anything textual, and text truth stays with the Tier-0 extract-and-compare gates.

Where cheap vision should **not** go: final faithfulness sign-off (that's Fable's one-look) and new-category discovery (weak models miss what they don't have words for — the entire Haiku lesson generalized).

**Net:** the system is already ~80% code-verified. The remaining Fable vision cost is small (one look per page) and buys exactly the thing that has caught every escaped defect so far. I'd add the cheap-VLM triage layer only when we scale to multi-issue batches, where ranking pages by suspicion saves real Fable passes.
