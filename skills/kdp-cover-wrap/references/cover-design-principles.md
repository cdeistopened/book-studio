# Cover Design Principles — the house wiki

Distilled from every cover session in the vault, 2026-03 through 2026-09: Ten Commitments (two full concept campaigns), the CLM Publishing imprint (Rerum Novarum, Quadragesimo Anno, CLM pamphlet, Pius XII, Our Lady's Ranch), the Cross & Plough facsimile series, Guide Abrégé, and the dairy-sheep book. Quotes are Charlie's own words unless noted. This document is a taste-and-craft layer; the mechanics live in `../skills/kdp-cover-wrap/`.

Rule zero, inherited from every project: **treat this wiki as live.** When a session produces a new ruling, write it in with a date and source.

---

## 1. The commission — settle these before designing anything

**Trim size is the load-bearing decision, and it is irreversible.** A published paperback cannot be re-trimmed. Spine width, margins, back-cover space, and the whole wrap cascade from it. Get the trim ruling first; everything else is rework if it moves. — *"We're gonna have to refit everything to 6x9, including the covers, etc… The spine is going to change everything."* (CLM reprints, 8/03)

**Get reference covers from the author/client before generating.** Richard was asked repeatedly for 2–3 covers he likes; when they finally arrived (Atomic Habits, The Wager) the work converged fast. Use the reference as a style source, never a copy target — *"We don't want to just totally rip it off, but big, the 10 commitments, big writing."* (Ten Commitments, 8/24). Run an explicit anti-rip-off check: change palette temperature, typeface class, and motif from the reference (cover-concepts-20260804).

**Fetch the real reference image, don't describe it from memory.** Pull the actual jacket at full resolution as the style reference; a text description or an AI approximation drifts on proportion, color, and subject. (Ten Commitments 8/24; OpenEd newsletter 8/25)

**Cover iteration is real scope, not a finishing step.** Two campaigns and ~9 dated sub-explorations preceded the Ten Commitments final. Plan for rounds, and name the escalation valve up front: *"You send me some covers by email. If we cannot agree on one, we hire a designer."* (8/25)

**Register comes from the book's audience, not from cover fashion.** The Ten Commitments brief: *"Premium and quiet — a serious trade book, not a wellness brand. No clichés, no fake badges, no 'secret method.'"* Richard's no-horn-blowing rule extends to the cover. Amazon-thumbnail legibility is a hard constraint, stated in the same breath.

## 2. Concept and art direction

**Name a real design lineage or the model gives you the AI-template cover.** The clearest before/after in the archive: four directions all failed the same way — *"the same timid AI-template: Trajan caps centered top, one symbol floating in a cream void, author tracked out at the bottom… a logo dropped in whitespace, not a cover."* The fix that worked (cover-concepts-v2, 6/17): lead the prompt with composition and format (full-bleed, edge-to-edge, not a 3D mockup); name a lineage (Penguin Press/gray318, Saul Bass, Alvin Lustig, riso, letterpress broadside, FSG photographic); commit to full-bleed, type-as-image, or a real designed object — never symbol-in-whitespace; and name a real print technique (deboss, halftone, torn paper) so it reads designed, not generated.

**Real art beats AI-styled art.** When a classical-painting look is wanted, source actual public-domain paintings — *"for the cover concepts I want actual paintings please, from real artists, public domain etc."* (8/24). Art picks come back by concrete name and get confirmed the same way: *"RN — use the gleaners art. that one is good," "QA do the homer art."* Surface alternates by the same artist before committing.

**Breadth first, converge later.** *"I want to try a wide variety first before we nail down."* Draft several text-prompt layout directions before generating; 2–3 seeds per direction per engine; one contact-sheet pick session; full wrap only for finalists. Run at least two engines in parallel (Gemini + GPT Image 2).

**For facsimiles and reprints: faithfulness over reinvention.** When the original cover is decent, imitate it as closely as the tooling allows — borders, seals, period type — using the scan itself as the working substrate. (CLM pamphlets, 8/22)

**Authenticity lives where the reader touches the object.** When faithfulness-to-object and reading experience conflict, put the period look on the outer wrap and keep the interior clean: the Cross & Plough grey-stock ruling — grey ink inside "looks muddier than real grey stock ever did"; *"it's not gray ink… it's just going to be the cover wrap."*

**IP on historical art is a design constraint, not a footnote.** Reuse as illustration is fine; resetting someone else's cover as production artwork risks expropriating IP you don't own.

## 3. Typography and layout

**One display face + one body face, maximum two families.** Pick era- and register-appropriate faces (the CLM COVER-SPEC: Trajan Pro "is the Catholic-publishing default"; geometric-modern sans like Futura/Montserrat is "wrong era"). Never two display faces side by side, no brush scripts. Ten Commitments runs Didot/Bodoni display over a clean sans support.

**The title is big.** *"Big, the 10 commitments, big writing."* And the subtitle is legible, not decorative — corrected twice in one session: *"The subtitle shouldn't be too small either."*

**Type is set live, never baked into generated art.** *"For the painting ones you can do the front cover text in html etc."* Panels are art; typography is HTML/InDesign on top. This is the only way spine text, subtitles, and credits stay sharp and editable. (Same doctrine as kdp-cover-wrap: **panels are art, the wrap is math**.)

**Spacing is a rhythm system, not per-element nudges.** Consolidate stacked CSS patches into one stylesheet; use smaller gaps within related groups and larger gaps between them; give rules clearance from descenders; keep related typography consistent; balance the bottom third so the author line belongs to the composition. Review horizontal measures as well as the vertical stack. The September v11 measurements were one solution; use the current Composition checks in the skill rather than repeating those numbers.

**Layout decisions precede generation.** *"Come up with a few text prompt layouts first before we try to generate the images for the cover."* Typography and composition are cheap to iterate as text; image generation is not.

## 4. Color and grounds

**Let the art carry the color story.** Don't add a colored band behind the title; if the art fights the type, use a gentle top-gradient darken (0→30% black), never a solid bar. Back covers dim the same art 25–40% behind text rather than switching to a flat block. (CLM COVER-SPEC)

**Grounds are rich and committed, never the pale AI default.** The redwood-cover round: deep flag-blue over pale dusty blue; explore near-black, deep forest, warm ink, oxblood, bone — and reject the default AI gradient glow. (design-cover, 7/06)

**B&W is acceptable when the printer constrains it** — ask the printer's capabilities before polishing a color design that may be flattened. (8/24)

## 5. Words on the cover

**Quotes are verbatim-locked.** A real quotation on a back cover got silently replaced with an invented continuation and had to be re-flagged twice: *"Do not revert to the invented Vergil continuation."* Any quotation on a cover carries a verify-against-source step every time the file is touched. (Pius XII, 8/19)

**No invented endorsements, ever.** Layout-test blurbs are allowed only when unmistakably labeled as samples on both the card and the artwork, and must be replaced or removed before print. (Ten Commitments, 8/26)

**No horn-blowing.** The credential grounds, never displays. Category lines, imprint marks, and bios follow the same restraint as the interior.

## 6. KDP mechanics — the math layer

Details and scripts: `../skills/kdp-cover-wrap/`. The rulings that came from experience:

**Reuse the plumbing, never the numbers.** Every book recomputes trim, spine, bleed, and barcode geometry fresh — *"Pamphlet wrap geometry is 11×8.5 with no spine; the RN Gleaners builder is 6×9 with a 0.145in spine — reuse the plumbing, not the numbers."* Spine width = page count × per-page factor (0.002252in for white, cream differs); bleed 0.125in on outer edges; live text ≥0.25in inside trim; barcode box 2.0×1.2in lower-right of the back panel.

**Measure against KDP's own preview, not the spec sheet.** The Cross & Plough barcode-collision bug was found by downloading KDP's rendered cover preview and measuring it; the fix became named tolerances in a gate script (required clearance 1.45in, safe 1.55in). Draw interior boundaries from Amazon's official templates — *"I do want to draw the boundaries around the interior according to the standard amazon templates."*

**The wrap stays provisional until the interior page count locks.** Never present a spine as final while chapters are still moving. Regenerate the wrap from the locked interior as the second-to-last step.

**ISBN mechanics are the publisher's, not the agent's.** KDP mints ISBNs when Charlie creates the title in his account; "correct back cover" means space reserved, and this book uses its own ISBN — never the free KDP one.

**Known rendering trap:** Chrome flattens inset box-shadow when printing HTML covers ("cover images are rendering all dark — it's happened before, we need to log the fix"); the gradient workaround is documented in design-to-book/kdp-cover-wrap.

## 7. Generating panels with AI — the prompt playbook

From the dairy-sheep leaf-cover playbook plus the Ten Commitments campaigns:

- **Safe-zone preamble on every panel prompt** — the outer ~9% of every edge of a 2:3 panel carries no text or critical ornament, background only.
- **Five-part prompt structure, in order:** safe-zone preamble → paper/background with explicit hex and grain ("no border, no trompe-l'oeil paper") → composition → typography as a numbered list with exact strings → exclusions → aesthetic touchstones.
- **The exclusions list is not optional** — the model invents credential lines and publisher marks unbidden; ban them by name.
- **Models can't count.** Ten growth rings, ten items, ten anything: hand-emphasize the count in post or via composited overlays; never trust the generator to hit an exact number.
- **Strip em dashes from any copy passed to an image model** — they render as literal glyph garbage.
- **Known pitfalls:** type drifting too big/small, cream hex drifting to beige, paper-within-paper rendering, ornament overwhelming type. Zoom to full resolution and read every word before showing anything.

## 8. The review loop

**One playground per book, cover through interior, one-click submit.** Bifold recto/verso spreads, the Workbench bun-server submit pattern — *"a playground for each one where I can review from cover through the interior… just hit 'submit' like in workbench."* Combined single PDF per title (cover + interior spreads) for scroll-through review.

**Version every filename; never overwrite a render.** Browser caches serve stale bytes on same-name overwrites — to Charlie and to your own verification.

**Purge stale versions before staging a review.** Twice a wrong or outdated cover reached review: *"this is all using super old stuff… let's try to purge or archive the old ones that are tripping you up."* Only current candidates are visible; superseded work is archived, not deleted.

**A fix propagates downstream or it isn't done.** *"Replace those on the covers in the playground, and then rebuild the IDML files and PDFs derived from them."* Regenerate every derived artifact in the same turn as the fix.

**Rulings reference concrete things.** Approvals and rejections come back by visual description and name ("framed picture with a drop shadow," "the gleaners art") — keep rejected variants findable so they can be recalled, and never regenerate from scratch what he already ruled on.

**Bake corrections into the skills as they happen** — *"not for insane edge cases, just things that would likely come about later."* That instruction is why this wiki exists; keep honoring it.

---

## 9–11. Session rulings — 2026-09-01 (Claude Design: front v12 → wrap v9)

Recorded by the design session itself; condensed here. The mechanics live in `../SKILL.md` § "Session learnings — 2026-09-01", `../../design/references/measured-type-fitting.md`, and `../../design/references/baked-raster-assets.md`.

**Never fake a condensed face with `transform: scaleX/scaleY`.** v11 squeezed Didot to 82% wide and 130% tall — on a didone that destroys hairline/thick contrast and serif bracketing, visible in print at any size. Use a face that is narrow by design (v12: Oranienbaum, filling the same measure at 233px — bigger and honest). Charlie, 9/01.

**Fit by font-size, never by geometry.** A measured fit pass (`data-fit`, `data-fit-grow`, `data-fit-role`, `data-fit-measure`) permanently fixed the recurring "subtitle overflows the trim" bug that hand-tuned px never fixed.

**Flat ink beats rendered relief — but don't flatten the client's artwork to fix a rendering tell.** The first pass replaced the textured gold numeral with flat ink to kill a drop shadow; Charlie's correction: keep the image, drop only the shadow. Two decisions, not one.

**Cream paper needs real texture, and a CSS gradient is not it.** Generated laid paper (pulp mottling, thousands of short fibres, felt flecks, grain, raking-light falloff) at ~900×1440 scaled up; navy needs a stronger vignette than cream.

**Spacing is a hierarchy, not per-element nudges.** The September pass used a 48px module and fixed panel margins; those measurements are historical, not reusable defaults. Review both axes on each finished panel: balanced ink margins and text measures, smaller gaps within groups, larger gaps between groups. Distribute available space deliberately rather than allowing one collector gap to leave the top crowded and the bottom loose. Include the actual-size barcode in review, and assess hardcover within its visible face and hinge limits. See the skill's Composition section for the before/after check.

**Judge type pairings on identical grounds, thumbnail under each.** Filling the same 1408px column: Oranienbaum 233px, Bodoni Moda 182, Playfair 175, Prata 165. "The title is big" is about the measure, not the point size.

**The cover copy is one sentence; layout must not reorder it.** Kicker-above-title read "A Health Maintenance Guide to / COMMITMENTS". Order is fixed: numeral, title, rule, kicker, subtitle, author.

**September case outcome: grow existing art instead of adding filler.** Enlarging the numeral resolved that version's gap above the author. Other layouts may need changed group positions, text measure or leading, or may benefit from deliberate negative space.

**Fewer fonts is a real fix.** Charlie: "the author looks a little boring… same font as commitments… fewer fonts across the board." Two families: Oranienbaum (title, kicker, author, spine), Bodoni Moda (subtitle, back cover).

**Darken the flourishes.** Rules at #8f6512 on cream / #c69a3c on navy; the gold numeral is the only bright gold.

**Author the wrap at the front panel's dpi (320).** 1600×2560 drops in 1:1. Spine = pages × 0.0025in × 320; page count is a tweak that re-solves every offset; captions are outputs of the solve, one inch value everywhere.

**Never put a colour break on a fold.** KDP spine shift is up to 0.0625in (20px). One continuous sheet, spine included; a contrasting spine must carry ≥0.125in onto both panels and be approved as its own scheme. **A scheme the user has not seen is not an approved scheme** — the navy spine arrived as a side effect and had to be called out.

**Keepouts are layout constraints, not guide decorations.** The imprint lockup grew 19px into the barcode band while the box was only drawn in the toggleable overlay — the exact way the Cross & Plough collision reached review. Solve collisions in the axis with room (vertical, here), and check the mark's printed size in inches.

**Copy asks are design asks.** "Grace, and Vitality" → "Grace & Vitality" (cover only) let the widest line breathe; "I Eat Food That Resembles Food" → "I Eat Real Food" and "I Keep Learning and Live with Direction" → "I Learn & Live with Direction" were Charlie's fixes to fit the ~29-character line budget of the two-column list. When a list wraps, quote the budget back to the author rather than shrinking the type.

**Blend modes fail in transformed ancestors; bake assets.** The MBHP logo on opaque white leaned on `mix-blend-mode` and printed as a white rectangle on the rotated spine; knock white to alpha, save `-transparent-v1.png`, place with no blend mode.

**Guides must not lie.** `border-box` on every guide and on the rotated spine strip; captions written from computed values with `querySelectorAll`; a caption's box is wider than what it labels; prose that quotes geometry is an output too.

**Reading the project back through DesignSync truncates files at 256 KiB** (harness, 9/01) — textures and hi-res logos come back corrupt. Get the print export from Claude Design directly; locally, let `background: <color> url()` fall back to flat colour and reuse full-res assets where filenames match.
