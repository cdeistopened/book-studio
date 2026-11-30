#!/bin/bash
# THE GATE BATTERY — run after EVERY build, from the book/ directory.
#   run-gates.sh out/book.pdf manuscript.md --trim-w 432 --block-w 391 [--chars '❦✶'] [--fonts 'fonts/*.ttf']
# Every mechanically-checkable shipping defect fires here, every build,
# regardless of what anyone remembered to read. Prose rules in the skill
# cover only what these gates cannot see.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
PDF="$1"; MS="$2"; shift 2
TRIM_W=432; BLOCK_W=391; CHARS=""; FONTS="fonts/*.ttf"
VERSE_SOURCES=()
while [ $# -gt 0 ]; do case "$1" in
  --trim-w) TRIM_W="$2"; shift 2;;
  --block-w) BLOCK_W="$2"; shift 2;;
  --chars) CHARS="$2"; shift 2;;
  --fonts) FONTS="$2"; shift 2;;
  --verse-source) VERSE_SOURCES+=("$2"); shift 2;;
  *) echo "unknown arg $1"; exit 2;;
esac; done

FAIL=0
echo "== print export: no interactive/nonprinting objects =="
python3 "$HERE/print-interactivity.py" "$PDF" || FAIL=1
echo "== GATE -1: renderer is the PATCHED Paged.js (stock 0.4.3 deletes lines at page turns) =="
# 2026-09-25 audit: 6 of 11 books built on stock dropped 1-8 lines each at page turns,
# two of them already submitted to KDP. The prose rule to vendor the patched file was
# not enough, so this refuses mechanically. Any vendored polyfill must match the patched one.
PATCHED="$HERE/../paged.polyfill.patched-0.4.3.js"
for V in vendor/paged.polyfill*.js; do
  [ -e "$V" ] || continue
  case "$V" in *stock*|*backup*) continue;; esac
  if cmp -s "$V" "$PATCHED"; then echo "ok: $V is patched"; else
    echo "FAIL: $V is NOT the patched renderer — cp \"$PATCHED\" \"$V\" and rebuild"; FAIL=1; fi
done
ls vendor/paged.polyfill*.js >/dev/null 2>&1 || echo "warn: no vendor/paged.polyfill*.js here (run from book/)"
if grep -rqsE "unpkg.com/pagedjs|cdn.jsdelivr.net/npm/pagedjs" --include='*.html' --include='*.mjs' . ; then
  echo "warn: a CDN (stock) Paged.js is referenced — fine for previews only, never for the print build"; fi
echo; echo "== GATE 0: content integrity (the only gate that sees deleted text) =="
python3 "$HERE/content-integrity.py" "$PDF" "$MS" || FAIL=1
echo; echo "== GATE 0b: sentence-level text integrity (catches single lines lost at page turns) =="
# MS may be markdown or built HTML; HTML is flattened to one line per block first.
case "$MS" in *.html) TI_SRC=$(mktemp); python3 "$HERE/html2lines.py" "$MS" > "$TI_SRC";; *) TI_SRC="$MS";; esac
python3 "$HERE/text-integrity.py" "$PDF" "$TI_SRC" || FAIL=1
echo; echo "== verse integrity: short lines, refrains and reading order =="
if [ "${#VERSE_SOURCES[@]}" -gt 0 ]; then
  python3 "$HERE/verse-integrity.py" "$PDF" "${VERSE_SOURCES[@]}" || FAIL=1
else
  python3 "$HERE/verse-integrity.py" --if-marked "$PDF" "$MS" || FAIL=1
fi
echo; echo "== text-layer defect sweep =="
QC=$(node "$HERE/qa-check.mjs" "$PDF" 2>&1); QCRC=$?
echo "$QC"
# near-empty pages are informational (conventional blanks/pad versos flag here);
# every OTHER defect class is a hard fail
if [ $QCRC -ne 0 ] && echo "$QC" | grep -vE 'near-empty|^QA:' | grep -q '\['; then FAIL=1; fi
echo; echo "== geometry (bbox vs block/trim) =="
python3 "$HERE/bbox-sweep.py" "$PDF" --trim-w "$TRIM_W" --block-w "$BLOCK_W" || FAIL=1
echo; echo "== blanks + font embedding =="
bash "$HERE/blank-and-fonts.sh" "$PDF" || FAIL=1
if [ -n "$CHARS" ]; then
  echo; echo "== ornament glyph coverage =="
  python3 "$HERE/glyph-check.py" --fonts "$FONTS" --chars "$CHARS" || FAIL=1
fi
echo
if [ "$FAIL" -ne 0 ]; then echo "GATES: FAIL — do not show the author, do not ship"; exit 1; fi
echo "GATES: all green (KDP Print Previewer at upload remains the final gate)"
