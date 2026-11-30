#!/usr/bin/env python3
"""lint-idml.py — structural audit of an IDML package before InDesign sees it.
Checks: XML well-formedness, designmap src files exist, StoryList matches story
files, every ParentStory resolves, threading chains are symmetric, applied
masters/styles resolve. Usage: python3 lint-idml.py <file.idml>"""
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

path = sys.argv[1]
z = zipfile.ZipFile(path)
names = z.namelist()
errors, warnings = [], []

# 1. well-formedness
docs = {}
for n in names:
    if n.endswith(".xml"):
        try:
            docs[n] = ET.fromstring(z.read(n))
        except ET.ParseError as e:
            errors.append(f"XML parse error in {n}: {e}")
if errors:
    print("\n".join("ERROR " + e for e in errors)); sys.exit(1)

if names[0] != "mimetype":
    errors.append("mimetype is not the first zip entry")

dm = docs["designmap.xml"]
IDPKG = "{http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging}"

# 2. designmap src files all exist
for el in dm.iter():
    src = el.attrib.get("src")
    if src and src not in names:
        errors.append(f"designmap references missing file: {src}")

# 3. StoryList == story files
storylist = set(dm.attrib["StoryList"].split())
storyfiles = {re.match(r"Stories/Story_(.+)\.xml", n).group(1)
              for n in names if n.startswith("Stories/")}
if storylist != storyfiles:
    errors.append(f"StoryList mismatch: only-in-list={storylist - storyfiles} "
                  f"only-on-disk={storyfiles - storylist}")

# 4. collect frames across spreads+masters; check ParentStory + threading
frames = {}
for n, root in docs.items():
    if "/Spread_" in n or "/MasterSpread_" in n:
        for tf in root.iter("TextFrame"):
            frames[tf.attrib["Self"]] = tf.attrib
for fid, a in frames.items():
    ps = a["ParentStory"]
    if ps not in storylist:
        errors.append(f"{fid}: ParentStory {ps} not in StoryList")
    for key, direction in (("PreviousTextFrame", "NextTextFrame"),
                           ("NextTextFrame", "PreviousTextFrame")):
        ref = a[key]
        if ref != "n":
            if ref not in frames:
                errors.append(f"{fid}: {key} -> {ref} does not exist")
            elif frames[ref][direction] != fid:
                errors.append(f"{fid}: asymmetric thread {key}->{ref} "
                              f"(its {direction} is {frames[ref][direction]})")

# 5. chains: one frame chain per multi-frame story, contiguous
for story in storylist:
    chain = [f for f, a in frames.items() if a["ParentStory"] == story]
    heads = [f for f in chain if frames[f]["PreviousTextFrame"] == "n"]
    if chain and len(heads) != 1:
        errors.append(f"story {story}: {len(heads)} chain heads across {len(chain)} frames")

# 6. applied masters + styles resolve
master_ids = {ms.attrib["Self"] for n, root in docs.items() if "/MasterSpread_" in n
              for ms in root.iter("MasterSpread")}
for n, root in docs.items():
    if "/Spread_" in n:
        for pg in root.iter("Page"):
            m = pg.attrib.get("AppliedMaster", "n")
            if m != "n" and m not in master_ids:
                errors.append(f"page {pg.attrib['Self']}: AppliedMaster {m} unknown")

styles_root = docs["Resources/Styles.xml"]
pstyles = {s.attrib["Self"] for s in styles_root.iter("ParagraphStyle")}
cstyles = {s.attrib["Self"] for s in styles_root.iter("CharacterStyle")}
used_p, used_c = set(), set()
for n, root in docs.items():
    if n.startswith("Stories/"):
        for r in root.iter("ParagraphStyleRange"):
            s = r.attrib.get("AppliedParagraphStyle")
            if s:
                used_p.add(s)
        for r in root.iter("CharacterStyleRange"):
            s = r.attrib.get("AppliedCharacterStyle")
            if s:
                used_c.add(s)
for s in sorted(used_p):
    if s not in pstyles:
        errors.append(f"paragraph style used but undefined: {s}")
for s in sorted(used_c):
    bare = s if s.startswith("CharacterStyle/") else f"CharacterStyle/{s}"
    if s not in cstyles and bare not in cstyles:
        errors.append(f"character style used but undefined: {s}")

# 7. sections reference real pages
page_ids = {pg.attrib["Self"] for n, root in docs.items() if "/Spread_" in n
            for pg in root.iter("Page")}
for sec in dm.iter("Section"):
    if sec.attrib["PageStart"] not in page_ids:
        errors.append(f"section {sec.attrib['Self']}: PageStart missing")

fn = sum(len(list(root.iter("Footnote"))) for n, root in docs.items() if n.startswith("Stories/"))
print(f"frames={len(frames)} stories={len(storylist)} masters={len(master_ids)} "
      f"pages={len(page_ids)} footnotes={fn}")
for w in warnings:
    print("WARN", w)
if errors:
    print("\n".join("ERROR " + e for e in errors)); sys.exit(1)
print("LINT CLEAN")
