#!/usr/bin/env python3
"""text-integrity: prove every sentence of manuscript.md prints in the PDF.

Added 2026-09-25 after finding that the stock Paged.js renderer had silently
dropped lines at page turns in the shipped July build. Run after every build:
  python3 src/text-integrity.py out/Keeping-One-Cow-Interior.pdf content/manuscript.md
Exit 1 if any sentence of 6+ words is missing.

2026-09-25 revision: the first version over-flagged on three checker artifacts
found by hand-auditing every MISSING line against the actual PDF (pdftotext +
rendered page images). Fixed here, all conservative / evidence-based:

  1. Running heads. The original letter-spacing heuristic (>60% of a line's
     words <=2 chars) both under- and over-fired: some running heads aren't
     letter-spaced (missed them, corrupting the body with heading text mid-
     sentence) and some ordinary prose lines are short-word-heavy by chance
     ("...it wouldn't break us up if it didn't prove a success, so I" is
     61% <=2-char words) and got wrongly deleted. Replaced with a recurrence
     filter: any line that appears verbatim 2+ times anywhere in the book is
     a running head/header and gets stripped, regardless of typesetting
     style. A real heading or sentence essentially never repeats verbatim by
     coincidence; a running head always does (once per page/spread).

  2. Footnotes. Page-bottom footnotes ("1. ..." / "a. ... —Ed.") sit between
     two halves of the body sentence whose reference triggered them, on
     whichever page the layout happened to break — not at the marker's
     position in manuscript.md, so a positional fix doesn't work. Detected
     structurally instead: within each PDF page, a block of lines ending
     right at the folio number and starting with a footnote-marker line
     ("<n>. " or "<letter>. ") is a footnote. It's spliced out of the main
     body (so it no longer interrupts the surrounding sentence) and appended
     to the body afterward (so @FOOTNOTE lines in the manuscript, which are
     checked as their own sentences, still find it).

  3. Ligature drop. This PDF's text layer occasionally drops the second
     letter of an "fi" ligature at the very start of a justified line
     ("fifteenth" -> "ffteenth", "first" -> "frst") — confirmed by rendering
     the page: the print is correct, only the invisible text layer is wrong.
     Handled by collapsing "fi"/"fl" to "f" in the normalized form of BOTH
     the PDF body and the manuscript sentence, so the comparison is blind to
     whether the ligature survived extraction.

None of this weakens real-drop detection: deleting a sentence from the PDF
text still fails every one of these normalizations, because they only
canonicalize matching representations of the *same* text. Verify with
--text, e.g.:
  pdftotext out/Keeping-One-Cow-Interior.pdf /tmp/t.txt
  python3 -c "t=open('/tmp/t.txt').read(); open('/tmp/t.txt','w').write(t.replace('some distinctive phrase from manuscript.md',''))"
  python3 src/text-integrity.py out/Keeping-One-Cow-Interior.pdf content/manuscript.md --text /tmp/t.txt
  # -> should report the deleted sentence MISSING
"""
import re, subprocess, sys, argparse

FOLIO_RE = re.compile(r'\s*([ivxlc]+|\d+)\s*', re.I)
FOOTNOTE_START_RE = re.compile(r'^\s*(?:[0-9]{1,2}|[a-z])\.\s+\S')


def norm(s: str) -> str:
    # Collapse fi/fl -> f per WORD (before joining words together), so the
    # ligature-drop tolerance (see module docstring) never bridges a real
    # word boundary, e.g. "calf. It" must not become "calft".
    words = re.findall(r'[a-z0-9]+', s.lower())
    words = [re.sub(r'f[il]', 'f', w) for w in words]
    return ''.join(words)


def split_footnotes(raw_text: str) -> str:
    """Return (raw_text with page-bottom footnote blocks excised, concatenated
    footnote text). Footnotes are pulled completely out of the page flow —
    not just to the bottom of their own page — because a footnote sits
    between the two halves of whichever body sentence happens to be
    printing when the page runs out, which is often NOT the sentence that
    triggered it. The excised text is still returned (appended once, at the
    very end of the whole document) so @FOOTNOTE lines in manuscript.md,
    checked as their own sentences, can still find it."""
    pages = raw_text.split('\x0c')
    out_pages = []
    footnotes = []
    for page in pages:
        lines = page.split('\n')
        # Find the folio: the last non-blank line, if it's just a page number
        # -- or, occasionally, a 1-3 digit page number pdftotext glues onto
        # the last word of that line with no separator at all ("...one of
        # cow33"), which would otherwise fuse two real words together
        # ("cow" + "peas" -> "cowpeas" is fine; "cow33peas" is not). Require
        # a letter right before the digits so a genuine number spanning the
        # whole line isn't split.
        folio_idx = None
        for i in range(len(lines) - 1, -1, -1):
            if lines[i].strip() == '':
                continue
            stripped = lines[i].strip()
            if FOLIO_RE.fullmatch(stripped):
                folio_idx = i
            else:
                glued = re.match(r'^(.*[a-zA-Z])(\d{1,3})$', stripped)
                if glued:
                    lines[i] = glued.group(1)
                    folio_idx = i + 1
            break  # only ever consider the very last non-blank line
        if folio_idx is None:
            out_pages.append('\n'.join(lines))
            continue
        # Look up to 12 lines above the folio for the start of a footnote block.
        lookback_start = max(0, folio_idx - 12)
        marker_idx = None
        for i in range(lookback_start, folio_idx):
            if FOOTNOTE_START_RE.match(lines[i]):
                marker_idx = i
                break
        if marker_idx is None:
            out_pages.append('\n'.join(lines))
            continue
        footnotes.append('\n'.join(lines[marker_idx:folio_idx]))
        body_lines = lines[:marker_idx] + lines[folio_idx:]
        out_pages.append('\n'.join(body_lines))
    return '\x0c'.join(out_pages), '\n'.join(footnotes)


def is_letter_spaced(line: str) -> bool:
    """True for headings typeset with letter-spacing ('K e e p i n g O n e
    C ow'), where pdftotext emits most tokens as single characters. Using
    single-char share (not <=2-char share, the original heuristic) avoids
    false-triggering on ordinary short-word-heavy prose ("means of a gate
    at d." is 4/6 words <=2 chars, but 0 single-char tokens)."""
    words = line.split()
    if len(words) < 4:
        return False
    singles = sum(1 for w in words if len(w) == 1)
    return singles > 0.5 * len(words)


def build_body(pdf_text: str) -> str:
    t, footnotes = split_footnotes(pdf_text)

    # A line that recurs verbatim anywhere in the book is page furniture
    # (running head/header), whatever its typesetting. Real body text,
    # including one-off chapter subtitles, essentially never repeats
    # verbatim by coincidence.
    line_counts = {}
    for l in t.split('\n'):
        s = l.strip()
        if s:
            line_counts[s] = line_counts.get(s, 0) + 1

    # A handful of running heads are letter-spaced AND appear only once
    # (their chapter is short enough to hit only one page break), so
    # recurrence alone misses them. Those are always the very first line
    # of their page (immediately after the \x0c break) — unlike a letter-
    # spaced chapter SUBTITLE, which follows a title line and a byline and
    # sits a couple of lines further down. Catch those by position too.
    keep = []
    for page in t.split('\x0c'):
        first_nonblank_seen = False
        for l in page.split('\n'):
            is_first = not first_nonblank_seen and l.strip() != ''
            if l.strip() != '':
                first_nonblank_seen = True
            drop = l.strip() != '' and (
                line_counts.get(l.strip(), 0) >= 3   # 2 lets a coincidental
                                                       # word-wrap repeat (e.g.
                                                       # "neighbors." landing
                                                       # alone on a line twice)
                                                       # masquerade as a header;
                                                       # true running heads recur
                                                       # once per page/spread, well
                                                       # past 3, in a 200pp book.
                or (is_first and is_letter_spaced(l))
            )
            if not FOLIO_RE.fullmatch(l) and not drop:
                keep.append(l)
        keep.append('\x0c')
    t = '\n'.join(keep)
    t = re.sub(r'[‐\xad-]\s*\n\s*', '', t)        # rejoin hyphenated breaks
    # Footnote text goes on the end, out of the way of whatever sentence it
    # interrupted in the original layout, but still present so a manuscript
    # @FOOTNOTE line can find its own text.
    return norm(t) + norm(footnotes)


def check(body: str, md_path: str):
    missing = []
    for line in open(md_path, encoding='utf8'):
        line = line.strip()
        if not line or line.startswith(('<', '@FIG', '@PLATE', '@CUT', '@FRONTISPIECE', '#')):
            continue
        line = re.sub(r'^@\w+:\s*(\w+\s*\|)?', '', line)
        line = re.sub(r'\{\{pg:[^}]*\}\}', '\x00', line)
        line = re.sub(r'\{\{[^}]*\}\}|\[\[\w+:|\]\]|<[^>]+>|[*_]', '', line)
        for sent in re.split(r'(?<=[.!?;:])\s+', line):
            if len(sent.split()) < 6:
                continue
            if not all(norm(part) in body for part in sent.split('\x00')):
                missing.append(sent.replace('\x00', '…'))
    return missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf', help='PDF to check (ignored if --text is given)')
    ap.add_argument('md', help='manuscript.md to check against')
    ap.add_argument('--text', help='read pdftotext output from this file instead of running pdftotext on pdf (for testing)')
    args = ap.parse_args()

    if args.text:
        pdf_text = open(args.text, encoding='utf8').read()
    else:
        pdf_text = subprocess.run(['pdftotext', args.pdf, '-'], capture_output=True, text=True).stdout

    body = build_body(pdf_text)
    missing = check(body, args.md)
    for s in missing:
        print('MISSING:', s[:140])
    print(f'text-integrity: {len(missing)} missing sentence(s)')
    sys.exit(1 if missing else 0)


if __name__ == '__main__':
    main()
