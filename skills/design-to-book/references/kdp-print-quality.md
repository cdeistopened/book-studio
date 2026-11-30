# KDP print quality: rules, audit of our two files, export steps

Researched 30 Sep 2026. Confidence marked per item. KDP help pages were read through WebFetch summaries (small-model extraction), so exact numbers should be re-checked on the live page before we hard-code them into a gate.

## 1. The rules (with sources)

Sources:
- KDP interior: https://kdp.amazon.com/en_US/help/topic/G201857950
- KDP cover: https://kdp.amazon.com/en_US/help/topic/G201953020
- IngramSpark File Creation Guide: https://www.ingramspark.com/hubfs/downloads/file-creation-guide.pdf
- Adobe forum, KDP black vectors vs RGB images: https://community.adobe.com/t5/indesign-discussions/amazon-kdp-vectors-in-pdf-x-1a-2001-printing-more-black-than-pngs-but-display-identical-digitally/m-p/12966257
- Community roundups on RGB/CMYK: https://kdpprintcover.com/blog/rgb-vs-cmyk-for-kdp-covers/ , https://www.kdpcommunity.com/s/question/0D52T0000583oOnSAI/

| Topic | Rule | Source | Confidence |
|---|---|---|---|
| Fonts | Embed all fonts. Min 7 pt. | KDP interior | high |
| Image res | Min 300 dpi, ~600 dpi max recommended. | KDP interior | high |
| Transparency | Flatten transparent objects and layers before upload (listed as a common failure). | KDP interior, cover | high |
| Interior file size | Max 650 MB. | KDP interior | high |
| Cover file size | Max 650 MB, "40 MB or less" recommended. | KDP cover | moderate (page wording varies over time) |
| Interior PDF extras | No crop marks, bookmarks, comments, annotations, invisible objects, placeholder text. | KDP interior | high |
| Bleed | 0.125" on top, bottom, outside edges. Page = trim + 0.125" wide, +0.25" tall (bleed interiors). | KDP interior/cover | high |
| Margins | Gutter min 0.375" (24-150 pp) rising with page count; outside min 0.25" (0.375" with bleed). | KDP interior | high |
| Cover safe area | KDP summary said 0.125" inside trim; commonly quoted as 0.25". Use 0.25". | KDP cover | moderate, verify |
| Spine text | Only if 79+ pages; keep ~0.0625" clear either side of spine or it can wrap. | KDP cover | high |
| Cover colour | "CMYK recommended for images (not RGB)" but not required. No spot colours, no mixed colour spaces. Embedded ICC profiles are stripped. | KDP cover | moderate |
| PDF/X | KDP does not require PDF/X and does not mention a PDF version. | KDP pages | high |
| IngramSpark (stricter benchmark) | B&W interior: grayscale colour space, 600 ppi for 1-bit line art, 300 ppi for 8-bit grayscale continuous tone, 175 lpi. PDF/X-1a:2001 or PDF/X-3:2002. Cover 300 ppi, total ink under 240%, rich black 60/40/40/100. RGB or CMYK images in a B&W file get converted to grayscale at print, which can shift tone. | IngramSpark guide | high (for Ingram, not KDP) |

Not found on KDP's own pages (treat as unknown, not as a rule): minimum hairline weight, gamma or dot gain guidance, JPEG vs lossless inside the PDF, ink-coverage limit on KDP covers. Common practice from the printing trade: hairlines under about 0.25 pt and greys lighter than about 10% tend to drop out on digital toner/inkjet presses (low confidence, general prepress lore, not from KDP).

## 2. What KDP actually does with RGB, CMYK and black

- KDP accepts RGB and converts it itself; its printing is tuned for RGB input on colour. Community consensus: do not mix colour spaces in one file (KDP itself warns of "color variance and unexpected results"). (kdpprintcover.com; KDP cover page). Moderate.
- Grayscale (K-only) prints the same whatever you upload. Moderate (community).
- The known trap: RGB 0,0,0 gets converted to a four-colour black. On a B&W book, the press then reproduces that as halftoned single-colour black, and edges show a "perforated" or dotted look. Text and vectors set as pure K print smoothly. Fix reported by the Adobe forum: make blacks pure 0/0/0/100 K, and convert images to true grayscale. (Adobe forum thread, one user confirmed.) Moderate. Anecdotal, not KDP-stated.
- Photoshop-style RGB black in a B&W book can land around 93% K in reports vs a true 100% K. Low, forum claim.
- For text in B&W: 100% K only. Rich black is for large black areas on colour covers (KDP does not publish a formula; Ingram's 60/40/40/100 with total under 240% is the safe reference). Never rich black on small text (misregistration).
- Cream vs white: cream paper is a warmer stock and darkens the effective contrast slightly; fine line art and light greys look slightly heavier and lower-contrast. No KDP quantification. Low.

## 3. Audit of our files

### Interior: Keeping-One-Cow-Interior.pdf
- 224 pages, 360 x 576 pt (5 x 8 in, no bleed). PDF 1.4, 30.1 MB (well under 650 MB). Producer Chrome/Skia via Paged.js.
- Fonts: OldStandardTT Regular/Bold/Italic, CID TrueType, all embedded and subsetted. Pass. (Each family appears twice, from the merge; harmless.)
- interior-audit.py: `pages=224 ink=OK pure black fonts=OK all embedded`.
- Text colour: content streams use `0 0 0 rg` / `0 0 0 RG` (DeviceRGB black), not `0 g` / K. Checked pages 61 and 101 (page 6 has no text ops). Skia emits RGB. So the gate's "pure black" means RGB 0,0,0, which per section 2 is exactly the case that converts to four-colour black at KDP. This is the biggest risk. Whether it visibly degrades on KDP's press is unverified for our book; we have printed proof copies (July) that could answer that by eye.
- Images: 27 images listed, all ICC-based RGB, 8 bpc, 3 components. Sampled two (pages 15-16): R=G=B on every pixel, so they are grayscale content stored as RGB. Effective resolution 305-407 ppi at placed size. Pass on dpi (target 300+). Fail on colour space per Ingram/Adobe-forum guidance (should be 1-comp gray).
- Compression: images are Flate (lossless) per pdfimages "image" encoding, ratio 11-54%. No JPEG artefacts. Good; do not switch to JPEG.
- No bleed, which is fine if no image touches the edge (we set a no-bleed trim).

### Cover wrap: Keeping-One-Cow-Cover-Wrap.pdf
- 1 page, 775.68 x 594 pt = 10.773 x 8.25 in. All five boxes identical (no separate TrimBox/BleedBox). PDF 1.3, 1.7 MB.
- Single flattened RGB raster, 3232 x 2475 px at exactly 300 ppi. No fonts (all text is baked into the raster), no vector layers.
- Pros: nothing to embed, no transparency, no font risk, fine size, exactly 300 dpi. Cons: text is rasterised at 300 ppi (soft edge on small type), RGB not CMYK (allowed by KDP; conversion by KDP is unpredictable in saturated blues/greens), no ICC declared.
- Check at rebuild: dimensions must be recomputed for the new spine (width from page count and paper type); 10.773 in wide is the July wrap.

## 4. Recommended export steps, in order of impact

1. Pure-K text in the interior (high impact, moderate confidence it matters on KDP). Options:
   - (a, best) Fix at source. In Paged.js CSS, Chrome always emits RGB, so post-process instead of changing CSS. Rewrite the PDF content streams with pikepdf/qpdf: replace `0 0 0 rg` with `0 g` and `0 0 0 RG` with `0 G`. This touches only colour operators, drops nothing, and is fully reversible. Risk: low. Must run pikepdf on the already-merged file, then re-run pdffonts and interior-audit and visually diff pages.
   - (b) Ghostscript `-sColorConversionStrategy=Gray -sProcessColorModel=DeviceGray` converts everything to gray in one pass and also fixes images. Flag: our skill forbids Ghostscript for merging because it dropped content; converting a single already-merged file is a different operation but the same engine can still drop or re-encode things (it re-embeds fonts, may recompress images). If used, diff page count, text via pdftotext, and rendered pages against the source before shipping. Higher risk than (a).
   - (c) Keep as is. Defensible if the July proofs looked crisp. Unknown.
2. Convert the 27 images to true 1-channel grayscale (medium-high impact). Convert the source PNGs to mode L (Pillow), keep lossless, keep 300-400 ppi, embed as DeviceGray. Then rebuild the PDF via the normal pipeline. Also lets them print as K-only instead of an RGB-to-4-colour conversion. Pdfimages after should read `gray 1 8`.
3. Decide on image tone before conversion: given cream paper and digital press, avoid very light greys (below ~10%) and hairlines under ~0.25 pt in the engravings; if the engravings have fine cross-hatching, check a proof. Low confidence on thresholds; verify with a physical proof, not a rule.
4. Cover rebuild (medium impact). Keep 300 ppi. Preferred: build text as vector in the final PDF (fonts embedded, or outlined) rather than raster, keep art as a 300 ppi image, and set a proper TrimBox/BleedBox. If staying raster, keep exactly 300 ppi at final size. Do not mix RGB and CMYK. RGB is acceptable to KDP; if converting to CMYK, use one conversion (U.S. Web Coated SWOP or similar) and cap total ink at 240% (Ingram rule, sensible for KDP too), with any large black area as 60/40/40/100 and small text pure K. No ICC needed (KDP strips it).
5. Spine text: only allowed at 79+ pages (we have 224). Keep 0.0625" clear each side of the spine, and use the KDP calculator for spine width with the chosen paper type.
6. Do not pursue PDF/X. KDP does not require it; producing it from Chrome needs extra tools and adds risk. It only matters if we go to IngramSpark.
7. Keep JPEG out of the pipeline. Flate lossless is right; interior at 30 MB is not a problem.
8. Final gates for any rebuilt file: pdffonts (all emb yes), pdfimages -list (gray, ppi 300+), pdfinfo page size and count, interior-audit.py, and a content-stream scan for `rg`/`RG`/`k` leftovers.

## Uncertain / to verify
- KDP cover safe-area value (0.125" vs 0.25").
- Whether RGB black really degrades on KDP's current press; evidence is one forum thread (with a fix confirmed by one user). Check the July printed proof.
- Any KDP-published hairline or dot gain numbers; none found.
- Design-to-book gate calls RGB 0,0,0 "pure black"; consider updating the gate to require `0 g`. This is a recommendation, not a rule, until Charlie rules on it.
