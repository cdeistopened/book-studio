#!/usr/bin/env python3
"""Build a scroll-through bifold-spread PDF: cover wrap first, then the interior
imposed as facing pages (blank|1, 2|3, 4|5 …) so odd pages sit on the right, as
they do in the bound book.

Vector-preserving — pages are transformed and merged, never rasterised.
Usage: make-spreads.py <cover.pdf> <interior.pdf> <out.pdf> ["Label"]
"""
import sys

from pypdf import PageObject, PdfReader, PdfWriter, Transformation

cover_p, interior_p, out_p = sys.argv[1], sys.argv[2], sys.argv[3]
label = sys.argv[4] if len(sys.argv) > 4 else ""

interior = PdfReader(interior_p)
pages = interior.pages
pw = float(pages[0].mediabox.width)
ph = float(pages[0].mediabox.height)
SPREAD_W, SPREAD_H = pw * 2, ph

writer = PdfWriter()

# --- 1. the cover wrap, centred on a spread-sized canvas -------------------
cov = PdfReader(cover_p).pages[0]
cw, ch = float(cov.mediabox.width), float(cov.mediabox.height)
scale = min(SPREAD_W / cw, SPREAD_H / ch)
canvas = PageObject.create_blank_page(width=SPREAD_W, height=SPREAD_H)
canvas.merge_transformed_page(
    cov,
    Transformation()
    .scale(scale, scale)
    .translate((SPREAD_W - cw * scale) / 2, (SPREAD_H - ch * scale) / 2),
)
writer.add_page(canvas)

# --- 2. interior as facing pairs: blank|1, 2|3, 4|5 … ----------------------
# page 1 is a recto, so it opens alone on the right
seq = [None] + list(range(len(pages)))
if len(seq) % 2:
    seq.append(None)                       # keep the last verso paired

made = 0
for i in range(0, len(seq), 2):
    left_i, right_i = seq[i], seq[i + 1]
    sheet = PageObject.create_blank_page(width=SPREAD_W, height=SPREAD_H)
    if left_i is not None:
        sheet.merge_transformed_page(pages[left_i], Transformation())
    if right_i is not None:
        sheet.merge_transformed_page(
            pages[right_i], Transformation().translate(pw, 0)
        )
    writer.add_page(sheet)
    made += 1

with open(out_p, "wb") as f:
    writer.write(f)
print(f"{label or out_p.split('/')[-1]}: {len(pages)}pp -> 1 cover + {made} spreads "
      f"({SPREAD_W/72:.2f} x {SPREAD_H/72:.2f} in)")
