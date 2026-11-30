---
name: print-reimpression
description: >-
  Restore a period print image (wood engraving, woodcut, ornamental initial, line cut) from
  a scan into clean black-and-white artwork for a new print book: a "fresh impression"
  from the original block, faithful to the source, pure black ink on pure white. Runs
  Codex's built-in image_gen from a per-image prompt. Use for "re-ink", "clean up this
  engraving", "restore the plates/initials for print", "improve contrast on this cut",
  or any reprint whose scanned art must print crisp on KDP.
user-invocable: true
---

The job is **a sympathetic reconstructed print, not a cleaned photograph and not a
redrawing**. Two things are fixed in every prompt; everything else varies per image.

- **Fixed: it is for a black-and-white print book.** Solid `#000` ink on flat `#FFF` paper,
  no gray wash, no cream, no gradients, no scan noise, white padding so nothing touches the
  edge. Gray halftones into dots on a POD press; that is the defect this skill removes.
- **Fixed: faithful to the original.** Keep the pictured subject, composition, proportions
  and the cutter's own marks (hatching stays discrete lines of the same direction and
  spacing). Rejoin broken strokes; never invent detail, modernise, or add a border.
- **Varies: the prompt itself.** Start from the template that matches the art type and fill
  in what is actually pictured. Name the specifics the model must not lose (breed markings,
  the letterform, buildings in the background). Add a line for any liberty the last trial
  took ("do NOT add any border").

## Procedure

1. Use the highest-resolution source you have (Gutenberg JPGs are small; archive.org JP2s
   are better). Never run photo super-resolution (ESRGAN etc.) on line art: it melts
   hatching into blobs.
2. Pick the template in `prompts/`: `engraving.txt` (pictorial wood engravings and line cuts),
   `ornamental-initial.txt` (decorated initials and borders), `photo-portrait.txt` (halftone photographs traced as steel engravings) or `photo-restoration.txt` (clean continuous-tone photo; the output changes framing and adds detail, so it needs the full-size check in step 4 and a no-model alternative, see below). A new art type gets a new
   template, copied from the nearest one.
3. Run one trial first:
   `scripts/reink.sh <source.jpg> prompts/engraving.txt out/fig14-reink-v1.png SOURCE='the 1880 Orange Judd book "Keeping One Cow"' CAPTION='Fig. 14, Guernsey cow Lady Jane' SUBJECT_DETAILS='both cows, their markings, trees, windmill, village, fence'`
   It refuses to run while a `{PLACEHOLDER}` is unfilled. It needs the `codex` CLI logged in.
4. Put the original and the result side by side and **look at full size**. Check for added
   frames, redrawn or "improved" background, lost hatching, and changed anatomy or
   letterforms. Show the author the comparison (Workbench card, `view: gallery`) before
   batching.
5. Once the style is approved, batch the rest in parallel (one `reink.sh` per image, run in
   the background). Version filenames (`-v2`); never overwrite.
6. Production prep: threshold near-whites to `#FFF`, check that no pixel is mid-gray, and
   size for 300 dpi at the printed width. Then rebuild the book and proof the plate pages.

## Photographs and mixed pages (added 2026-09-30, Kit Carson dry run)

- **Extract the native layers before rendering.** `pdfimages -list -f N -l N book.pdf` shows what a scanned page really holds; Google-style scans keep the photo (JPX, often only 300 ppi) and the signature or text as separate 600 dpi bilevel layers. `pdfimages -png` gives them clean; a 600 dpi page render gains nothing for the photo and drags in the digitizer watermark and scan marks. Pure-black layers need no re-inking.
- **Faithful no-model route for a photo** (PIL/numpy/scipy): crop scan borders, mask the subject (blur, threshold, fill holes, largest component, dilate, feather), set paper outside the mask to `#FFF`, black/white points inside, 2x Lanczos. Keeps the photo as a grayscale photo.
- **Descreen halftones before toning (Kit Carson v3).** Check the FFT first: an irregular (stochastic) screen has no notch peaks, so use median 3 + two bilateral passes (r6, sigma_s 3, sigma_r 22), then a heavy gaussian (sigma 5) on light skin tones only; detail in dark areas (eyes, hair, buttons) survives. Then a stronger black point and a lower white point on skin. If the coat is the same gray as the paper, a threshold mask fades it: union a hand-drawn polygon into the mask, hold it to a gray floor, and feather only the lower edge. Worked parameters: `scripts/photo-clean-example.py v3`.
- **Image-gen output is not print-clean.** It returns RGB with near-white paper (about 253). Always run step 6 on it: convert to gray, snap >=244 to 255 and <=10 to 0. It also returns its own canvas size, re-framing the subject.
- **Generative route that worked (v5/v6, 2026-09-30).** Feed the model the native photo layer cropped of scan borders (not the page with the signature), and write the prompt as a TRACE, not a re-render: give framing as percentages (head top/chin), name the exact button count and positions, forbid pockets/plackets/folds/vignette, say "no smoothing or youthening" and list the face's lines. With that, `prompts/photo-portrait.txt` (engraving) and `prompts/photo-restoration.txt` (clean continuous-tone photo) both kept four buttons, framing, age and expression in one trial each (~2 min). Ask for NO signature and composite the pure-black layer yourself. Still snap to gray, >=244 white, and look at full size; the model sharpens the strap star and adds broad coat hatching.

- **Simple prompt vs detailed trace (v7, 2026-09-30): the short prompt did NOT beat the detailed one.** `prompts/photo-restoration-simple.txt` (and `-simple-b.txt`, high-key paper wording), 4 sentences, each one trial, gave a bright white page (as asked) but the model re-framed the man (larger head, tighter bust crop, hard flat cut at the bottom, no fade), hardened the coat to uniform dark, and invented buttons (6 in v7a, 5 in v7b, against 4 in the source). Without the trace's framing percentages and button count, the model re-renders instead of restoring. Use the detailed `photo-restoration.txt` for fidelity; if the author wants more white, add the white-space ask to the detailed prompt rather than replacing it. **That worked (v8, 2026-09-30):** `prompts/photo-restoration-white.txt` is the detailed prompt plus a WHITE SPACE paragraph (figure same size and position, coat fading to pure white below the second button row and at the sides, collar/face highlights may reach paper white, generous #FFF margin). Two trials kept four buttons, framing and likeness; v8b was best (white share of photo area 68.9 vs 65.4 percent for v6). A no-model tone lift alone (v8c) whitens more but speckles the face and flattens the coat. Use the white prompt when the author asks for more white; the plain `photo-restoration.txt` otherwise.

## Provenance

Built from the Montalvo ornamental-initial trials (2026-09-24, the
`caltrad-empire/books/editions/montalvo-spanish/art/restoration/` pipeline) and the
*Keeping One Cow* plate re-ink (2026-09-25, card kr000003, where Charlie asked for this as a
general skill). Keep a `provenance.json` beside each production image: source, prompt file,
filled values, date, status.
