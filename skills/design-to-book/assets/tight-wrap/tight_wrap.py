#!/usr/bin/env python3
"""Wrap text tight around a drawing in any HTML/CSS book (Paged.js, the Physica engine, a web page).

Reads a drawing (a PNG with transparency, or any image on a white ground, whose white
connected to the edges is cut away), measures where the ink starts in thin horizontal
slices, and writes a CSS shape-outside polygon stepped to the text's line height: every
line runs up to the drawing's own outline and stops a fixed air short of the ink. A line
that would be too short to set well is left empty instead.

    python3 tight_wrap.py unicorn.png --col 205.5 --lh 13 --lines 11
    python3 tight_wrap.py unicorn.png --col 205.5 --lh 13 --lines 11 --side left --demo demo.html

Prints an HTML snippet to put at the very start of the paragraph the drawing sits in.
Set that paragraph ragged (`p:has(> .tight-wrap) { text-align: left }`): justified short
lines beside a drawing open wide gaps. CSS wraps text down ONE side of a float only, so
draw the picture with an open side facing the text and set it against the outer edge.
Needs Pillow. See references/tight-text-wrap.md.
"""
import argparse, base64, io, json, os, sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter


def cutout(im):
    """RGBA with the white ground connected to the edges made transparent; white inside the
    drawing (a unicorn's face, a pearl dot) stays opaque."""
    im = im.convert("RGBA")
    a = im.getchannel("A")
    if a.getextrema()[0] < 250:          # already has transparency
        return im
    rgb = Image.new("RGB", im.size, "white")
    rgb.paste(im, mask=a)
    key = rgb.copy()
    w, h = key.size
    seeds = [(x, y) for x in range(0, w, 16) for y in (0, h - 1)] + [(x, y) for y in range(0, h, 16) for x in (0, w - 1)]
    for s in seeds:
        if min(key.getpixel(s)) > 230:
            ImageDraw.floodfill(key, s, (255, 0, 255), thresh=24)
    mask = ImageChops.difference(key, Image.new("RGB", key.size, (255, 0, 255))).convert("L")
    mask = mask.point(lambda v: 255 if v > 8 else 0).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1))
    out = rgb.convert("RGBA")
    out.putalpha(mask)
    return out


def profile(im, k=120, thresh=76):
    """For k horizontal slices: leftmost and rightmost ink as fractions of the width (None = no ink)."""
    al = im.getchannel("A").point(lambda v: 255 if v > thresh else 0)
    w, h = im.size
    l, r = [], []
    for i in range(k):
        y0 = int(i * h / k); y1 = max(int((i + 1) * h / k), y0 + 1)
        bb = al.crop((0, y0, w, y1)).getbbox()
        l.append(bb[0] / w if bb else None)
        r.append(bb[2] / w if bb else None)
    return l, r


def plan(prof, ar, col, lh, lines, width=None, side="right", air=6.0, sliver=66.0, foot=5.0):
    """Geometry in the caller's unit (pt by default). Returns the drawing's size and one text
    edge per line: for side 'right' the x where the line must END, for 'left' where it STARTS."""
    l, r = prof
    k = len(l)
    h0 = lines * lh - foot
    w = min(width or col, h0 / ar)
    h = min(h0, w * ar)                   # a capped width keeps the drawing's shape
    edges = []
    for row in range(lines):
        y0, y1 = row * lh, (row + 1) * lh
        if y0 >= h:                       # below the drawing: full measure
            edges.append(col if side == "right" else 0.0)
            continue
        i0 = max(0, int((y0 - air) / h * k)); i1 = min(k - 1, -int(-(y1 + air) // (h / k)))
        if side == "right":
            xs = [l[i] for i in range(i0, i1 + 1) if l[i] is not None]
            x = col if not xs else col - w + min(xs) * w - air
            x = 0.0 if x < sliver else min(col, x)        # too short to set: leave the line empty
        else:
            xs = [r[i] for i in range(i0, i1 + 1) if r[i] is not None]
            x = 0.0 if not xs else max(xs) * w + air
            x = col if col - x < sliver else max(0.0, x)
        edges.append(round(x, 1))
    return {"w": round(w, 1), "h": round(h, 1), "edges": edges}


def polygon(p, col, lh, side, unit):
    pts = []
    for row, x in enumerate(p["edges"]):
        pts += [f"{x}{unit} {row * lh}{unit}", f"{x}{unit} {(row + 1) * lh}{unit}"]
    n = len(p["edges"])
    if side == "right":
        return f"polygon({col}{unit} 0{unit}, {', '.join(pts)}, {col}{unit} {n * lh}{unit})"
    return f"polygon(0{unit} 0{unit}, {', '.join(pts)}, 0{unit} {n * lh}{unit})"


def snippet(src, p, col, lh, side, unit):
    n = len(p["edges"])
    pos = "right:0" if side == "right" else "left:0"
    return (f'<span class="tight-wrap tight-wrap--{side}" style="float:{side};width:{col}{unit};height:{n * lh}{unit};'
            f'position:relative;shape-outside:{polygon(p, col, lh, side, unit)}">'
            f'<img src="{src}" alt="" style="position:absolute;top:0;{pos};width:{p["w"]}{unit};height:{p["h"]}{unit}"></span>')


DEMO = """<!doctype html><meta charset="utf-8"><title>tight wrap demo</title>
<style>body{{margin:40px;background:#fff}} .col{{width:{col}{unit};font:10pt/{lh}{unit} Georgia,serif;text-align:justify;hyphens:auto}}
p{{margin:0;text-indent:1em}} p:has(> .tight-wrap){{text-align:left}} .col{{background:repeating-linear-gradient(#fff 0 {lh_m}{unit},#eef 0 {lh}{unit})}}</style>
<div class="col" lang="en"><p>{snip}{text}</p><p>{text}</p></div>"""
TEXT = ("The unicorn is more hot than cold, but its strength is greater than its heat. It eats clean plants, and when it moves "
        "it goes in leaps, as it were. It flees from human beings as it flees from the other animals, except those of its own "
        "kind, and so it cannot be caught. Once every year it goes to that land which holds the sap of paradise, and there it "
        "looks for the best plants, digs them up with its foot and eats them. From them it has great strength, and that is also "
        "why it flees the other animals. Under its horn it has a bone as clear as glass, so that a person can see his face in it "
        "as in a mirror; yet it is not very precious.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("--col", type=float, required=True, help="column width")
    ap.add_argument("--lh", type=float, required=True, help="line height (the baseline grid)")
    ap.add_argument("--lines", type=int, required=True, help="how many lines tall the drawing's float is")
    ap.add_argument("--width", type=float, help="widest the drawing may be (default: the column)")
    ap.add_argument("--side", choices=["right", "left"], default="right", help="edge the drawing stands against")
    ap.add_argument("--air", type=float, default=6.0, help="clearance between text and ink, also above and below a line")
    ap.add_argument("--sliver", type=float, default=66.0, help="shortest line worth setting (about three words)")
    ap.add_argument("--unit", default="pt")
    ap.add_argument("--src", help="img src to write (default: the cut-out's path, or the image)")
    ap.add_argument("--cutout", help="save the background-removed PNG here (use it as the img src)")
    ap.add_argument("--json", action="store_true", help="print the geometry as JSON instead of HTML")
    ap.add_argument("--demo", help="write a preview page with sample text to this HTML file")
    a = ap.parse_args()
    im = cutout(Image.open(a.image))
    if a.cutout:
        im.save(a.cutout)
    ar = im.height / im.width
    p = plan(profile(im), ar, a.col, a.lh, a.lines, a.width, a.side, a.air, a.sliver)
    src = a.src or a.cutout or a.image
    if a.json:
        print(json.dumps({**p, "polygon": polygon(p, a.col, a.lh, a.side, a.unit)}, indent=1))
    else:
        print(snippet(src, p, a.col, a.lh, a.side, a.unit))
    if a.demo:
        buf = io.BytesIO(); im.save(buf, "PNG")
        uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        with open(a.demo, "w", encoding="utf-8") as f:
            f.write(DEMO.format(col=a.col, lh=a.lh, lh_m=a.lh - 0.4, unit=a.unit, text=TEXT,
                                snip=snippet(uri, p, a.col, a.lh, a.side, a.unit)))
        print(f"demo: {a.demo}", file=sys.stderr)


if __name__ == "__main__":
    main()
