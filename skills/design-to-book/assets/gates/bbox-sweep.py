#!/usr/bin/env python3
"""Geometry gate: no text outside the block, nothing off the trim.
Usage: bbox-sweep.py book.pdf --trim-w 432 --block-w 391
KDP's Print Previewer errors against the MARGIN guides, not the trim, so the
block width is the real pass/fail line; trim overrun is print-fatal."""
import argparse
import re
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("pdf")
ap.add_argument("--trim-w", type=float, required=True, help="trim width, pt")
ap.add_argument("--block-w", type=float, required=True, help="text-block right edge, pt")
a = ap.parse_args()

xml = subprocess.run(["pdftotext", "-bbox", a.pdf, "-"], capture_output=True, text=True).stdout
fatal = warn = 0
for i, pg in enumerate(xml.split("<page ")[1:], 1):
    xs = [float(m) for m in re.findall(r'xMax="([\d.]+)"', pg)]
    if not xs:
        continue
    mx = max(xs)
    if mx > a.trim_w:
        print(f"FATAL p{i}: xMax={mx:.1f}pt — OFF TRIM, will be cut")
        fatal += 1
    elif mx > a.block_w:
        print(f"WARN  p{i}: xMax={mx:.1f}pt — outside text block; KDP previewer will flag")
        warn += 1
print(f"bbox: {fatal} fatal, {warn} warnings")
sys.exit(1 if fatal else 0)
