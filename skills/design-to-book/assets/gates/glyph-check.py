#!/usr/bin/env python3
"""Ornament-glyph gate: every ornament/divider character used by the design
must exist in the cmap of the ACTUAL font files being served. CDN subsets
silently omit ornaments (U+2766 is absent from every EB Garamond CDN subset)
and the render falls back to another face without warning.
Usage: glyph-check.py --fonts 'book/fonts/*.ttf' --chars '❦✶†'"""
import argparse
import glob
import sys

from fontTools.ttLib import TTFont

ap = argparse.ArgumentParser()
ap.add_argument("--fonts", required=True)
ap.add_argument("--chars", required=True)
a = ap.parse_args()

fail = False
files = glob.glob(a.fonts)
if not files:
    print(f"FATAL: no fonts match {a.fonts}")
    sys.exit(1)
for ch in a.chars:
    carriers = []
    for f in files:
        try:
            if ord(ch) in TTFont(f, lazy=True).getBestCmap():
                carriers.append(f.split("/")[-1])
        except Exception:
            pass
    if carriers:
        print(f"U+{ord(ch):04X} {ch}: {', '.join(carriers)}")
    else:
        print(f"FATAL U+{ord(ch):04X} {ch}: in NO served font — will silently substitute")
        fail = True
sys.exit(1 if fail else 0)
