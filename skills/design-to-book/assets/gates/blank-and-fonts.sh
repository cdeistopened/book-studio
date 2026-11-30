#!/bin/bash
# Blank-page census + font embedding gate.
# Usage: blank-and-fonts.sh book.pdf
# Blanks are REPORTED (compare against the book's conventional-blank list);
# a non-embedded or Type 3 font FAILS (Type 3 = Chrome subset failure — see
# the variable-TTF trap in the skill).
set -u
PDF="$1"
N=$(pdfinfo "$PDF" | awk '/^Pages/{print $2}')
echo "-- blank pages:"
for p in $(seq 1 "$N"); do
  [ -z "$(pdftotext -f "$p" -l "$p" "$PDF" - 2>/dev/null | tr -d ' \n\f')" ] && echo "blank p$p"
done
echo "-- fonts:"
pdffonts "$PDF"
BAD=$(pdffonts "$PDF" | awk 'NR>2 && ($5=="no" || $2=="Type" && $3=="3")' | wc -l | tr -d ' ')
T3=$(pdffonts "$PDF" | awk 'NR>2 && $2=="Type" && $3=="3"' | wc -l | tr -d ' ')
if [ "$T3" -gt 0 ]; then echo "FATAL: Type 3 font present (Chrome subset failure)"; exit 1; fi
if pdffonts "$PDF" | awk 'NR>2 && $(NF-3)=="no"{f=1} END{exit !f}'; then
  echo "FATAL: non-embedded font"; exit 1
fi
echo "fonts: all embedded, no Type 3"
