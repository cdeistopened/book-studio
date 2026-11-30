#!/usr/bin/env python3
"""Line-spacing quality metrics for a book interior, measured on the PDF itself (2026-09-22).

Reads `pdftotext -bbox-layout` word boxes, so the canonical (Chrome greedy) build and the
composer (Knuth–Plass) build are measured by exactly the same rule:

  · for every JUSTIFIED body line (its right edge reaches the text-block edge; ragged last
    lines are excluded), the inter-word gaps are compared with the font's normal space
    (advance of U+0020 at the body size, read from the TTF) → stretch ratio per line;
  · lines with any gap > 1.5× normal (loose) or < 0.67× (over-shrunk);
  · hyphenated line ends, longest hyphen ladder, ladders of 3+;
  · rivers: a chain of 3+ consecutive lines whose inter-word gaps overlap in x (cheap proxy,
    identical for both builds, over-counts on loose lines);
  · the worst lines (by max gap ratio), for the before/after crops.

Usage: space-metrics.py interior.pdf [--json out.json] [--worst N] [--font fonts/SourceSerif4-400.ttf --size 10.75]
"""
import re, sys, json, subprocess, argparse
from fontTools.ttLib import TTFont

ap = argparse.ArgumentParser()
ap.add_argument('pdf'); ap.add_argument('--json'); ap.add_argument('--worst', type=int, default=8)
ap.add_argument('--font', default=None); ap.add_argument('--size', type=float, default=10.75)
ap.add_argument('--first', type=int, default=1, help='first interior page to measure')
a = ap.parse_args()

# normal space width in pt from the font (Source Serif 4 Regular: 200/1000 em × 10.75pt = 2.15pt? — read it, don't guess)
font_path = a.font
if not font_path:
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    font_path = os.path.join(here, '..', 'fonts', 'SourceSerif4-400.ttf')
f = TTFont(font_path)
upm = f['head'].unitsPerEm
space_adv = f['hmtx']['space'][0] / upm * a.size
STRETCH, SHRINK = 0.5, 1 / 3     # composer glue proportions, for the ratio r

x = subprocess.run(['pdftotext', '-bbox-layout', a.pdf, '-'], capture_output=True, text=True).stdout
pages = re.split(r'<page ', x)[1:]
lines_all = []      # (page, yMin, yMax, xMin, xMax, words[(xMin,xMax,text)])
for pi, pg in enumerate(pages, 1):
    W = float(re.search(r'width="([\d.]+)"', pg).group(1)); H = float(re.search(r'height="([\d.]+)"', pg).group(1))
    for lm in re.finditer(r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</line>', pg, re.S):
        x0, y0, x1, y1 = map(float, lm.groups()[:4])
        words = [(float(w[0]), float(w[2]), w[4]) for w in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', lm.group(5), re.S)]
        h = y1 - y0
        if y0 < 60 or y1 > H - 40: continue                  # running head band / folio band
        if h > 20 or len(words) < 1: continue                 # display type, ornaments (single-word lines stay: they are the runts)
        lines_all.append(dict(page=pi, y0=y0, y1=y1, x0=x0, x1=x1, words=words, W=W))

# text-block right edge per page = the most common right edge of long lines (justified lines all share it)
from collections import Counter, defaultdict
by_page = defaultdict(list)
for L in lines_all: by_page[L['page']].append(L)
right_edge = {}
for p, ls in by_page.items():
    c = Counter(round(L['x1'], 0) for L in ls if len(L['words']) >= 4)
    right_edge[p] = c.most_common(1)[0][0] if c else None

just = []; hyph_ends = 0; ladders = []; run = 0; prev_key = None
loose = 0; tight = 0; tight6 = 0; runts = 0; ratios = []; mins = []; per_line = []; ladder_where = []
HY = ('‐', '-', '‑')
for L in lines_all:
    p = L['page']; re_ = right_edge.get(p)
    last = L['words'][-1][2]
    is_hy = last.endswith(HY) and len(last) > 1
    if len(L['words']) < 2:
        if (L['x1'] - L['x0']) < 3 * a.size and re.search(r'[A-Za-z0-9]', last): runts += 1   # single short WORD alone on its line (ornaments excluded)
        continue
    # hyphen ladders: consecutive lines on the same page
    key = (p,)
    if is_hy: run = run + 1 if prev_key == key else 1; hyph_ends += 1
    else:
        if run >= 1: ladders.append(run)
        if run >= 3: ladder_where.append((p, round(L['y0']), last))
        run = 0
    prev_key = key
    if re_ is None or L['x1'] < re_ - 1.5:                    # ragged (last) line
        if (L['x1'] - L['x0']) < 3 * a.size and len(L['words']) <= 2: runts += 1   # a last line narrower than 3 em ("it.")
        continue
    ws = L['words']
    if re.fullmatch(r'(\u2014|\d+\.)', ws[0][2]): ws = ws[1:]     # list marker (tiret dash / ordinal) sits in a hanging indent, not a word gap
    if len(ws) < 2: continue
    gaps = [ws[i + 1][0] - ws[i][1] for i in range(len(ws) - 1)]
    gaps = [g for g in gaps if g > 0.05]                        # pdftotext glues punctuation sometimes; keep real gaps
    if not gaps: continue
    mx = max(gaps) / space_adv; mn = min(gaps) / space_adv
    r = (mx - 1) / STRETCH if mx >= 1 else (mx - 1) / SHRINK
    just.append(L); ratios.append(mx); mins.append(mn)
    if mx > 1.5: loose += 1
    if mn < 0.67: tight += 1
    if mn < 0.6: tight6 += 1
    per_line.append(dict(page=p, y0=L['y0'], y1=L['y1'], ratio=round(mx, 3), r=round(r, 2), text=' '.join(w[2] for w in L['words'])))
if run >= 1: ladders.append(run)

# rivers: chains of ≥3 consecutive lines (same page, adjacent in y) with overlapping gaps
rivers = 0
for p, ls in by_page.items():
    ls = sorted(ls, key=lambda L: L['y0'])
    chains = []   # list of (x_lo, x_hi, length) live chains from the previous line
    for i, L in enumerate(ls):
        gaps = [(L['words'][k][1], L['words'][k + 1][0]) for k in range(len(L['words']) - 1)]
        gaps = [g for g in gaps if g[1] - g[0] > 1.0]
        adjacent = i > 0 and (L['y0'] - ls[i - 1]['y0']) < 20
        new = []
        for g in gaps:
            best = None
            if adjacent:
                for c in chains:
                    lo, hi = max(g[0], c[0]), min(g[1], c[1])
                    if hi - lo >= 0.8 and (best is None or c[2] > best[2]): best = c
            if best: new.append((g[0], g[1], best[2] + 1))
            else: new.append((g[0], g[1], 1))
        # a chain that just ended at length ≥3 is a river (count once, at its end)
        for c in chains:
            if c[2] >= 3 and not any(nc[2] == c[2] + 1 and max(nc[0], c[0]) < min(nc[1], c[1]) for nc in new): rivers += 1
        chains = new
    for c in chains:
        if c[2] >= 3: rivers += 1

ratios.sort()
def pct(q): return ratios[min(len(ratios) - 1, int(len(ratios) * q))] if ratios else 0
per_line.sort(key=lambda d: -d['ratio'])
summary = dict(
    pdf=a.pdf, pages=len(pages), space_pt=round(space_adv, 3),
    justified_lines=len(just), max_gap_ratio=round(ratios[-1], 3) if ratios else 0, p95_gap_ratio=round(pct(0.95), 3),
    mean_gap_ratio=round(sum(ratios) / len(ratios), 3) if ratios else 0,
    loose_lines_over_1_5x=loose, tight_lines_under_0_67x=tight, tight_lines_under_0_6x=tight6, min_gap_ratio=round(min(mins), 3) if mins else 0,
    hyphenated_line_ends=hyph_ends, max_hyphen_ladder=max(ladders) if ladders else 0, ladders_3_plus=sum(1 for l in ladders if l >= 3),
    rivers_3_plus=rivers, runt_last_lines=runts,
    worst=per_line[:a.worst],
    all=per_line,
)
print(f"{a.pdf}: {len(pages)} pages, {len(just)} justified lines, normal space {space_adv:.2f}pt")
print(f"  max gap {summary['max_gap_ratio']}× · p95 {summary['p95_gap_ratio']}× · mean {summary['mean_gap_ratio']}× · loose (>1.5×) {loose} · over-shrunk (<0.67×) {tight}, (<0.6×) {tight6}, min {summary['min_gap_ratio']}×")
print(f"  hyphenated ends {hyph_ends} · longest ladder {summary['max_hyphen_ladder']} · ladders ≥3: {summary['ladders_3_plus']} {ladder_where[:6]} · rivers (3+ lines) {rivers} · runts (last line < 3 em) {runts}")
for d in per_line[:a.worst]: print(f"  p{d['page']:>3} {d['ratio']:.2f}×  {d['text'][:70]}")
if a.json: json.dump(summary, open(a.json, 'w'), indent=1)
