#!/usr/bin/env python3
"""Before/after crops of the worst-spaced lines (2026-09-22).

Takes the N worst justified lines of the BEFORE build (from space-metrics.py --json), crops a
three-line band around each from the before PDF, finds the same words in the AFTER build (they
may now sit on a different page and be broken differently), crops the band that holds them,
and stacks the two crops in one labelled PNG.

Usage: worst-crops.py before.pdf after.pdf metrics-before.json out_dir [N] [after-metrics.json]
"""
import re, sys, json, subprocess, os, tempfile
from PIL import Image, ImageDraw, ImageFont

before_pdf, after_pdf, metrics_json, out_dir = sys.argv[1:5]
N = int(sys.argv[5]) if len(sys.argv) > 5 else 6
after_metrics = json.load(open(sys.argv[6])) if len(sys.argv) > 6 else None
os.makedirs(out_dir, exist_ok=True)
DPI = 300; S = DPI / 72.0

def bbox_lines(pdf):
    x = subprocess.run(['pdftotext', '-bbox-layout', pdf, '-'], capture_output=True, text=True).stdout
    pages = re.split(r'<page ', x)[1:]
    out = {}
    for pi, pg in enumerate(pages, 1):
        W = float(re.search(r'width="([\d.]+)"', pg).group(1)); H = float(re.search(r'height="([\d.]+)"', pg).group(1))
        ls = []
        for lm in re.finditer(r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</line>', pg, re.S):
            x0, y0, x1, y1 = map(float, lm.groups()[:4])
            words = re.findall(r'<word xMin="[\d.]+" yMin="[\d.]+" xMax="[\d.]+" yMax="[\d.]+">(.*?)</word>', lm.group(5), re.S)
            ls.append(dict(y0=y0, y1=y1, x0=x0, x1=x1, words=words))
        out[pi] = dict(W=W, H=H, lines=sorted(ls, key=lambda l: l['y0']))
    return out

def norm(w): return re.sub(r'[^a-z0-9]', '', w.lower())
def stream(lines):
    """word stream with hyphenated fragments merged; each token -> line index"""
    toks = []; carry = None
    for li, L in enumerate(lines):
        for w in L['words']:
            if carry: w = carry + w; carry = None
            if w.endswith(('‐', '-', '‑')) and len(w) > 1: carry = w[:-1]; carry_line = li; continue
            toks.append((norm(w), li))
    return [t for t in toks if t[0]]

after = bbox_lines(after_pdf); before = bbox_lines(before_pdf)
worst = json.load(open(metrics_json))['worst'][:N]
after_ratio = {}
if after_metrics:
    for d in after_metrics['worst']: pass

def crop(pdf, page, y0, y1, label, ratio_txt):
    pg = (after if pdf == after_pdf else before)[page]
    lh = 15.4
    top = max(0, y0 - lh * 1.15); bot = min(pg['H'], y1 + lh * 1.15)
    x = 0.3 * 72; w = pg['W'] - 0.6 * 72
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, 'c')
        subprocess.run(['pdftoppm', '-r', str(DPI), '-f', str(page), '-l', str(page), '-x', str(int(x * S)), '-y', str(int(top * S)),
                        '-W', str(int(w * S)), '-H', str(int((bot - top) * S)), '-png', '-singlefile', pdf, base], check=True)
        im = Image.open(base + '.png').convert('RGB')
    # label strip
    strip = Image.new('RGB', (im.width, 44), (245, 245, 245)); d = ImageDraw.Draw(strip)
    try: font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 26)
    except Exception: font = ImageFont.load_default()
    d.text((12, 8), f'{label} — interior p.{page} — {ratio_txt}', fill=(20, 20, 20), font=font)
    out = Image.new('RGB', (im.width, im.height + strip.height), 'white'); out.paste(strip, (0, 0)); out.paste(im, (0, strip.height))
    return out

manifest = []
for k, d in enumerate(worst, 1):
    p = d['page']; text_words = [norm(w) for w in d['text'].split()]
    # merge a trailing hyphen fragment with nothing (we search on the first few whole words)
    key = [w for w in text_words if w][:5]
    if key and d['text'].split()[-1].endswith(('‐', '-')): key = key[:4]
    # locate in the after build: scan pages near p first, then all
    found = None
    order = sorted(after.keys(), key=lambda q: abs(q - p))
    for kk in (key, key[1:]):          # the line may start with the tail of a hyphenated word ("tional") — retry without it
        for q in order:
            toks = stream(after[q]['lines'])
            names = [t[0] for t in toks]
            for i in range(len(names) - len(kk) + 1):
                if names[i:i + len(kk)] == kk:
                    lis = sorted(set(t[1] for t in toks[i:i + len(kk)]))
                    found = (q, lis); break
            if found: break
        if found: break
    b_img = crop(before_pdf, p, d['y0'], d['y1'], 'BEFORE (canonical, Chrome greedy)', f"widest gap {d['ratio']:.2f}× normal space")
    if found:
        q, lis = found; L0 = after[q]['lines'][lis[0]]; L1 = after[q]['lines'][lis[-1]]
        # after-build gap ratio for those lines, if the after metrics carry them
        rt = ''
        if after_metrics:
            rs = [x['ratio'] for x in after_metrics.get('all', []) if x['page'] == q and any(abs(x['y0'] - after[q]['lines'][l]['y0']) < 1 for l in lis)]
            if rs: rt = f"widest gap {max(rs):.2f}× normal space"
        a_img = crop(after_pdf, q, L0['y0'], L1['y1'], 'AFTER (composer, Knuth–Plass)', rt or 'same words, re-broken')
    else:
        a_img = Image.new('RGB', (b_img.width, 80), 'white'); ImageDraw.Draw(a_img).text((12, 30), 'AFTER: text not located', fill='red')
        q, lis = None, []
    W = max(b_img.width, a_img.width); H = b_img.height + a_img.height + 16
    out = Image.new('RGB', (W, H), (200, 200, 200)); out.paste(b_img, (0, 0)); out.paste(a_img, (0, b_img.height + 16))
    fn = os.path.join(out_dir, f'worst-{k:02d}-before-after.png'); out.save(fn)
    manifest.append(dict(rank=k, before_page=p, before_ratio=d['ratio'], text=d['text'], after_page=q, file=os.path.basename(fn)))
    print(f"{k}. p{p} {d['ratio']:.2f}×  →  after p{q}  {fn}")
json.dump(manifest, open(os.path.join(out_dir, 'worst-crops.json'), 'w'), indent=1)
