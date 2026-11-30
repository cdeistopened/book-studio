---
name: manuscript-finisher
description: Layered proofread & copyedit for finished manuscripts. Covers spelling,
  grammar, style, internal consistency, voice, & Chicago-style line edits. Use to
  "proofread/copyedit/finish manuscript", enforce style, or ensure consistency before
  typesetting.
---

# Manuscript Finisher

Finishing pass for a manuscript that is **content-complete** and headed for layout. The point is to spend tokens only where judgment is needed: cheap local tools do the mechanical work; agents do the thinking.

Default style guide: **Chicago**. Default typography (house): curly quotes/apostrophes (' ' " "), tight em dashes (word—word). Both are configurable in `config/`.

> **Note on spaced dashes:** `scripts/normalize_typography.py` converts spaced dashes to tight em dashes (`word—word`). If your house style uses spaced en dashes (` – `), customize or skip that rule before running Layer 1.

> **Corpus books ("in his own words", added 7 Nov 2026):** the author's quoted words are source, not copy. Run every layer on editor text only (questions, preface, intros, captions, notes); leave spelling, grammar, numerals and punctuation inside his passages as the source has them, and re-run `provenance-check` after the pass.

## The four layers (high token-efficiency → high judgment)

### Layer 0 — Deterministic report (zero tokens)
Two local engines, no API:
- **LanguageTool** (`languagetool` CLI) — the open-source "Word grammar & spelling." Grammar, agreement, spelling, comma rules, repeated sentence openers.
- **Vale** (`vale`) — prose **style + consistency**: repeated words, house typography (straight quotes, spaced em dashes), and any custom rules.

Run it:
```bash
python3 scripts/run_lint.py <chapter>.md [more.md ...]      # human report
python3 scripts/run_lint.py --json <chapter>.md             # machine report
```
Output splits every hit into **AUTO** (mechanical, safe) and **REVIEW** (judgment). Spelling is filtered against `config/allowlist.txt` (proper nouns / domain terms — extend it per project; unknown real words flagged once go in here, not into prose changes).

### Layer 1 — Mechanical auto-fix (cheap)
- **Typography** is fixed deterministically (no agent):
  ```bash
  python3 scripts/normalize_typography.py <chapter>.md      # straight→curly, spaced em dash→tight, double spaces, space-before-punct
  python3 scripts/normalize_typography.py --check <file>.md  # preview counts
  ```
- The agent then applies the remaining **AUTO** items from Layer 0 (clear typos, obvious agreement slips), and **leaves every REVIEW item for Layer 2/the human.** Never auto-apply a REVIEW item.

Re-run Layer 0 after fixing; AUTO should drop to ~0, leaving only REVIEW.

### Layer 2 — Agentic construal-level passes (parallel subagents)
Spawn one agent per lens over the **whole manuscript** (not per chapter — these need cross-chapter view). Each returns findings only; it does not edit. Lenses:

1. **Redundancy + internal consistency (macro).** Stories/frameworks/quotes repeated across chapters (full retell vs. callback); names/dates/ages/numbers that contradict each other across chapters (e.g. "three years" vs "five years"; a surgeon named two ways; a place spelled two ways). This is the lens the linters cannot do.
2. **Voice + AI-tells (register).** Does it sound like the author? Check against your project's voice spec and AI-tell patterns. Flag staccato piles, correlative "not just X but Y," manufactured framing, post-quote summary, hedge stacks.
3. **Line-level copyedit adjudication (micro).** Take the Layer-0 REVIEW list and rule on each: which LanguageTool/Vale flags are real (apply) vs. false positives or intentional voice (reject, with reason). Enforce Chicago consistency on numbers, hyphenation, serial commas, capitalization.

Orchestrate with the Workflow tool (pipeline by lens) or a `parallel()` Agent fan-out. Keep each agent read-only; collect structured findings.

> **Output cap (learned the hard way):** the copyedit lens must return a **prioritized, capped list (top ~40 APPLY items + grouped REJECT reasons)**, NOT every lint hit verbatim. A full book can produce 150–200+ REVIEW flags; dumping them all exceeds the 32K subagent output limit and the agent dies silently. For exhaustive coverage, page the REVIEW list per-chapter across several agents rather than one agent over the whole book.

### Layer 3 — Synthesis
Merge into one report: **applied** (what Layer 1 + confirmed Layer 2 fixes changed) and **flagged** (judgment calls for the author — name, location, the one-line decision). Mirror of the editor's-log pattern. Then the manuscript is ready for the interior build (`design-to-book` / Paged.js).

## Process (typical run)
```
content-complete chapters
   ↓  normalize_typography.py  (Layer 1 typography)
   ↓  run_lint.py             (Layer 0 report)
   ↓  agent applies AUTO, holds REVIEW   (Layer 1)
   ↓  parallel subagents: redundancy+consistency · voice · copyedit   (Layer 2)
   ↓  synthesis report: applied + flagged   (Layer 3)
   → hand to layout
```

## Two standing checks Charlie added on the Ten Commitments chapter review (2026-08-25)

**Never surface a typo for him to see.** His words: *"You should never surface these kinds of typos
for me to see. At a minimum you should go through and do the typo fixes before I even look at it."*
A chapter card in his column has already been through Layer 0/1 with AUTO applied. Handing him a
review surface that still carries mechanical errors spends his attention on work the pipeline was
built to do. Fix first; his pass is for judgment, not proofreading.

**Add these two to the per-chapter check list**, because both recurred across chapters and he
wanted them caught in bulk rather than chapter by chapter:

- **Throat-clearing scaffolds.** The pattern *"Here is the practice. Here is the tool. Now the
  question that matters."* and its variants — announcing the move instead of making it. Strike
  them; they read as an outline that survived into the prose.
- **Punchy-sentence pileups.** *"Way too many punchy sentences in a row."* Short declaratives are
  a seasoning; four or five consecutive ones flatten the chapter into a slogan wall. Vary the
  cadence.

Also watch for **orphaned fragments and collaborator edits that were never papered over** — multi-author passes often leave seams across chapters. When a fix applies manuscript-wide, do it in bulk in one pass rather than surfacing it once per chapter.

## Config
- `config/.vale.ini` + `config/styles/Manuscript/*.yml` — house typography + repetition rules. Add Chicago/proselint packages with `vale sync` if network/disk allow (optional; the built-ins + custom rules work offline).
- `config/allowlist.txt` — proper nouns/domain terms the spell-checker must not flag. **Extend per book.**

## Notes
- LanguageTool runs on a markdown-stripped, line-preserving copy so line numbers map back to the source.
- House style allows em dashes (set tight); the EN_QUOTES/DASH LanguageTool rules are disabled so they don't fight the normalizer.
- Borrows from judge-based chapter quality checks, voice/AI-tell specs, and cross-chapter redundancy analysis.

## Final proofread fan-out (added 2026-07-08, validated on Ten Commitments 41K words)

For the last pre-print read of an ASSEMBLED manuscript (post-finishing), a report-only fan-out works better than re-running the full finisher: **6 Sonnet section-proofreaders (~200–300 lines each, strict scope: typos/grammar/typography ONLY, max-40-findings cap) + 1 whole-book consistency agent** (fact repeats, name spellings, number style, chapter-title wording vs. the intro list, story duplication). Findings compile into a `PROOFREAD-REPORT-<date>.md` with tiers: must-fix / verify-with-author / mechanical batch / **false positives cleared**. Gotchas:

- **Check the book's own coinages before accepting a "garbled" flag.** Agents flagged "pristine RxN" and "the transporter" as errors — both were the book's own terms. The lead reviews every garble-flag against the full-book vocabulary before it reaches the report.
- **Batch fixes by exact-string replace fail on invisible NBSPs.** "Dr. Walter Longo" wouldn't match because the source had `Dr.\xa0Walter`. Assert each replacement's count==1, and when a match count is 0, grep the target words separately and print the `repr()` context before concluding it's absent.
- **Agents' age/date math flags beat prior "verified" notes.** The consistency agent caught a "thirty-seven years earlier" that a previous finishing pass had signed off — re-derive the arithmetic from the manuscript's own statements, not from the earlier log.
