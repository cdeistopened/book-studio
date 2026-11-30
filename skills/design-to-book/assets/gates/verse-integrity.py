#!/usr/bin/env python3
"""Check source verse against complete printed lines, in order, including refrains."""
import argparse
from bisect import bisect_left
from collections import defaultdict
from html import unescape
from html.parser import HTMLParser
from itertools import groupby
from math import ceil
from pathlib import Path
import re
import subprocess
import sys
import unicodedata


class VerseHTML(HTMLParser):
    """Read marked verse blocks, treating inline styling as part of the same line."""

    blocks = {"poem", "poem2", "stanza", "verse", "verse-line", "verse-extract"}
    void = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self):
        super().__init__()
        self.stack = []
        self.parts = []
        self.lines = []
        self.marked = False

    def finish_line(self):
        line = " ".join("".join(self.parts).split())
        if line:
            self.lines.append(line)
        self.parts.clear()

    def handle_starttag(self, tag, attrs):
        classes = set((dict(attrs).get("class") or "").split())
        if not self.stack and not classes.intersection(self.blocks):
            return
        self.marked = True
        hidden = bool(self.stack and self.stack[-1][1]) or tag in {"script", "style"} or bool(
            classes.intersection({"pagenum", "fnanchor"})
        )
        boundary = not hidden and (
            tag in {"br", "div", "p"} or bool(classes.intersection({"l", "verse-line"}))
        )
        if boundary:
            self.finish_line()
        if tag not in self.void:
            self.stack.append((tag, hidden, boundary))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                if i == 0 or any(frame[2] for frame in self.stack[i:]):
                    self.finish_line()
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.stack and not self.stack[-1][1]:
            self.parts.append(data)


def markdown_verse(text, parser, path):
    inside = False
    code_fence = None
    for raw in text.splitlines():
        line = raw.strip()
        if code_fence:
            if line.startswith(code_fence) and set(line) == {code_fence[0]}:
                code_fence = None
            continue
        fence = re.match(r"^(`{3,}|~{3,})", line)
        if not inside and not parser.stack and fence:
            code_fence = fence[1]
        elif not parser.stack and re.fullmatch(r":::\s*verse", line):
            if inside:
                raise ValueError(f"{path}: nested :::verse without a closing :::")
            parser.marked = inside = True
        elif inside and line == ":::":
            inside = False
        elif inside or (not parser.stack and line.startswith("@VERSE:")):
            parser.marked = True
            rows = [line] if inside else line[len("@VERSE:"):].split("|")
            for row in rows:
                clean = unescape(re.sub(r"</?(?:em|i|strong|b)>", "", row, flags=re.I)).strip()
                if clean:
                    parser.lines.append(clean)
        else:
            parser.feed(raw + "\n")
    if inside:
        raise ValueError(f"{path}: unclosed :::verse fence")


def source_lines(path, if_marked):
    text = path.read_text(encoding="utf-8-sig")
    ext = path.suffix.lower()
    if ext == ".txt" and not if_marked:
        marked, lines = True, [line.strip() for line in text.splitlines() if line.strip()]
    else:
        parser = VerseHTML()
        if ext in {".html", ".htm", ".xhtml"}:
            parser.feed(text)
        else:
            markdown_verse(text, parser, path)
        parser.close()
        if parser.stack:
            raise ValueError(f"{path}: unclosed HTML verse block")
        marked, lines = parser.marked, parser.lines
    if not lines and (marked or not if_marked):
        raise ValueError(f"{path}: no verse lines to check")
    return lines


def words(line):
    line = unicodedata.normalize("NFKC", line).casefold()
    return tuple(re.findall(r"[^\W_]+", line.replace("’", "").replace("'", "").replace("\u00ad", "")))


def body_pages(pdf):
    # Poppler's layout mode keeps marginal line numbers aligned with the text.
    # Crop each trim size separately so a mixed-size PDF keeps its own margins.
    name = str(pdf.resolve())
    info = subprocess.check_output(["pdfinfo", "-f", "1", "-l", "2147483647", name], encoding="utf-8")
    sizes = re.findall(r"^Page\s+(\d+) size:\s+([\d.]+) x ([\d.]+) pts", info, re.M)
    turns = dict(re.findall(r"^Page\s+(\d+) rot:\s+(\d+)", info, re.M))
    if not sizes or len(sizes) != len(turns):
        raise ValueError("could not read the PDF page dimensions")
    dimensions = [(float(h), float(w)) if int(turns[p]) % 180 else (float(w), float(h))
                  for p, w, h in sizes]
    for (width, height), run in groupby(enumerate(dimensions, 1), key=lambda row: row[1]):
        pages = [p for p, _ in run]
        top = round(height * 0.05)
        text = subprocess.check_output([
            "pdftotext", "-layout", "-cropbox", "-r", "72", "-x", "0", "-W", str(ceil(width)), "-y", str(top),
            "-H", str(ceil(height) - 2 * top), "-f", str(pages[0]), "-l", str(pages[-1]),
            "-enc", "UTF-8", name, "-",
        ], encoding="utf-8")
        chunks = text.removesuffix("\f").split("\f")
        if len(chunks) != len(pages):
            raise ValueError("text extraction returned an unexpected page count")
        yield from zip(pages, chunks)


def printed_lines(pdf):
    lines = []
    starts = defaultdict(list)
    for page, contents in body_pages(pdf):
        for line in contents.splitlines():
            line = line.strip()
            tokens = words(line)
            if not tokens:
                continue
            starts[tokens[0]].append(len(lines))
            # Verse anthologies set marginal line numbers apart from the verse.
            # Keep both readings so a numeral belonging to the verse can still match.
            readings = [tokens]
            if len(tokens) > 1 and re.search(r"\S[ \t]{2,}\d+$", line):
                readings.append(tokens[:-1])
            lines.append((page, readings))
    return lines, starts


def match_end(lines, start, wanted):
    """A long source line may wrap onto consecutive printed lines on one page."""
    page = lines[start][0]
    offsets = {0}
    for pos in range(start, len(lines)):
        if lines[pos][0] != page:
            break
        next_offsets = set()
        for offset in offsets:
            for reading in lines[pos][1]:
                end = offset + len(reading)
                if wanted[offset:end] == reading:
                    next_offsets.add(end)
        if len(wanted) in next_offsets:
            return pos + 1
        if not next_offsets:
            break
        offsets = next_offsets
    return None


def occurrences(printed, starts, wanted, cursor, last_page=None):
    if not wanted:
        return
    indices = starts[wanted[0]]
    for i in range(bisect_left(indices, cursor), len(indices)):
        pos = indices[i]
        page = printed[pos][0]
        if last_page is not None and page > last_page:
            break
        end = match_end(printed, pos, wanted)
        if end is not None:
            yield page, end


def audit(pdf, paths, if_marked=False):
    sources = [(path, source_lines(path, if_marked)) for path in paths]
    if not any(lines for _, lines in sources):
        print("verse-integrity: no marked verse in manuscript")
        return 0
    printed, starts = printed_lines(pdf)
    cursor = checked = missing = 0
    for path, lines in sources:
        seen = set()
        last_page = None
        for n, line in enumerate(lines, 1):
            wanted = words(line)
            if not wanted:
                raise ValueError(f"{path}, verse line {n}: no words to compare")
            checked += 1
            for page, end in occurrences(printed, starts, wanted, cursor):
                # A first-line index can contain an exact copy of a lost refrain.
                # A distant repeat needs an adjacent source line to put it in context.
                if wanted in seen and last_page is not None and page > last_page + 1:
                    following = words(lines[n]) if n < len(lines) else ()
                    if not any(occurrences(printed, starts, following, end, page + 1)):
                        continue
                cursor, last_page = end, page
                break
            else:
                print(f"UNMATCHED {path.name}, verse line {n}: {line}")
                missing += 1
            seen.add(wanted)
    print(f"verse-integrity: {checked - missing}/{checked} source lines matched in order")
    return 1 if missing else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("sources", type=Path, nargs="+", help="masters in publication order")
    parser.add_argument("--if-marked", action="store_true", help="skip an unmarked prose manuscript")
    args = parser.parse_args()
    try:
        sys.exit(audit(args.pdf, args.sources, args.if_marked))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"verse-integrity: {exc}\n")
