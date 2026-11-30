#!/usr/bin/env python3
"""Facing-page bottom alignment (2026-09-22): last body-line bottom per page from
pdftotext -bbox; reports spreads where both pages are full and bottoms differ > 1 pt."""
import re, sys, subprocess
pdf = sys.argv[1]; first = int(sys.argv[2]) if len(sys.argv) > 2 else 1
# band: how far above the trim bottom the folio band starts (inches). Must be BELOW the text-block
# floor or the last body line of a full page is discarded (this book: bottom margin 0.60in, so 0.62 was wrong).
band = float(sys.argv[3]) if len(sys.argv) > 3 else 0.62
x = subprocess.run(['pdftotext', '-bbox', pdf, '-'], capture_output=True, text=True).stdout
pages = re.split(r'<page ', x)[1:]
bots = []
for pg in pages:
    H = float(re.search(r'height="([\d.]+)"', pg).group(1))
    ys = [float(m) for m in re.findall(r'yMax="([\d.]+)"', pg)]
    body = [y for y in ys if y < H - band * 72]            # drop the folio band
    bots.append(max(body) if body else None)
full = [b for b in bots if b]; floor = max(full) if full else 0
bad = []
for i in range(first - 1, len(bots) - 1, 2):              # verso i, recto i+1 (0-based even = recto in this book)
    a, b = bots[i], bots[i + 1]
    if a and b and a > floor - 30 and b > floor - 30 and abs(a - b) > 1.0:
        bad.append((i + 1, i + 2, round(a - b, 1)))
print(f'(chapter-final pages excluded by the full-page test) spreads with both pages full and bottoms > 1pt apart: {len(bad)}')
for s in bad[:20]: print('  pdf pages', s)
