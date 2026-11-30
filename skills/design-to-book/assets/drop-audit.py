#!/usr/bin/env python3
"""Dropped-text gate (2026-09-22). Paged.js can silently drop the first fragment of a
paragraph split at a page turn. Every manuscript paragraph's head and tail must appear
in the PDF text. Usage: drop-audit.py manuscript.md book.pdf  → exit 1 on any loss."""
import re, sys, subprocess, unicodedata
md, pdf = sys.argv[1], sys.argv[2]
def norm(t):
    t = unicodedata.normalize('NFKD', t)
    t = re.sub(r'[^a-z0-9]', '', t.lower())
    return re.sub(r'(.)\1+', r'\1', t.replace('i', '').replace('l', ''))   # ligature-proof
raw = subprocess.run(['pdftotext', '-layout' if False else '-raw', pdf, '-'], capture_output=True, text=True).stdout
# strip running heads / folios (short all-caps lines, bare numbers)
def is_furniture(l):
    t = l.strip()
    if re.fullmatch(r'([ivxlc]+|\d+)', t): return True                    # folio
    c = re.sub(r'\s+', '', t)
    return bool(c) and len(c) < 60 and c.upper() == c and re.search(r'[A-Z]', c)   # running head (letterspaced)
keep = [l for l in raw.split('\n') if not is_furniture(l)]
stream = norm(re.sub(r'[\u2010\u2011\u00ad-]\n', '', '\n'.join(keep)))
src = open(md, encoding='utf-8').read()
paras = [p.strip() for p in re.split(r'\n\s*\n', src) if p.strip() and not p.lstrip().startswith(('#', '|', '<', '![')) and not re.match(r'^\s*\[[^\]]+\]\(#', p)]
bad = []
for p in paras:
    plain = re.sub(r'^\s*(?:[-*]|\d+\.)\s+', '', re.sub(r'[*_`\[\]]|\(http[^)]*\)', '', p))
    n = norm(plain)[2:]                       # skip the drop-cap letter
    if len(n) < 30: continue
    chunks = [n[k:k+24] for k in range(0, max(1, len(n) - 24), 20)] + [n[-24:]]
    miss = [c for c in chunks if c not in stream]
    if miss:
        bad.append((f'{len(miss)}/{len(chunks)} chunks', plain[:110]))
for k, t in bad: print(f'  DROPPED {k}: {t}')
print(f'drop-audit: {len(paras)} paragraphs, {len(bad)} with missing text')
sys.exit(1 if bad else 0)
