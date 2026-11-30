#!/usr/bin/env python3
"""
build-clm-idml.py — generate catholic-land-movement.idml from scratch.
Sibling of build-idml.py (Rerum Novarum). Differences: three parts (Chesterton
foreword / McNabb / Shove) each opening on a recto, full-page section-divider PLATES
on the versos that fall facing them, an extract family for the papal passages McNabb
quotes at length, and one synthesised footnote (pandoc emitted it as a blockquote).

The document InDesign opens must carry proper conventions, not a facsimile:
  - 6x9in facing pages, mirrored margins (0.78in gutter / 0.58in outer)
  - three parent pages: A-Text (running heads + folios), B-Bare, C-Folio
  - ONE threaded story for the encyclical across all text pages; a second
    threaded chain for the preface; static front-matter pages
  - named paragraph/character styles carrying the clm.css design system
  - live InDesign footnotes with superscript references
  - sections: lowercase-roman front matter, arabic restarting at the text

Story XML comes from the pandoc ICMLs (same DOM vocabulary as IDML stories);
this script builds the shell around them: designmap, masters, spreads, styles,
preferences, and the zip package (mimetype stored first, like an EPUB).
"""
import os
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
CLM = ROOT.parent.parent                       # project root
ICML_DIR = Path(os.environ.get("ICML_DIR", str(ROOT / "icml" / "catholic-land-movement")))
SKELETON = ROOT / "skeleton"
OUT = ROOT / "catholic-land-movement.idml"

# linked art ships in a Links/ folder beside the .idml (standard InDesign handoff);
# the recipient relinks in one click on their end
LINKS = ROOT / "Links"
LINKS.mkdir(exist_ok=True)
import shutil
_logo_src = CLM / "Catholic Land Movement" / "book" / "assets" / "ihs-press-logo.png"
if _logo_src.exists():
    shutil.copy(_logo_src, LINKS / "ihs-press-logo.png")
IHS_LOGO_URI = "file:" + str(LINKS / "ihs-press-logo.png").replace(" ", "%20")

# ---------------------------------------------------------------- geometry ---
PW, PH = 432.0, 648.0                          # 6 x 9 in, points
M_TOP, M_BOT = 56.88, 48.24                    # 0.79 / 0.67 in (series geometry)
M_IN, M_OUT = 56.16, 41.76                     # 0.78 gutter / 0.58 outer
BLOCK_W = PW - M_IN - M_OUT                    # 334.08 = 4.64in
BLOCK_TOP = -PH / 2 + M_TOP                    # spread coords: y in [-324, 324]
BLOCK_BOT = PH / 2 - M_BOT
HEAD_TOP = -PH / 2 + 24.4                      # running-head frame top (clm.css)
FOLIO_TOP = PH / 2 - 44.0                      # folio frame top; baseline ~0.42in up

import os
N_CONTENTS_PAGES = int(os.environ.get("CONTENTS_PAGES", "6"))   # threaded, trimmed after measuring
N_PREFACE_PAGES = int(os.environ.get("PREFACE_PAGES", "8"))     # threaded, trimmed after measuring
N_TEXT_PAGES = int(os.environ.get("TEXT_PAGES", "62"))
# Each part opens on a recto (StartParagraph=NextOddPage), which leaves the preceding
# verso blank. Those blanks are exactly where the section-divider plates belong, so a
# plate is OVERLAID on an existing page rather than inserted — pagination is unaffected.
# Format: "<0-based text-page index>:<asset>,..."  Measure once, then set.
PLATES = dict(
    (int(k), v) for k, v in
    (item.split(":") for item in os.environ.get("PLATES", "").split(",") if item)
)          # threaded, trimmed after measuring
OPENER_PAGES = {int(x) for x in os.environ.get("OPENER_PAGES", "").split(",") if x}
# Copyfitting. A spread whose two pages end at different depths reads as a mistake, and it
# happens whenever a subhead's keep-options push it forward and leave the verso short. The
# cure is to run the FACING page short by the same amount, so both bottoms land together.
# "<text index>:<lines>" — measured off the proof, never guessed. (Charlie, 08-05: "bring
# one or even two lines from this page onto the next page, even up the bottoms.")
SHORT_PAGES = dict(
    (int(k), int(v)) for k, v in
    (item.split(":") for item in os.environ.get("SHORT_PAGES", "").split(",") if item)
)
RN_BOOK = CLM / "Catholic Land Movement" / "book"

esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def frame_geometry(x0, y0, x1, y1):
    return (
        '<Properties><PathGeometry><GeometryPathType PathOpen="false">'
        "<PathPointArray>"
        f'<PathPointType Anchor="{x0} {y0}" LeftDirection="{x0} {y0}" RightDirection="{x0} {y0}"/>'
        f'<PathPointType Anchor="{x0} {y1}" LeftDirection="{x0} {y1}" RightDirection="{x0} {y1}"/>'
        f'<PathPointType Anchor="{x1} {y1}" LeftDirection="{x1} {y1}" RightDirection="{x1} {y1}"/>'
        f'<PathPointType Anchor="{x1} {y0}" LeftDirection="{x1} {y0}" RightDirection="{x1} {y0}"/>'
        "</PathPointArray></GeometryPathType></PathGeometry></Properties>"
    )


def text_frame(self_id, story, x0, y0, x1, y1, prev="n", nxt="n"):
    return (
        f'<TextFrame Self="{self_id}" ParentStory="{story}" '
        f'PreviousTextFrame="{prev}" NextTextFrame="{nxt}" ContentType="TextType" '
        'StrokeWeight="0" FillColor="Swatch/None" StrokeColor="Swatch/None" '
        'AppliedObjectStyle="ObjectStyle/$ID/[Normal Text Frame]" ItemTransform="1 0 0 1 0 0">'
        + frame_geometry(x0, y0, x1, y1)
        + '<TextFramePreference TextColumnCount="1" VerticalJustification="TopAlign" '
        'FirstBaselineOffset="LeadingOffset" AutoSizingType="Off"/>'
        "</TextFrame>"
    )


def image_frame(self_id, link_uri, px_w, px_h, x0, y0, width_pt):
    """Rectangle graphic frame with a placed, linked image scaled to width_pt."""
    s = width_pt / px_w
    h = px_h * s
    x1, y1 = x0 + width_pt, y0 + h
    return (
        f'<Rectangle Self="{self_id}" ContentType="GraphicType" StrokeWeight="0" '
        'FillColor="Swatch/None" StrokeColor="Swatch/None" '
        'AppliedObjectStyle="ObjectStyle/$ID/[Normal Graphics Frame]" ItemTransform="1 0 0 1 0 0">'
        + frame_geometry(x0, y0, x1, y1)
        + '<FrameFittingOption AutoFit="false" FittingOnEmptyFrame="Proportionally" '
        'FittingAlignment="CenterAnchor" LeftCrop="0" TopCrop="0" RightCrop="0" BottomCrop="0"/>'
        + f'<Image Self="{self_id}_img" ItemTransform="{s:.6f} 0 0 {s:.6f} {x0} {y0}" '
        'ActualPpi="72 72" ImageRenderingIntent="UseColorSettings">'
        '<Properties><Profile type="string">$ID/Embedded</Profile>'
        f'<GraphicBounds Left="0" Top="0" Right="{px_w}" Bottom="{px_h}"/></Properties>'
        f'<Link Self="{self_id}_lnk" AssetURL="$ID/" AssetID="$ID/" '
        f'LinkResourceURI="{link_uri}" '
        'LinkResourceFormat="$ID/Portable Network Graphics (PNG)" StoredState="Normal" '
        'LinkClassID="35906" LinkClientID="257" LinkResourceModified="false" '
        'LinkObjectModified="false" ShowInUI="true" CanEmbed="true" CanUnembed="true" '
        'CanPackage="true" ImportPolicy="NoAutoImport" ExportPolicy="NoAutoExport"/>'
        "</Image></Rectangle>"
    )


def block_x(side):
    """Text-block x-extent for a page side in spread coordinates (spine at 0)."""
    if side == "verso":
        return (-PW + M_OUT, -M_IN)            # outer .58 | gutter .78
    return (M_IN, PW - M_OUT)                  # gutter .78 | outer .58


# ------------------------------------------------------------------ stories --
def story_wrap(self_id, inner):
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<idPkg:Story xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
        f'<Story Self="{self_id}" TrackChanges="false" StoryTitle="" AppliedTOCStyle="n" AppliedNamedGrid="n">'
        '<StoryPreference OpticalMarginAlignment="true" OpticalMarginSize="12" '
        'FrameType="TextFrameType" StoryOrientation="Horizontal" StoryDirection="LeftToRightDirection"/>'
        f"{inner}</Story></idPkg:Story>"
    )


def para(style, text, char_style="CharacterStyle/$ID/NormalCharacterStyle", raw=False):
    body = text if raw else esc(text)
    return (
        f'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/{esc(style)}">'
        f'<CharacterStyleRange AppliedCharacterStyle="{char_style}">'
        f"<Content>{body}</Content></CharacterStyleRange></ParagraphStyleRange>"
    )


BR = "<Br />"


def icml_story_inner(path):
    """Lift the story content out of a pandoc ICML; drop hyperlink anchors."""
    src = path.read_text()
    m = re.search(r"<Story\b.*?>(.*)</Story>", src, re.S)
    inner = m.group(1)
    inner = re.sub(r"<StoryPreference[^>]*/>", "", inner, count=1)
    inner = re.sub(r"<HyperlinkTextDestination[^>]*/>\s*", "", inner)
    inner = re.sub(r"<!--.*?-->", "", inner, flags=re.S)
    # pandoc references built-in styles UNPREFIXED ("$ID/NormalCharacterStyle");
    # InDesign resolves only fully-prefixed refs ("CharacterStyle/$ID/...").
    # Unresolved refs silently inherit the previous range's formatting — the
    # whole body ran italic after the first italic range until this fix.
    inner = inner.replace('AppliedCharacterStyle="$ID/', 'AppliedCharacterStyle="CharacterStyle/$ID/')
    inner = inner.replace('AppliedParagraphStyle="$ID/', 'AppliedParagraphStyle="ParagraphStyle/$ID/')
    return inner.strip()


def superscript_markers(inner):
    """Give every footnote reference mark its own character range.

    Setting FootnoteOption's MarkerPositioning, or naming a superscript character style
    in FootnoteMarkerStyle, is not enough: InDesign reports both back correctly and still
    composes the mark full-size on the baseline. The mark inherits the position of the
    CharacterStyleRange it physically sits inside, and that inheritance beats the footnote
    options. So split each <Footnote> into a range of its own styled Footnote Reference,
    then reopen the range that was interrupted so the text after the mark is unchanged.
    """
    opens = [(m.start(), m.group(1))
             for m in re.finditer(r'<CharacterStyleRange AppliedCharacterStyle="([^"]+)"', inner)]

    def enclosing(pos):
        style = "CharacterStyle/$ID/NormalCharacterStyle"
        for start, name in opens:
            if start < pos:
                style = name
            else:
                break
        return style

    out, cursor = [], 0
    for m in re.finditer(r"<Footnote\b[^>]*>.*?</Footnote>", inner, re.S):
        out.append(inner[cursor:m.start()])
        out.append("</CharacterStyleRange>"
                   '<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/Footnote Reference">'
                   + m.group(0) + "</CharacterStyleRange>"
                   f'<CharacterStyleRange AppliedCharacterStyle="{enclosing(m.start())}">')
        cursor = m.end()
    return "".join(out) + inner[cursor:]

def opener_drop_cap(inner, first_words, strip_prefix=""):
    """Restyle a story's opening paragraph: drop cap + small-caps run-in.
    first_words: the run-in phrase as printed (e.g. 'That the spirit of revolutionary').
    strip_prefix: literal text removed first (the '1. ' — print edition's ¶1 is unnumbered)."""
    lead = strip_prefix + first_words
    needle = (
        '<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Paragraph">\n'
        '  <CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/NormalCharacterStyle">\n'
        f'    <Content>{esc(lead)}'
    )
    replacement = (
        '<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Paragraph First">'
        '<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/NormalCharacterStyle">'
        f'<Content>{esc(first_words[0])}</Content></CharacterStyleRange>'
        '<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/Small Caps">'
        f'<Content>{esc(first_words[1:])}</Content></CharacterStyleRange>'
        '<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/NormalCharacterStyle">'
        "<Content>"
    )
    if needle not in inner:
        raise SystemExit(f"drop-cap anchor not found: {lead[:60]!r}")
    return inner.replace(needle, replacement, 1)


main_inner = icml_story_inner(ICML_DIR / "catholic-land-movement.icml")

# The pamphlet's ICML opens with the book title + subtitle + byline as Header1/2/3.
# Same call as Rerum Novarum: page 1 of the text should NOT repeat the title page.
# Drop those three blocks; the Foreword's own opener carries the page.
def strip_repeated_titlepage(inner):
    out = inner
    for frag in ("The Catholic Land Movement",
                 "Its Motives, Aims, and Methods",
                 "Father Vincent McNabb, O.P., with Commander Herbert Shove, R.N."):
        m = re.search(r"<ParagraphStyleRange\b(?:(?!</ParagraphStyleRange>).)*?"
                      + re.escape(frag) + r"(?:(?!</ParagraphStyleRange>).)*?</ParagraphStyleRange>\s*(<Br />)?",
                      out, re.S)
        if m:
            out = out[:m.start()] + out[m.end():]
    return out.lstrip()


main_inner = strip_repeated_titlepage(main_inner)

# McNabb argues by quotation: the section opens with a scripture verse and then four
# separate passages from Leo XIII and Pius XI, one of them running five paragraphs.
# Pandoc emits all of it as ordinary body text, so the page arrives as an undifferentiated
# wall of prose in quotation marks. Two distinct things are happening and they need two
# distinct treatments:
#
#   SCRIPTURE — a wholly-italic verse closing on a chapter-and-verse citation
#     ("Out of Egypt have I called my son. (Matt. ii, 15)"). Centred, italic, generous air.
#     Three of these in the book.
#
#   EXTRACT — a prose quotation, always opening on a curly left double quote. Set on a
#     narrower measure at a smaller size, which is what actually separates it from the
#     argument; the quotation marks are the author's, not the design's. A running
#     quotation keeps its paragraphs TIGHT (they are one utterance) but takes air above
#     and below the group, so four extract styles carry the four positions a paragraph
#     can occupy. Ten paragraphs across five quotations.
#
# InDesign has no "space between paragraphs of the same style" property exposed on
# ParagraphStyle (probed against 2025), so the position has to be carried by the style.
def paragraph_blocks(inner):
    return list(re.finditer(r"<ParagraphStyleRange\b.*?</ParagraphStyleRange>", inner, re.S))


def plain(block):
    return re.sub(r"\s+", " ",
                  "".join(re.findall(r"<Content>(.*?)</Content>", block, re.S))).strip()


def is_scripture(block, txt):
    """Wholly italic apart from a trailing citation, and short."""
    if 'AppliedParagraphStyle="ParagraphStyle/Paragraph"' not in block:
        return False
    if not txt.endswith(")") or len(txt) >= 300:
        return False
    runs = re.findall(
        r'<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/([^"]+)"(.*?)'
        r"</CharacterStyleRange>", block, re.S)
    italic = [plain(c) for cs, c in runs if "Italic" in cs and plain(c)]
    roman = [plain(c) for cs, c in runs if "Italic" not in cs and plain(c)]
    # the only roman text allowed is the citation itself — parens, refs, punctuation
    return bool(italic) and all(re.match(r"^[\s().,;:0-9a-zA-Z’—-]+$", r) for r in roman)


def retag_extracts(inner):
    blocks = paragraph_blocks(inner)
    texts = [plain(b.group(0)) for b in blocks]
    # The source prints a running quotation the traditional way: an opening quote mark on
    # every paragraph, a closing one only at the very end. So a quoted paragraph WITHOUT a
    # closing mark is continued by the next one — which is what separates McNabb's single
    # five-paragraph passage from the four one-paragraph quotations sitting beside it.
    # Adjacency alone would weld all of them into one block.
    quoted = [t.startswith("“") for t in texts]      # curly left double quote
    ends = ["”" in t for t in texts]                  # curly right double quote
    out, cursor = [], 0
    for i, m in enumerate(blocks):
        block, txt = m.group(0), texts[i]
        new = block
        if is_scripture(block, txt):
            new = block.replace('ParagraphStyle/Paragraph"', 'ParagraphStyle/Scripture"', 1)
            # Keep the chapter-and-verse together: centred on a narrow measure it
            # otherwise breaks mid-citation ("(Matt. ii, 15; Jer. / xxxi, 15)"). The
            # citation is always the closing roman run — but the space in front of it
            # must stay OUTSIDE the no-break run, or that space stops being a legal break
            # point and the line breaks a word earlier instead ("…called my / son. (Matt.
            # ii, 15; Jer. xxxi, 15)"). So split the space off into a range of its own.
            new = re.sub(
                r"<Content>(\s+)(\([^<]*\))</Content>",
                lambda m: f"<Content>{m.group(1)}</Content></CharacterStyleRange>"
                          '<CharacterStyleRange NoBreak="true" '
                          'AppliedCharacterStyle="CharacterStyle/$ID/NormalCharacterStyle">'
                          f"<Content>{m.group(2)}</Content>",
                new, count=1)
        elif quoted[i]:
            opens = not (i and quoted[i - 1] and not ends[i - 1])
            closes = ends[i]
            style = {(True, True): "Extract",          # a one-paragraph quotation
                     (True, False): "Extract Open",    # first of several
                     (False, False): "Extract Next",   # a middle paragraph
                     (False, True): "Extract Close"}[(opens, closes)]
            new = block.replace('ParagraphStyle/Paragraph"',
                                f'ParagraphStyle/{style}"', 1)
        out.append(inner[cursor:m.start()] + new)
        cursor = m.end()
    return "".join(out) + inner[cursor:]


# McNabb glosses his own Latin — "Flens dico." carries a reference mark, and the gloss
# ("I say it with tears") follows as a separate indented line. Two things were wrong with
# that as it arrived. The mark is U+FF0A FULLWIDTH ASTERISK, which EB Garamond does not
# carry, so it composed as a missing-glyph box; and the gloss sat in the text column as a
# stray blockquote rather than at the foot of the page where a note belongs.
#
# It is a footnote, so make it one — a real InDesign Footnote object, same as the 41 in
# Rerum Novarum. The marker then numbers and positions itself, and the note travels with
# its page for the rest of the book's life.
MARK = "＊"                                   # FULLWIDTH ASTERISK, as pandoc emitted it


def convert_flens_note(inner):
    note = ("<Footnote><ParagraphStyleRange><CharacterStyleRange>"
            "<Content><?ACE 4?></Content></CharacterStyleRange></ParagraphStyleRange>"
            '<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Footnote &gt; Paragraph">'
            '<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/NormalCharacterStyle">'
            "<Content>\t“I say it with tears.”</Content>"
            "</CharacterStyleRange></ParagraphStyleRange></Footnote>")

    # Drop the blockquote that carried the gloss (and the break before it) FIRST. Doing
    # it second would delete the wrong paragraph: the note text inserted below reads
    # "I say it with tears" too, and sits EARLIER in the story than the blockquote does.
    before = inner
    inner = re.sub(
        r"(<Br />\s*)?<ParagraphStyleRange\b(?:(?!</ParagraphStyleRange>).)*?"
        r"I say it with tears(?:(?!</ParagraphStyleRange>).)*?</ParagraphStyleRange>",
        "", inner, count=1, flags=re.S)
    if inner == before:
        raise SystemExit("gloss blockquote not found — did the ICML change?")

    anchor = f"<Content>{MARK} Such compulsion"
    if anchor not in inner:
        raise SystemExit("footnote anchor not found — did the ICML change?")
    inner = inner.replace(anchor, note + "<Content> Such compulsion", 1)
    if MARK in inner:
        raise SystemExit(f"{MARK!r} still present — a marker was left uncoverted")
    return inner


main_inner = convert_flens_note(main_inner)
main_inner = superscript_markers(main_inner)
main_inner = retag_extracts(main_inner)
main_inner = opener_drop_cap(main_inner, "Father Vincent McNabb, who has helped")


def insert_dividers(inner, before_heads):
    """Set a quiet ornament where the argument turns.

    The Shove half runs three Aims, then three Means, then a General Method — a real hinge
    the subheads alone do not show, since they all look alike. A lozenge on its own line
    marks it. U+25CA is in EB Garamond (checked against the cmap — Cormorant carries no
    ornament block at all, which is how the star on Rerum Novarum ended up drawn as a
    vector). Charlie, 08-05: "some kind of simple divider here."
    """
    ornament = ('<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Divider">'
                '<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/NormalCharacterStyle">'
                "<Content>\u25ca</Content></CharacterStyleRange></ParagraphStyleRange><Br />")
    for head in before_heads:
        m = re.search(r'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Header2">'
                      r'(?:(?!</ParagraphStyleRange>).)*?<Content>' + re.escape(head),
                      inner, re.S)
        if m:
            inner = inner[:m.start()] + ornament + inner[m.start():]
    return inner

def break_heads_at_colon(inner, labels):
    """Break a two-line subhead after its colon rather than wherever the measure runs out.

    Every subhead here is "<label>: <title>" ("Seventh Motive: Love of the Fatherland"),
    so when one wraps, the honest break is the colon — otherwise it splits mid-phrase and
    strands a word ("… LOVE OF THE / FATHERLAND"). Charlie, 08-05: "line break after the
    colon if it goes on two lines."

    Which ones wrap is not knowable here — only InDesign's composer knows. So the build is
    two-pass: compose once, ask the proof which Header2 paragraphs came out on more than
    one line, then pass those labels back in through COLON_BREAKS. \u2028 is IDML's forced
    line break (LINE SEPARATOR); a plain \n would do nothing.
    """
    for label in labels:
        needle = f"<Content>{label}: "
        if needle in inner:
            inner = inner.replace(needle, f"<Content>{label}:\u2028", 1)
    return inner

def flush_after_headings(inner):
    """First paragraph under a heading sets flush left — the heading already marks the
    start, so an indent on top of it is a second signal for the same thing. Standard book
    practice, and the style (`Paragraph Flush`) already exists for the encyclical opener."""
    blocks = list(re.finditer(r"<ParagraphStyleRange\b.*?</ParagraphStyleRange>", inner, re.S))
    styles = [re.search(r'AppliedParagraphStyle="ParagraphStyle/([^"]+)"', b.group(0)).group(1)
              for b in blocks]
    out, cursor = [], 0
    for i, m in enumerate(blocks):
        block = m.group(0)
        if i and styles[i] == "Paragraph" and styles[i - 1].startswith("Header"):
            block = block.replace('ParagraphStyle/Paragraph"',
                                  'ParagraphStyle/Paragraph Flush"', 1)
        out.append(inner[cursor:m.start()] + block)
        cursor = m.end()
    return "".join(out) + inner[cursor:]


main_inner = flush_after_headings(main_inner)
main_inner = break_heads_at_colon(
    main_inner, [x for x in os.environ.get("COLON_BREAKS", "").split("|") if x])
main_inner = insert_dividers(
    main_inner, [x for x in os.environ.get("DIVIDERS", "").split("|") if x])

# the three part titles are the book's principal display lines
for t in ("Foreword", "Its Motives", "Its Aims and Methods"):
    main_inner = re.sub(
        r'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Header1">'
        r'(?=(?:(?!</ParagraphStyleRange>).)*?<Content>' + re.escape(t) + r'</Content>)',
        '<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Header1">',
        main_inner, flags=re.S)

stories = {}
stories["st_main"] = story_wrap("st_main", main_inner)

stories["st_halftitle"] = story_wrap(
    "st_halftitle",
    # 2.10in sink is carried by the frame position, not blank lines
    para("Half Title", "THE CATHOLIC LAND MOVEMENT"),
)
stories["st_title"] = story_wrap(
    "st_title",
    para("Title", "THE CATHOLIC")
    + BR + para("Title", "LAND MOVEMENT")
    + BR + para("Title Sub", "Its Motives, Aims, and Methods")
    + BR + para("Title Author", "Father Vincent McNabb, O.P.")
    + BR + para("Title Author Next", "Commander Herbert Shove, R.N.")
    + BR + para("Title Date", "With a Foreword by G. K. Chesterton"),
)
stories["st_title_imprint"] = story_wrap(
    "st_title_imprint", para("Imprint Line", "CATHOLIC LAND MOVEMENT")
)
COPYRIGHT = [
    ("Copyright Title", "THE CATHOLIC LAND MOVEMENT"),
    ("Copyright", "Its Motives, Aims, and Methods"),
    ("Copyright", "By Father Vincent McNabb, O.P., and Commander Herbert Shove, R.N., "
     "with a Foreword by G. K. Chesterton."),
    ("Copyright", "First published in 1932 by the Catholic Truth Society, London, for the "
     "Catholic Land Associations of England and Wales."),
    ("Copyright", "This edition © 2026. Public domain in the United Kingdom and in "
     "countries applying a life-plus-seventy term. Rights are reserved only for this "
     "edition’s layout, design, and any added material."),
    ("Copyright", "Published by IHS Press in cooperation with the Catholic Land Movement."),
    ("Copyright", "First Edition — Printed in the United States of America"),
]
stories["st_copyright"] = story_wrap(
    "st_copyright", BR.join(para(s, t) for s, t in COPYRIGHT)
)

# publisher's note — IHS-voiced (this edition ships under IHS Press), adapted
# from the pamphlet's NOTE_IHS (rethread.mjs); Michael Thomas's voice already
# carries the Preface. DRAFT for the publisher's final wording.
PUB_NOTE = [
    "For over twenty years, IHS Press has worked to recover the Catholic social tradition — "
    "the distributist and agrarian writings of Belloc, Chesterton, McNabb, and Pesch, who "
    "articulated a vision of Christian economic life when the world had resolved that there "
    "was nothing between socialism and liberal capitalism worth serious consideration.",
    "The Catholic Land Movement drew on that same tradition. Its writers and farmers took "
    "the social encyclicals at their word — establishing training farms, forming "
    "communities, cultivating the land in an age that dismissed such efforts as romantic or "
    "obsolete. They judged every economic arrangement by the Nazareth measure: does this "
    "system make the life of the Holy Family possible?",
    "The voices gathered in this little book — McNabb, Shove, and Chesterton — were "
    "among those thankless crusaders, whose labours went largely unrecognised in their own "
    "time. We are honoured to bring their work before a new generation of readers.",
]
stories["st_colophon"] = story_wrap(
    "st_colophon",
    para("Colophon Rule", "Catholic Land Movement Books & Papers")
    + BR + para("Colophon",
                "First published in 1932 by the Catholic Truth Society, London, for the "
                "Catholic Land Associations of England and Wales.")
    + BR + para("Colophon",
                "Set in EB Garamond with Cabin, and reissued by IHS Press in cooperation "
                "with the Catholic Land Movement.")
    + BR + para("Colophon", "Pro foco non foro."),
)
stories["st_pubnote"] = story_wrap(
    "st_pubnote",
    para("Header2", "Publisher's Note")
    + BR + para("Paragraph Flush", PUB_NOTE[0])
    + "".join(BR + para("Paragraph", p) for p in PUB_NOTE[1:])
    + BR + para("Preface Signature", "— IHS Press"),
)

# master furniture: separate one-frame stories; <?ACE 18?> = auto page number
PGNUM = '<?ACE 18?>'
furniture = {
    "st_head_av": ("Running Head", "THE CATHOLIC LAND MOVEMENT", False),
    "st_head_ar": ("Running Head", "ITS MOTIVES, AIMS, AND METHODS", False),
    "st_folio_av": ("Folio", PGNUM, True),
    "st_folio_ar": ("Folio", PGNUM, True),
    "st_folio_cv": ("Folio", PGNUM, True),
    "st_folio_cr": ("Folio", PGNUM, True),
}
for sid, (style, content, raw) in furniture.items():
    stories[sid] = story_wrap(sid, para(style, content, raw=raw))

# ------------------------------------------------------------------- styles --
def pstyle(name, font, style_name, size, leading, just="CenterAlign", *,
           based="$ID/NormalParagraphStyle", tracking=0, caps=None, indent=0.0,
           space_before=0.0, space_after=0.0, extra_attrs="", extra_props=""):
    attrs = (
        f'Self="ParagraphStyle/{esc(name)}" Name="{esc(name)}" FontStyle="{style_name}" '
        f'PointSize="{size}" Justification="{just}" FirstLineIndent="{indent}" '
        f'SpaceBefore="{space_before}" SpaceAfter="{space_after}" Tracking="{tracking}" '
    )
    if caps:
        attrs += f'Capitalization="{caps}" '
    attrs += extra_attrs
    props = (
        f'<Properties><BasedOn type="object">{based}</BasedOn>'
        f'<AppliedFont type="string">{font}</AppliedFont>'
        f'<Leading type="unit">{leading}</Leading>{extra_props}</Properties>'
    )
    return f"<ParagraphStyle {attrs}>{props}</ParagraphStyle>"


HYPH = ('HyphenateWordsLongerThan="6" HyphenateAfterFirst="3" HyphenateBeforeLast="3" '
        'HyphenateLadderLimit="2" HyphenateLastWord="false" HyphenateCapitalizedWords="false" ')
BODY_ATTRS = HYPH + 'OTFFigureStyle="ProportionalOldStyle" KeepFirstLines="2" KeepLastLines="2" '

STYLES = "".join([
    # required defaults
    '<ParagraphStyle Self="ParagraphStyle/$ID/[No paragraph style]" Name="$ID/[No paragraph style]"/>',
    '<ParagraphStyle Self="ParagraphStyle/$ID/NormalParagraphStyle" Name="$ID/NormalParagraphStyle">'
    '<Properties><AppliedFont type="string">EB Garamond</AppliedFont>'
    '<Leading type="unit">17</Leading></Properties></ParagraphStyle>',
    # the vocabulary John already knows from the July ICMLs, now fully designed
    pstyle("Paragraph", "EB Garamond", "Regular", 12, 17, "LeftJustified",
           indent=15.0, extra_attrs=BODY_ATTRS + 'Hyphenation="true" '),
    pstyle("Paragraph Flush", "EB Garamond", "Regular", 12, 17, "LeftJustified",
           indent=0.0, extra_attrs=BODY_ATTRS + 'Hyphenation="true" '),
    # part title — carries the short centred rule beneath it (clm.css .title-rule:
    # 0.56in wide on a 4.64in measure ⇒ 146.88pt indent each side)
    # Two-layer hierarchy, matched to the pamphlet's own clm.css (NOT Rerum Novarum's,
    # whose part-title was raised to 22pt because 19 sat too close to its 17.5pt
    # section-title). Here the layers are .part-title 19pt and h3.subhead 12.5pt, which
    # separates them clearly — the motive subheads are meant to read as a level below.
    pstyle("Header1", "Cabin", "SemiBold", 19, 25.5, tracking=180, caps="AllCaps",
           space_before=68.0, space_after=17.0,
           extra_attrs='Hyphenation="false" KeepWithNext="1" StartParagraph="NextOddPage" '
                       'RuleBelow="true" RuleBelowLineWeight="1" RuleBelowOffset="11" '
                       'RuleBelowColor="Color/Black" RuleBelowWidth="ColumnWidth" '
                       'RuleBelowLeftIndent="146.88" RuleBelowRightIndent="146.88" '
                       'RuleBelowOverprint="false" '),
    # the 16 motive/aim subheads (h3.subhead .sub-title in clm.css): 12.5pt / .17em.
    # These run ON in the text — only the three parts (Foreword / McNabb / Shove) break
    # the page. A subhead that forced a recto would give the book sixteen part openers
    # and a blank verso behind most of them. Air instead: 25.5 above + 8.5 below keeps
    # the 17pt baseline grid (34 = 2 lines) and hangs the subhead off the text below it.
    pstyle("Header2", "Cabin", "SemiBold", 12.5, 17, tracking=170, caps="AllCaps",
           space_before=25.5, space_after=8.5,
           extra_attrs='Hyphenation="false" KeepWithNext="2" '),
    pstyle("Header3", "EB Garamond", "Italic", 12, 17, space_after=17.0,
           extra_attrs='Hyphenation="false" '),
    # opening paragraph: two-line drop cap, no indent (print ¶1 is unnumbered)
    pstyle("Paragraph First", "EB Garamond", "Regular", 12, 17, "LeftJustified",
           indent=0.0,
           extra_attrs=BODY_ATTRS + 'Hyphenation="true" DropCapCharacters="1" DropCapLines="2" '),
    pstyle("Preface Signature", "EB Garamond", "Italic", 12, 17, "RightAlign",
           extra_attrs='Hyphenation="false" '),
    # scripture set off from the argument — italic, centred on a narrow measure so the
    # verse breaks where sense breaks, with a full blank line of air each side (17pt
    # before + 17pt after = two lines of the grid)
    # Half a line of air each side, not a full one (Charlie, 08-05: "the space here might
    # be just a little bit too big"). Centring and italic already set a verse apart; on the
    # 17pt grid, 8.5 + 8.5 also means two things sitting side by side get exactly one line
    # between them rather than two.
    pstyle("Scripture", "EB Garamond", "Italic", 11.5, 17, "CenterAlign",
           space_before=8.5, space_after=8.5,
           extra_attrs='Hyphenation="false" LeftIndent="47" RightIndent="47" '
                       'KeepAllLinesTogether="true" '),
    # ---- extracts: prose quoted at length. Four positions, one style each. -----------
    # Common spec: 11/15.5 on a 4.04in measure (0.3in indent each side), justified. The
    # size and measure do the separating; no rules, no italic, no extra quotation marks.
    # Air (17pt = one line) goes ABOVE the first paragraph and BELOW the last, never
    # between paragraphs of the same quotation — those are one continuous utterance and
    # carry a first-line indent instead, exactly as the source prints them.
    pstyle("Extract", "EB Garamond", "Regular", 11, 15.5, "LeftJustified",
           indent=0.0, space_before=8.5, space_after=8.5,
           extra_attrs=HYPH + 'Hyphenation="true" LeftIndent="21.6" RightIndent="21.6" '
                              'KeepFirstLines="2" KeepLastLines="2" '),
    pstyle("Extract Open", "EB Garamond", "Regular", 11, 15.5, "LeftJustified",
           indent=0.0, space_before=8.5, space_after=0.0,
           extra_attrs=HYPH + 'Hyphenation="true" LeftIndent="21.6" RightIndent="21.6" '
                              'KeepFirstLines="2" KeepLastLines="2" KeepWithNext="1" '),
    pstyle("Extract Next", "EB Garamond", "Regular", 11, 15.5, "LeftJustified",
           indent=13.0, space_before=0.0, space_after=0.0,
           extra_attrs=HYPH + 'Hyphenation="true" LeftIndent="21.6" RightIndent="21.6" '
                              'KeepFirstLines="2" KeepLastLines="2" '),
    pstyle("Extract Close", "EB Garamond", "Regular", 11, 15.5, "LeftJustified",
           indent=13.0, space_before=0.0, space_after=8.5,
           extra_attrs=HYPH + 'Hyphenation="true" LeftIndent="21.6" RightIndent="21.6" '
                              'KeepFirstLines="2" KeepLastLines="2" '),
    pstyle("Divider", "EB Garamond", "Regular", 10, 17, "CenterAlign", tracking=400,
           space_before=17.0, space_after=17.0,
           extra_attrs='Hyphenation="false" KeepWithNext="1" '),
    pstyle("Colophon", "EB Garamond", "Italic", 11, 17, "CenterAlign",
           space_before=8.5,
           extra_attrs='Hyphenation="false" LeftIndent="40" RightIndent="40" '),
    pstyle("Colophon Rule", "Cabin", "Medium", 8.5, 17, "CenterAlign", tracking=300,
           caps="AllCaps", space_before=17.0, extra_attrs='Hyphenation="false" '),
    # hanging note: marker at the margin, text at 20pt, wraps aligned under text
    pstyle("Footnote > Paragraph", "EB Garamond", "Regular", 9.5, 13,
           "LeftJustified", indent=-20.0,
           extra_attrs=HYPH + 'Hyphenation="true" LeftIndent="20" ',
           extra_props='<TabList type="list"><ListItem type="record">'
                       '<Alignment type="enumeration">LeftAlign</Alignment>'
                       '<AlignmentCharacter type="string">.</AlignmentCharacter>'
                       '<Leader type="string"></Leader>'
                       '<Position type="unit">20</Position></ListItem></TabList>'),
    # page furniture
    pstyle("Running Head", "Cabin", "Medium", 8.5, 8.5, tracking=300, caps="AllCaps",
           extra_attrs='Hyphenation="false" '),
    pstyle("Folio", "Cabin", "Medium", 9, 9, tracking=80,
           extra_attrs='Hyphenation="false" '),
    # front matter
    pstyle("Half Title", "EB Garamond", "Medium", 16.5, 22, tracking=300, caps="AllCaps"),
    pstyle("Title", "EB Garamond", "Medium", 26, 31, tracking=110,
           extra_attrs='Hyphenation="false" '),
    # Charlie, 08-05: subtitle and bylines a little bigger, and the bylines letterspaced
    # less — 240 units of tracking pulled the two names so wide they read as a third
    # display line competing with the title.
    pstyle("Title Sub", "EB Garamond", "Medium Italic", 19, 24, space_before=18.5),
    pstyle("Title Author", "EB Garamond", "SemiBold", 14.5, 20, tracking=120,
           space_before=24.5, extra_attrs='Capitalization="SmallCaps" '),
    pstyle("Title Author Next", "EB Garamond", "SemiBold", 14.5, 20, tracking=120,
           space_before=6.0, extra_attrs='Capitalization="SmallCaps" '),
    pstyle("Title Date", "EB Garamond", "Italic", 12, 17, space_before=8.5),
    pstyle("Imprint Line", "Cabin", "SemiBold", 9.5, 13, tracking=240, caps="AllCaps"),
    pstyle("Copyright", "EB Garamond", "Regular", 10.5, 15, "LeftAlign",
           space_after=11.5, extra_attrs='Hyphenation="false" '),
    pstyle("Copyright Title", "EB Garamond", "Medium", 10.5, 15, "LeftAlign",
           tracking=60, caps="AllCaps", space_after=11.5,
           extra_attrs='Hyphenation="false" '),
])

CHAR_STYLES = "".join([
    '<CharacterStyle Self="CharacterStyle/$ID/[No character style]" Name="$ID/[No character style]"/>',
    '<CharacterStyle Self="CharacterStyle/$ID/NormalCharacterStyle" Name="$ID/NormalCharacterStyle"/>',
    '<CharacterStyle Self="CharacterStyle/Italic" Name="Italic" FontStyle="Italic">'
    '<Properties><BasedOn type="object">$ID/NormalCharacterStyle</BasedOn></Properties></CharacterStyle>',
    '<CharacterStyle Self="CharacterStyle/Bold" Name="Bold" FontStyle="SemiBold">'
    '<Properties><BasedOn type="object">$ID/NormalCharacterStyle</BasedOn></Properties></CharacterStyle>',
    '<CharacterStyle Self="CharacterStyle/Small Caps" Name="Small Caps" Capitalization="SmallCaps">'
    '<Properties><BasedOn type="object">$ID/NormalCharacterStyle</BasedOn></Properties></CharacterStyle>',
    # The footnote reference mark. FootnoteOption's MarkerPositioning=SuperscriptMarker
    # imports correctly (InDesign reports it back as SuperscriptMarker) and yet composes
    # the mark full-size on the baseline — so drive it from a named character style
    # instead, which is what a typesetter would expect to find anyway.
    '<CharacterStyle Self="CharacterStyle/Footnote Reference" Name="Footnote Reference" '
    'Position="Superscript">'
    '<Properties><BasedOn type="object">$ID/NormalCharacterStyle</BasedOn></Properties></CharacterStyle>',
])

styles_xml = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<idPkg:Styles xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
    f'<RootCharacterStyleGroup Self="rcsg">{CHAR_STYLES}</RootCharacterStyleGroup>'
    f'<RootParagraphStyleGroup Self="rpsg">{STYLES}</RootParagraphStyleGroup>'
    '<RootObjectStyleGroup Self="rosg">'
    '<ObjectStyle Self="ObjectStyle/$ID/[None]" Name="$ID/[None]"/>'
    '<ObjectStyle Self="ObjectStyle/$ID/[Normal Text Frame]" Name="$ID/[Normal Text Frame]"/>'
    '<ObjectStyle Self="ObjectStyle/$ID/[Normal Graphics Frame]" Name="$ID/[Normal Graphics Frame]"/>'
    '<ObjectStyle Self="ObjectStyle/$ID/[Normal Grid]" Name="$ID/[Normal Grid]"/>'
    "</RootObjectStyleGroup>"
    '<RootTableStyleGroup Self="rtsg"><TableStyle Self="TableStyle/$ID/[No table style]" Name="$ID/[No table style]"/>'
    '<TableStyle Self="TableStyle/$ID/[Basic Table]" Name="$ID/[Basic Table]"/></RootTableStyleGroup>'
    '<RootCellStyleGroup Self="rcellsg"><CellStyle Self="CellStyle/$ID/[None]" Name="$ID/[None]"/></RootCellStyleGroup>'
    "</idPkg:Styles>"
)

# ------------------------------------------------------------------ masters --
def master_page(self_id, name, side):
    x = -PW if side == "verso" else 0
    return (
        f'<Page Self="{self_id}" Name="{name}" AppliedMaster="n" '
        f'GeometricBounds="0 0 {PH} {PW}" ItemTransform="1 0 0 1 {x} {-PH/2}" '
        'UseMasterGrid="true" OverrideList="" GridStartingPoint="TopOutside" TabOrder="">'
        "<Properties><PageColor type=\"enumeration\">UseMasterColor</PageColor></Properties>"
        f'<MarginPreference ColumnCount="1" ColumnGutter="12" Top="{M_TOP}" Bottom="{M_BOT}" '
        f'Left="{M_IN if side == "recto" else M_OUT}" Right="{M_OUT if side == "recto" else M_IN}"/>'
        "</Page>"
    )


def furniture_frames(master, side):
    x0, x1 = block_x(side)
    out = []
    if master == "A":
        head = "st_head_av" if side == "verso" else "st_head_ar"
        out.append(text_frame(f"tf_head_{master}_{side}", head, x0, HEAD_TOP, x1, HEAD_TOP + 12))
    if master in ("A", "C"):
        folio = {"A": {"verso": "st_folio_av", "recto": "st_folio_ar"},
                 "C": {"verso": "st_folio_cv", "recto": "st_folio_cr"}}[master][side]
        out.append(text_frame(f"tf_folio_{master}_{side}", folio, x0, FOLIO_TOP, x1, FOLIO_TOP + 12))
    return "".join(out)


def master_spread(self_id, prefix, base, furniture_master):
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<idPkg:MasterSpread xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
        f'<MasterSpread Self="{self_id}" Name="{prefix}-{base}" NamePrefix="{prefix}" BaseName="{base}" '
        'ShowMasterItems="true" PageCount="2" ItemTransform="1 0 0 1 0 0">'
        + master_page(f"{self_id}_v", prefix, "verso")
        + master_page(f"{self_id}_r", prefix, "recto")
        + (furniture_frames(furniture_master, "verso") + furniture_frames(furniture_master, "recto")
           if furniture_master else "")
        + "</MasterSpread></idPkg:MasterSpread>"
    )


masters = {
    "MasterSpreads/MasterSpread_mA.xml": master_spread("mA", "A", "Text", "A"),
    "MasterSpreads/MasterSpread_mB.xml": master_spread("mB", "B", "Bare", None),
    "MasterSpreads/MasterSpread_mC.xml": master_spread("mC", "C", "Folio", "C"),
}

# ------------------------------------------------------------------ spreads --
# page plan: [(name-for-humans, master, side, content-spec)]
# content-spec: (kind, ...) — kind in {none, frame, chain}
PLAN = [
    ("i", "mB", "recto", ("frame", "st_halftitle", "sink", 151.2)),
    # copyright sits on the verso FACING the title page, not behind it (Charlie, 08-05)
    ("ii", "mB", "verso", ("frame", "st_copyright", "bottom", 216.0)),
    ("iii", "mB", "recto", ("frame", "st_title", "sink", 55.0)),
    ("iv", "mB", "verso", ("none",)),
    ("v", "mB", "recto", ("frame", "st_pubnote", "sink", 34.0)),
    ("vi", "mB", "verso", ("plate", "div-foreword-nocap.png", 0.74)),  # faces the Foreword
]
for i in range(N_TEXT_PAGES):
    side = "recto" if i % 2 == 0 else "verso"                      # text opens recto
    # A plate page is bare — no running head, no folio (it is a full-page illustration).
    # A part-opening page drops the running head too and keeps only the folio (mC): the
    # part title IS the head, and repeating the book title above it is the mistake every
    # house style forbids (Charlie, 08-05: "No header on the first page here").
    # OPENER_PAGES is measured from the proof, same two-pass reason as COLON_BREAKS.
    master = "mB" if i in PLATES else ("mC" if i == 0 or i in OPENER_PAGES else "mA")
    PLAN.append((f"txt{i}", master, side, ("chain", "st_main", i)))

# Closing colophon: the imprint's own note on the edition, on the recto immediately after
# the text, with the final verso left blank so the reader closes the book on it. Bare
# master — a colophon carries no running head and no folio.
PLAN.append(("colophon", "mB", "recto", ("frame", "st_colophon", "sink", 187.0)))
PLAN.append(("endblank", "mB", "verso", ("none",)))

# A section plate can arrive two ways, and the difference is worth naming because it
# decides whether the page count moves:
#   PLATES      — OVERLAY. The composer left a verso blank ahead of a recto-forced part
#                 opener; the plate rides that existing page. Pagination unaffected.
#   PLATE_PAGES — INSERT. No blank fell there, so a page of its own is added before the
#                 named text index. Everything after it shifts by one, which re-flows the
#                 composition — so an insert always costs a second measure pass.
# Format for both: "<0-based text-page index>:<asset>,..."
for spec in os.environ.get("PLATE_PAGES", "").split(","):
    if not spec:
        continue
    at, asset = spec.split(":")
    where = next(i for i, p in enumerate(PLAN) if p[0] == f"txt{int(at)}")
    # an empty asset inserts a genuinely blank page — which is how a part gets its own
    # facing plate: the insert flips parity so the composer leaves the NEXT verso empty,
    # and PLATES then overlays the illustration onto that verso, facing the opener recto
    PLAN.insert(where, (f"plate@{at}", "mB", "verso",
                        ("plate", asset) if asset else ("none",)))

# sanity: page sides must alternate recto, verso, recto ... (book starts recto).
# Recompute rather than assert — an insert flips the parity of every page after it.
PLAN = [(n, m, "recto" if idx % 2 == 0 else "verso", s)
        for idx, (n, m, _, s) in enumerate(PLAN)]

# TRIM=N env knob: truncate the plan for bisection experiments
import os
_trim = int(os.environ.get("TRIM", "0"))
if _trim:
    PLAN = PLAN[:_trim]

TITLE_IMPRINT_FRAME = None  # imprint line bottom of title page, added with title


def doc_page(self_id, master, side, number_name):
    if os.environ.get("NOMASTER"):
        master = "n"
    x = -PW if side == "verso" else 0
    return (
        f'<Page Self="{self_id}" AppliedMaster="{master}" Name="{number_name}" '
        f'GeometricBounds="0 0 {PH} {PW}" ItemTransform="1 0 0 1 {x} {-PH/2}" '
        'UseMasterGrid="true" MasterPageTransform="1 0 0 1 0 0" OverrideList="" '
        'GridStartingPoint="TopOutside" TabOrder="">'
        "<Properties><PageColor type=\"enumeration\">UseMasterColor</PageColor></Properties>"
        f'<MarginPreference ColumnCount="1" ColumnGutter="12" Top="{M_TOP}" Bottom="{M_BOT}" '
        f'Left="{M_IN if side == "recto" else M_OUT}" Right="{M_OUT if side == "recto" else M_IN}"/>'
        "</Page>"
    )


# build frames for the two threaded chains with correct prev/next ids
chain_frames = {"st_main": []}
for idx, (pname, master, side, spec) in enumerate(PLAN):
    if spec[0] == "chain":
        chain_frames[spec[1]].append(idx)

frame_ids = {}
for story, idxs in chain_frames.items():
    for pos, idx in enumerate(idxs):
        frame_ids[idx] = (
            f"tf_{story}_{pos}",
            frame_ids.get(idxs[pos - 1], ("n",))[0] if pos > 0 else "n",
        )
# second pass for next pointers
next_of = {}
for story, idxs in chain_frames.items():
    for pos, idx in enumerate(idxs):
        next_of[idx] = f"tf_{story}_{pos+1}" if pos + 1 < len(idxs) else "n"


def page_content(idx, side, spec):
    x0, x1 = block_x(side)
    kind = spec[0]
    if kind == "none":
        return ""
    if kind == "plate":
        from PIL import Image as _Img
        src = CLM / "Catholic Land Movement" / "book" / "assets" / spec[1]
        shutil.copy(src, LINKS / spec[1])
        uri = "file:" + str(LINKS / spec[1]).replace(" ", "%20")
        pw_px, ph_px = _Img.open(src).size
        avail_w, avail_h = x1 - x0, BLOCK_BOT - BLOCK_TOP
        # a plate fills the text block by default; spec[2] shrinks it within that block
        # and keeps it centred (Charlie, 08-05: "make this image a little smaller")
        sc = min(avail_w / pw_px, avail_h / ph_px) * (spec[2] if len(spec) > 2 else 1.0)
        w, h = pw_px * sc, ph_px * sc
        return image_frame(f"rec_plate_{idx}", uri, pw_px, ph_px,
                           x0 + (avail_w - w) / 2,
                           BLOCK_TOP + (avail_h - h) / 2, w)
    if kind == "frame":
        story = spec[1]
        if spec[2] == "sink":
            y0 = BLOCK_TOP + spec[3]
            frames = text_frame(f"tf_{story}", story, x0, y0, x1, BLOCK_BOT)
            if story == "st_title":
                lock_w = 158.4                      # 2.2in; asset is 3694x1040
                cx_ = (x0 + x1) / 2
                frames += image_frame(
                    "rec_lockup",
                    "file:" + str(LINKS / "clm-imprint-lockup.png").replace(" ", "%20"),
                    3694, 1040, cx_ - lock_w / 2, BLOCK_BOT - 44.6, lock_w)
                return frames
            if False:
                # IHS Press wordmark above the co-imprint line (ships under IHS)
                logo_w = 82.8                      # 1.15in; lockup is 1104x200 px
                cx = (x0 + x1) / 2
                frames += image_frame("rec_ihs_logo", IHS_LOGO_URI, 1104, 200,
                                      cx - logo_w / 2, BLOCK_BOT - 52, logo_w)
                frames += text_frame("tf_title_imprint", "st_title_imprint",
                                     x0, BLOCK_BOT - 30, x1, BLOCK_BOT)
            return frames
        y0 = BLOCK_BOT - spec[3]                                       # bottom block
        return text_frame(f"tf_{story}", story, x0, y0, x1, BLOCK_BOT)
    fid, prev = frame_ids[idx]
    bottom = BLOCK_BOT - 17.0 * SHORT_PAGES.get(spec[2], 0)     # 17pt = one line of the grid
    out = text_frame(fid, spec[1], x0, BLOCK_TOP, x1, bottom, prev, next_of[idx])
    tp = spec[2]
    if tp in PLATES:
        from PIL import Image as _Img
        name = PLATES[tp]
        src = LINKS / name
        if not src.exists():
            shutil.copy(CLM / "Catholic Land Movement" / "book" / "assets" / name, src)
        pw_px, ph_px = _Img.open(src).size
        aw, ah = x1 - x0, BLOCK_BOT - BLOCK_TOP
        sc = min(aw / pw_px, ah / ph_px)
        w, h = pw_px * sc, ph_px * sc
        out += image_frame(f"rec_plate_t{tp}",
                           "file:" + str(src).replace(" ", "%20"), pw_px, ph_px,
                           x0 + (aw - w) / 2, BLOCK_TOP + (ah - h) / 2, w)
    return out


# group pages into spreads: first page alone (recto), then verso+recto pairs
spread_files = {}
spread_ids = []
i = 0
snum = 0
page_selfs = {}
while i < len(PLAN):
    if i == 0:
        members = [0]
    else:
        members = [i] + ([i + 1] if i + 1 < len(PLAN) else [])
    snum += 1
    sid = f"spr{snum:03d}"
    spread_ids.append(sid)
    pages, items = [], []
    for idx in members:
        pname, master, side, spec = PLAN[idx]
        pg_self = f"pg{idx:03d}"
        page_selfs[idx] = pg_self
        pages.append(doc_page(pg_self, master, side, pname))
        items.append(page_content(idx, side, spec))
    spread_files[f"Spreads/Spread_{sid}.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<idPkg:Spread xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
        f'<Spread Self="{sid}" FlattenerOverride="Default" ShowMasterItems="true" '
        f'PageCount="{len(members)}" BindingLocation="{0 if i == 0 else 1}" AllowPageShuffle="true" '
        'ItemTransform="1 0 0 1 0 0" PageTransitionType="None" '
        'PageTransitionDirection="NotApplicable" PageTransitionDuration="Medium">'
        + "".join(pages) + "".join(items)
        + "</Spread></idPkg:Spread>"
    )
    i = members[-1] + 1

# ---------------------------------------------------------------- resources --
first_text_idx = next((i for i, p in enumerate(PLAN) if p[0].startswith("txt")), len(PLAN))
n_front = first_text_idx

fonts_xml = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<idPkg:Fonts xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
    '<FontFamily Self="ff_ebg" Name="EB Garamond">'
    '<Font Self="f_ebg_r" FontFamily="EB Garamond" Name="EB Garamond Regular" PostScriptName="EBGaramond-Regular" Status="Installed" FontStyleName="Regular" FontType="TrueType" WritingScript="0" FullName="EB Garamond Regular" FullNameNative="EB Garamond Regular" FontStyleNameNative="Regular"/>'
    '<Font Self="f_ebg_m" FontFamily="EB Garamond" Name="EB Garamond Medium" PostScriptName="EBGaramond-Medium" Status="Installed" FontStyleName="Medium" FontType="TrueType" WritingScript="0" FullName="EB Garamond Medium" FullNameNative="EB Garamond Medium" FontStyleNameNative="Medium"/>'
    '<Font Self="f_ebg_sb" FontFamily="EB Garamond" Name="EB Garamond SemiBold" PostScriptName="EBGaramond-SemiBold" Status="Installed" FontStyleName="SemiBold" FontType="TrueType" WritingScript="0" FullName="EB Garamond SemiBold" FullNameNative="EB Garamond SemiBold" FontStyleNameNative="SemiBold"/>'
    '<Font Self="f_ebg_i" FontFamily="EB Garamond" Name="EB Garamond Italic" PostScriptName="EBGaramond-Italic" Status="Installed" FontStyleName="Italic" FontType="TrueType" WritingScript="0" FullName="EB Garamond Italic" FullNameNative="EB Garamond Italic" FontStyleNameNative="Italic"/>'
    '<Font Self="f_ebg_mi" FontFamily="EB Garamond" Name="EB Garamond Medium Italic" PostScriptName="EBGaramond-MediumItalic" Status="Installed" FontStyleName="Medium Italic" FontType="TrueType" WritingScript="0" FullName="EB Garamond Medium Italic" FullNameNative="EB Garamond Medium Italic" FontStyleNameNative="Medium Italic"/>'
    "</FontFamily>"
    '<FontFamily Self="ff_cabin" Name="Cabin">'
    '<Font Self="f_cab_m" FontFamily="Cabin" Name="Cabin Medium" PostScriptName="Cabin-Medium" Status="Installed" FontStyleName="Medium" FontType="TrueType" WritingScript="0" FullName="Cabin Medium" FullNameNative="Cabin Medium" FontStyleNameNative="Medium"/>'
    '<Font Self="f_cab_sb" FontFamily="Cabin" Name="Cabin SemiBold" PostScriptName="Cabin-SemiBold" Status="Installed" FontStyleName="SemiBold" FontType="TrueType" WritingScript="0" FullName="Cabin SemiBold" FullNameNative="Cabin SemiBold" FontStyleNameNative="SemiBold"/>'
    "</FontFamily></idPkg:Fonts>"
)

preferences_xml = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<idPkg:Preferences xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
    # PagesPerDocument MUST stay 1 and StartPageNumber must be absent: InDesign's
    # importer pre-creates that many pages and then mis-merges the spread list
    # (every real page gets exiled to its own spread with a blank partner).
    # Adobe's own IDML export writes PagesPerDocument="1" even for a 6-page doc.
    f'<DocumentPreference PageHeight="{PH:g}" PageWidth="{PW:g}" PagesPerDocument="1" '
    'FacingPages="true" DocumentBleedTopOffset="0" DocumentBleedBottomOffset="0" '
    'DocumentBleedInsideOrLeftOffset="0" DocumentBleedOutsideOrRightOffset="0" '
    'DocumentBleedUniformSize="true" SlugTopOffset="0" SlugBottomOffset="0" '
    'SlugInsideOrLeftOffset="0" SlugRightOrOutsideOffset="0" DocumentSlugUniformSize="false" '
    'PreserveLayoutWhenShuffling="true" AllowPageShuffle="true" OverprintBlack="true" '
    'PageBinding="LeftToRight" ColumnDirection="Horizontal" Intent="PrintIntent" '
    'CreatePrimaryTextFrame="false" SnippetImportUsesOriginalLocation="false"/>'
    '<ViewPreference HorizontalMeasurementUnits="Points" VerticalMeasurementUnits="Points" RulerOrigin="PageOrigin"/>'
    f'<MarginPreference Top="{M_TOP}" Bottom="{M_BOT}" Left="{M_IN}" Right="{M_OUT}" ColumnCount="1" ColumnGutter="12"/>'
    # LANDMINE (found 2026-08-05, the PageNumberStyle trap wearing a different hat):
    # FootnoteNumberingStyle, RestartNumbering, ShowPrefixSuffix and MarkerPositioning
    # are <Properties> CHILDREN, not attributes. Written as attributes they are silently
    # dropped and InDesign falls back to its defaults — of which MarkerPositioning
    # defaults to NormalMarker, so every footnote reference composed as a full-size
    # numeral sitting on the baseline instead of a superscript. Nothing errors; the book
    # just quietly looks wrong. Diffed against InDesign's own IDML export to find it.
    '<FootnoteOption StartAt="1" '
    'FootnoteMarkerStyle="CharacterStyle/Footnote Reference" '
    f'FootnoteTextStyle="ParagraphStyle/Footnote &gt; Paragraph" SeparatorText="&#9;" '
    'NoSplitting="false" EnableStraddling="false" '
    'SpaceBetween="4" Spacer="10" '
    'RuleOn="true" RuleLineWeight="0.5" RuleWidth="40" RuleOffset="6" '
    'ContinuingRuleOn="true" ContinuingRuleLineWeight="0.5" ContinuingRuleWidth="334">'
    '<Properties>'
    '<FootnoteNumberingStyle type="enumeration">Arabic</FootnoteNumberingStyle>'
    '<RestartNumbering type="enumeration">DontRestart</RestartNumbering>'
    '<ShowPrefixSuffix type="enumeration">NoPrefixSuffix</ShowPrefixSuffix>'
    '<MarkerPositioning type="enumeration">SuperscriptMarker</MarkerPositioning>'
    '<RuleType type="object">StrokeStyle/$ID/Solid</RuleType>'
    '<RuleColor type="object">Color/Black</RuleColor>'
    '<ContinuingRuleType type="object">StrokeStyle/$ID/Solid</ContinuingRuleType>'
    '<ContinuingRuleColor type="object">Color/Black</ContinuingRuleColor>'
    '</Properties></FootnoteOption>'
    f'<GridPreference BaselineStart="{M_TOP}" BaselineDivision="17" BaselineShown="false" '
    'BaselineGridRelativeOption="TopOfPageOfBaselineGridRelativeOption"/>'
    "</idPkg:Preferences>"
)

# sections: roman i..(n_front+preface), arabic restart at first text page.
# PageNumberStyle rides in Properties (ground truth from InDesign's own export),
# never as an attribute — the attribute form is silently ignored.
def section(self_id, length, page_start, style):
    return (
        f'<Section Self="{self_id}" Length="{length}" Name="" PageNumberStart="1" '
        f'PageStart="{page_start}" SectionPrefix="" Marker="" IncludeSectionPrefix="false" '
        'ContinueNumbering="false">'
        f'<Properties><PageNumberStyle type="enumeration">{style}</PageNumberStyle></Properties>'
        "</Section>"
    )

if first_text_idx < len(PLAN):
    sections = (
        section("sec_front", first_text_idx, page_selfs[0], "LowerRoman")
        + section("sec_text", len(PLAN) - first_text_idx, page_selfs[first_text_idx], "Arabic")
    )
else:
    sections = section("sec_front", len(PLAN), page_selfs[0], "LowerRoman")

story_list = " ".join(s for s in stories)
designmap = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<?aid style="50" type="document" readerVersion="6.0" featureSet="257" product="8.0(370)" ?>\n'
    '<?aid SnippetType="InDesignDocument"?>\n'
    '<Document xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" '
    f'DOMVersion="8.0" Self="doc_rn" StoryList="{story_list}" Name="rerum-novarum.idml" '
    'ZeroPoint="0 0" ActiveLayer="uLayer" CMYKProfile="$ID/" RGBProfile="$ID/" '
    'SolidColorIntent="UseColorSettings" AfterBlendingIntent="UseColorSettings" '
    'DefaultImageIntent="UseColorSettings" OverprintBlackIntent="UseColorSettings">'
    '<Layer Self="uLayer" Name="Layer 1" Visible="true" Locked="false" IgnoreWrap="false" '
    'ShowGuides="true" LockGuides="false" UI="true" Expendable="true" Printable="true"/>'
    '<idPkg:Graphic src="Resources/Graphic.xml"/>'
    '<idPkg:Fonts src="Resources/Fonts.xml"/>'
    '<idPkg:Styles src="Resources/Styles.xml"/>'
    '<idPkg:Preferences src="Resources/Preferences.xml"/>'
    '<idPkg:Tags src="XML/Tags.xml"/>'
    + "".join(f'<idPkg:MasterSpread src="{p}"/>' for p in masters)
    + "".join(f'<idPkg:Spread src="Spreads/Spread_{s}.xml"/>' for s in spread_ids)
    + sections
    + '<idPkg:BackingStory src="XML/BackingStory.xml"/>'
    + "".join(f'<idPkg:Story src="Stories/Story_{s}.xml"/>' for s in stories)
    + "</Document>"
)

# --------------------------------------------------------------------- pack --
graphic_xml = (SKELETON / "Resources" / "Graphic.xml").read_text()
tags_xml = (SKELETON / "XML" / "Tags.xml").read_text()
backing_xml = (SKELETON / "XML" / "BackingStory.xml").read_text()
container_xml = (SKELETON / "META-INF" / "container.xml").read_text()

files = {
    "designmap.xml": designmap,
    "META-INF/container.xml": container_xml,
    "Resources/Graphic.xml": graphic_xml,
    "Resources/Fonts.xml": fonts_xml,
    "Resources/Styles.xml": styles_xml,
    "Resources/Preferences.xml": preferences_xml,
    "XML/Tags.xml": tags_xml,
    "XML/BackingStory.xml": backing_xml,
}
files.update(masters)
files.update(spread_files)
for sid, content in stories.items():
    files[f"Stories/Story_{sid}.xml"] = content

with zipfile.ZipFile(OUT, "w") as z:
    z.writestr(zipfile.ZipInfo("mimetype"), "application/vnd.adobe.indesign-idml-package",
               compress_type=zipfile.ZIP_STORED)
    for name, content in files.items():
        z.writestr(name, content, compress_type=zipfile.ZIP_DEFLATED)

print(f"wrote {OUT.name}: {len(PLAN)} pages ({first_text_idx} front + {N_TEXT_PAGES} text), "
      f"{len(stories)} stories, {len(spread_files)} spreads, {OUT.stat().st_size//1024}KB")
