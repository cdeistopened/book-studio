# Cover skill improvements — evidence from The 10 Commitments

## The central failure

We treated barcode clearance as an empty rectangle to avoid. The user was trying to judge a finished composition containing a conspicuous white barcode. Those are different visual problems. Repeated local offsets did not produce a coherent bottom section; the useful breakthrough was showing the barcode at its actual footprint and composing the bio, portrait, imprint and genres around it.

## Priority improvements

| Priority | Change | Evidence / acceptance check |
|---|---|---|
| P0 | Review with barcode visible, export without it | Review carries labeled placeholder; upload contains no placeholder text, box or bars. KDP's real barcode is then inspected. |
| P0 | One geometry source for preview and layout | Same binding-specific rectangle drives overlay and collision checks; no independent hand-positioned box. |
| P0 | Detect section collisions, not only outer-boundary overflow | v14's longer opening pushed the divider into the bio although the renderer reported no outside-panel issues. Check heading, rules, paragraphs, image bounds and neighboring blocks. |
| P0 | Preserve approved text during spacing changes | Compare extracted copy against the approved copy manifest. Report deliberate copy changes explicitly. |
| P1 | Compose bottom as a group | Bio and portrait above; imprint/genres left of barcode. Judge all elements together, not one empty patch at a time. |
| P1 | Justification quality check | Large nowrap phrases caused stretched penultimate lines. Inspect spacing at print size; prefer line-break adjustments before shrinking type. |
| P1 | Export review and upload from one source | Current v15 has duplicate portable sources. Future renderer should use a guide toggle and assert identical content/geometry otherwise. Not implemented yet. |
| P1 | Distinguish transparent image bounds from visible ink | The rotated logo's transparent padding creates a false overflow flag. Use alpha bounds and clipping-aware diagnostics while still checking visible content. |
| P1 | Check print properties individually | Native text, embedded fonts, actual image PPI, transparency and color space are separate checks. A CMYK label or high DPI alone proves little. |
| P2 | Stable current package and upload receipt | README, exact filename/hash, template inputs, preview evidence, upload/approval/publication state; archive superseded versions. |

## Barcode workflow to encode

1. Lock binding, trim, paper and final page count; load the official template.
2. Define barcode keepout in physical units. Convert once into native artboard units. Add breathing room as a separate composition variable, not as a fictitious KDP requirement.
3. Show a white, clearly labeled position-only barcode in the review from the first back-cover pass. It must be easy to see without enabling technical guides.
4. Select a bottom-section arrangement. A rectangular bio beside a portrait and a separate imprint/barcode row worked here. Wrapping a paragraph around the barcode can work on other covers, but should be deliberate, not a default.
5. Align the publisher group optically with the barcode row; align genres to the established left margin. Use the photo's visible content, not only its image box, for centering judgments.
6. Render at full resolution and actual print scale. Inspect text rivers, orphaned phrases, breathing room around portrait and the transition into the bottom row.
7. Check all live text and visible art against the keepout. Check inter-block collisions independently. A clean outer-boundary report is insufficient.
8. Disable all review decoration for upload; scan source and extracted PDF text for placeholder labels. Verify the artwork has not changed when guides are toggled.
9. In KDP, inspect the real barcode and any additional code, then record upload and preview status separately from publication.

## Concrete geometry from this job — example only

Paperback 5.5 × 8.5, 156pp cream; full wrap 11.64 × 8.75. Native artboard 3724.8 × 2800 at 320 px/in. Barcode keepout x1080, y2296, width640, height384. Back trim starts x40,y40 and measures1760 ×2720. The whole-wrap preview uses a 0.3 scale; collision checks must convert coordinates consistently. These values are NOT hardcover constants or a universal safe-area recipe.

## What should remain project-specific

Solid navy, gold10, rounded portrait on the right, Inter Semibold capitals, four-color vertical logo, justified body copy, top-to-bottom spine, 14% logo reduction and the chosen wording are decisions for this cover. Do not turn them into mandatory style rules for every book.

A 48px spacing rhythm is also not universal. Use a coherent spacing system appropriate to artboard DPI and printed size. Do not blindly optimize for “less than18% dead space”: reserved barcode area, margins and breathing room are intentional, and adding decoration to satisfy a metric can make the cover busier.

## Implementation status

The skill now includes operational safeguards for barcode review/export separation and inter-block collision checks, and its whitespace instruction distinguishes reserved space from accidental voids. The richer shared-source renderer, automated spacing-quality diagnostics and alpha-aware collision checker remain proposals; no claim that those tools were built or tested in this cleanup.
