#!/usr/bin/env python3
"""
build-idml.py — generate rerum-novarum.idml from scratch: no InDesign required.

The document InDesign opens must carry proper conventions, not a facsimile:
  - 6x9in facing pages, mirrored margins (0.78in gutter / 0.58in outer)
  - three parent pages: A-Text (running heads + folios), B-Bare, C-Folio
  - ONE threaded story for the encyclical across all text pages; a second
    threaded chain for the preface; static front-matter pages
  - named paragraph/character styles carrying the clm.css design system
  - 41 live InDesign footnotes, reused verbatim from the July pandoc ICML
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
ICML_DIR = Path(os.environ.get("ICML_DIR", str(ROOT / "icml" / "rerum-novarum")))
SKELETON = ROOT / "skeleton"
OUT = ROOT / "rerum-novarum.idml"

# linked art ships in a Links/ folder beside the .idml (standard InDesign handoff);
# the recipient relinks in one click on their end
LINKS = ROOT / "Links"
LINKS.mkdir(exist_ok=True)
import shutil
_logo_src = CLM / "Rerum Novarum" / "book" / "assets" / "ihs-press-logo.png"
if _logo_src.exists():
    shutil.copy(_logo_src, LINKS / "ihs-press-logo.png")
IHS_LOGO_URI = "file:" + str(LINKS / "ihs-press-logo.png").replace(" ", "%20")

# ---------------------------------------------------------------- geometry ---
PW, PH = 432.0, 648.0                          # 6 x 9 in, points
M_TOP, M_BOT = 50.4, 54.72                     # 0.70 / 0.76 in
M_IN, M_OUT = 56.16, 41.76                     # 0.78 gutter / 0.58 outer
BLOCK_W = PW - M_IN - M_OUT                    # 334.08 = 4.64in
BLOCK_TOP = -PH / 2 + M_TOP                    # spread coords: y in [-324, 324]
BLOCK_BOT = PH / 2 - M_BOT
HEAD_TOP = -PH / 2 + 24.4                      # running-head frame top (clm.css)
FOLIO_TOP = PH / 2 - 44.0                      # folio frame top; baseline ~0.42in up

import os
N_CONTENTS_PAGES = int(os.environ.get("CONTENTS_PAGES", "6"))   # threaded, trimmed after measuring
N_PREFACE_PAGES = int(os.environ.get("PREFACE_PAGES", "8"))     # threaded, trimmed after measuring
N_TEXT_PAGES = int(os.environ.get("TEXT_PAGES", "62"))          # threaded, trimmed after measuring
RN_BOOK = CLM / "Rerum Novarum" / "book"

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


main_inner = icml_story_inner(ICML_DIR / "rerum-novarum.icml")
preface_inner = icml_story_inner(ICML_DIR / "preface-michael-thomas.icml")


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


# --- text opener, rebuilt to match the PUBLISHED edition (Charlie, 2026-08-05) --------
# The pandoc ICML opens the encyclical with FOUR blocks: "RERUM NOVARUM" (Header1),
# "Encyclical of Pope Leo XIII on Capital and Labor" (Header3), the address, then
# "Rights and Duties of Capital and Labor" (Header2). The published PDF opens with the
# part title ALONE, a short centred rule, then the address, then the drop-cap text —
# the book title is not repeated on page 1 (it is already the running head + title page).
# So: drop the first two blocks, promote the part title to Header1, and put it ABOVE the
# address.
def rebuild_text_opener(inner):
    m = re.search(r'<ParagraphStyleRange(?:(?!</ParagraphStyleRange>).)*?'
                  r'1\. That the spirit of revolutionary', inner, re.S)
    if not m:
        raise SystemExit("text-opener anchor not found")
    head, tail = inner[:m.start()], inner[m.start():]

    def grab(fragment):
        mm = re.search(r'<ParagraphStyleRange\b((?:(?!</ParagraphStyleRange>).)*?'
                       + re.escape(fragment) + r'(?:(?!</ParagraphStyleRange>).)*?)</ParagraphStyleRange>',
                       head, re.S)
        return mm.group(0) if mm else None

    title = grab("Rights and Duties of Capital and Labor")
    addr = grab("To Our Venerable Brethren")
    if not (title and addr):
        raise SystemExit("opener blocks not found (title/address)")
    title = title.replace('ParagraphStyle/Header2', 'ParagraphStyle/Header1', 1)
    addr = addr.replace('ParagraphStyle/Paragraph"', 'ParagraphStyle/Encyclical Address"', 1)
    return title + BR + addr + BR + tail


main_inner = superscript_markers(main_inner)
main_inner = rebuild_text_opener(main_inner)
main_inner = opener_drop_cap(main_inner, "That the spirit of revolutionary", strip_prefix="1. ")

# strip the vestigial "Notes" section header (the notes live as footnotes now)
main_inner = re.sub(
    r'<Br />\s*<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Header\d">\s*'
    r'<CharacterStyleRange[^>]*>\s*<Content>Notes</Content>\s*</CharacterStyleRange>\s*'
    r"</ParagraphStyleRange>\s*$", "", main_inner)

# papal close + signature, per clm.css .encyclical-close / .encyclical-signature
# ("Given at St. Peter" — the ICML uses a no-break space, so anchor before it)
main_inner = re.sub(
    r'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Paragraph">'
    r'(?=(?:(?!</ParagraphStyleRange>).)*Given at St\.)',
    '<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Encyclical Close">',
    main_inner, count=1, flags=re.S)
main_inner = re.sub(
    r'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Paragraph">'
    r'(?=(?:(?!</ParagraphStyleRange>).)*<Content>LEO XIII)',
    '<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Encyclical Signature">',
    main_inner, count=1, flags=re.S)
preface_inner = opener_drop_cap(preface_inner, "Am I alone in dreaming")

# preface: Header1 'Preface' sits at section-title scale, not part-title scale
preface_inner = preface_inner.replace(
    'AppliedParagraphStyle="ParagraphStyle/Header1"',
    'AppliedParagraphStyle="ParagraphStyle/Header2"')
# preface signature block: right-aligned italic, welded to the design
for sig_text in ("Michael Thomas of Sharon", "May 15, 2025",
                 "134th Anniversary of Rerum Novarum", "CatholicLandMovement.info"):
    preface_inner = re.sub(
        r'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Paragraph">'
        r'(?=((?!</ParagraphStyleRange>).)*?' + re.escape(esc(sig_text)) + r')',
        '<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/Preface Signature">',
        preface_inner, count=1, flags=re.S)

# the signature's four lines arrive as one paragraph with space-only ranges
# where the line breaks were — turn each spacer back into a break
_sig_at = preface_inner.find("ParagraphStyle/Preface Signature")
if _sig_at != -1:
    _sig_end = preface_inner.find("</ParagraphStyleRange>", _sig_at)
    _sig = preface_inner[_sig_at:_sig_end]
    _sig = re.sub(r"<CharacterStyleRange[^>]*>\s*<Content> </Content>\s*</CharacterStyleRange>",
                  "<Br />", _sig)
    preface_inner = preface_inner[:_sig_at] + _sig + preface_inner[_sig_end:]

# analytical contents: 65 entries lifted from the CSS edition's front matter
import html as _html
_front_html = (RN_BOOK / "flow-front.html").read_text()
contents_items = []
for m in re.finditer(r'<p class="cn-item">(.*?)</p>', _front_html, re.S):
    t = re.sub(r"<[^>]+>", " ", m.group(1))
    t = re.sub(r"\s+", " ", _html.unescape(t)).strip()
    t = re.sub(r"^(\d+) · ", r"\1 ·\t", t)
    contents_items.append(t)
assert len(contents_items) >= 60, f"contents extraction thin: {len(contents_items)}"

stories = {}
stories["st_main"] = story_wrap("st_main", main_inner)
stories["st_preface"] = story_wrap("st_preface", preface_inner)

stories["st_halftitle"] = story_wrap(
    "st_halftitle",
    # 2.10in sink is carried by the frame position, not blank lines
    para("Half Title", "RERUM NOVARUM"),
)
stories["st_title"] = story_wrap(
    "st_title",
    para("Title", "RERUM NOVARUM")
    + BR + para("Title Sub", "On Capital and Labor")
    + BR + para("Title Author", "Encyclical of Pope Leo XIII")
    + BR + para("Title Date", "May 15, 1891"),
)
stories["st_title_imprint"] = story_wrap(
    "st_title_imprint", para("Imprint Line", "CATHOLIC LAND MOVEMENT")
)
COPYRIGHT = [
    ("Copyright Title", "RERUM NOVARUM"),
    ("Copyright", "Encyclical of Pope Leo XIII Originally issued May 15, 1891 Public Domain"),
    ("Copyright", "This edition © 2026"),
    ("Copyright", "This edition includes modernized formatting and typesetting. "
     "The text of RERUM NOVARUM is in the public domain. No copyright is claimed on the "
     "original work. Rights are reserved only for this edition’s layout, design, and "
     "any added material."),
    ("Copyright", "This edition is published in cooperation with the Catholic Land "
     "Movement—CatholicLandMovement.info."),
    ("Copyright", "First Edition Printed in the United States of America"),
]
stories["st_copyright"] = story_wrap(
    "st_copyright", BR.join(para(s, t) for s, t in COPYRIGHT)
)

# publisher's note — IHS-voiced (this edition ships under IHS Press), adapted
# from the pamphlet's NOTE_IHS (rethread.mjs); Michael Thomas's voice already
# carries the Preface. DRAFT for the publisher's final wording.
PUB_NOTE = [
    "For over twenty years, IHS Press has worked to recover the Catholic social "
    "tradition — the distributist and agrarian writings of Belloc, Chesterton, "
    "McNabb, and Pesch, who articulated a vision of Christian economic life when "
    "the world had resolved that there was nothing between socialism and liberal "
    "capitalism worth serious consideration.",
    "That tradition begins here. Rerum Novarum is the letter from which the whole "
    "line of Catholic social teaching descends, and the charter the Catholic Land "
    "Movement's writers and farmers took at its word — judging every economic "
    "arrangement by whether it makes the life of the Holy Family possible.",
    "We are honoured to bring Leo XIII's letter before a new generation of "
    "readers, in cooperation with the Catholic Land Movement.",
]
stories["st_pubnote"] = story_wrap(
    "st_pubnote",
    para("Header2", "Publisher's Note")
    + BR + para("Paragraph Flush", PUB_NOTE[0])
    + "".join(BR + para("Paragraph", p) for p in PUB_NOTE[1:])
    + BR + para("Preface Signature", "— IHS Press"),
)

stories["st_contents"] = story_wrap(
    "st_contents",
    para("Header2", "Contents")
    + "".join(BR + para("Contents Item", t) for t in contents_items),
)

# master furniture: separate one-frame stories; <?ACE 18?> = auto page number
PGNUM = '<?ACE 18?>'
furniture = {
    "st_head_av": ("Running Head", "RERUM NOVARUM", False),
    "st_head_ar": ("Running Head", "ON CAPITAL AND LABOR", False),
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
    pstyle("Header1", "Cabin", "SemiBold", 22, 25.5, tracking=180, caps="AllCaps",
           space_before=25.5, space_after=17.0,
           extra_attrs='Hyphenation="false" KeepWithNext="1" '
                       'RuleBelow="true" RuleBelowLineWeight="1" RuleBelowOffset="11" '
                       'RuleBelowColor="Color/Black" RuleBelowWidth="ColumnWidth" '
                       'RuleBelowLeftIndent="146.88" RuleBelowRightIndent="146.88" '
                       'RuleBelowOverprint="false" '),
    # formal superscription — centred italic on a narrower measure (clm.css
    # .encyclical-address: max-width 3.60in of the 4.64in block ⇒ 37.4pt each side)
    pstyle("Encyclical Address", "EB Garamond", "Italic", 12, 17,
           space_after=34.0, extra_attrs='Hyphenation="false" LeftIndent="37.4" '
                                         'RightIndent="37.4" '),
    pstyle("Header2", "Cabin", "SemiBold", 17.5, 17, tracking=240, caps="AllCaps",
           space_before=17.0, space_after=17.0,
           extra_attrs='Hyphenation="false" KeepWithNext="1" '),
    pstyle("Header3", "EB Garamond", "Italic", 12, 17, space_after=17.0,
           extra_attrs='Hyphenation="false" '),
    # opening paragraph: two-line drop cap, no indent (print ¶1 is unnumbered)
    pstyle("Paragraph First", "EB Garamond", "Regular", 12, 17, "LeftJustified",
           indent=0.0,
           extra_attrs=BODY_ATTRS + 'Hyphenation="true" DropCapCharacters="1" DropCapLines="2" '),
    # analytical contents entry: hanging "N ·" column, body scale on the 17pt grid
    pstyle("Contents Item", "EB Garamond", "Regular", 12, 17, "LeftAlign",
           indent=-25.0, space_after=8.5,
           extra_attrs='Hyphenation="false" LeftIndent="25" KeepAllLinesTogether="true" '
                       'OTFFigureStyle="ProportionalOldStyle" ',
           extra_props='<TabList type="list"><ListItem type="record">'
                       '<Alignment type="enumeration">LeftAlign</Alignment>'
                       '<AlignmentCharacter type="string">.</AlignmentCharacter>'
                       '<Leader type="string"></Leader>'
                       '<Position type="unit">25</Position></ListItem></TabList>'),
    pstyle("Preface Signature", "EB Garamond", "Italic", 12, 17, "RightAlign",
           extra_attrs='Hyphenation="false" '),
    pstyle("Encyclical Close", "EB Garamond", "Italic", 12, 19,
           space_before=40.0, extra_attrs='Hyphenation="false" '),
    pstyle("Encyclical Signature", "EB Garamond", "Medium", 13, 19, tracking=300,
           space_before=28.0, extra_attrs='Hyphenation="false" '),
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
    pstyle("Title", "EB Garamond", "Medium", 34, 39.4, tracking=160,
           extra_attrs='Hyphenation="false" '),
    pstyle("Title Sub", "EB Garamond", "Medium Italic", 17.5, 22, space_before=18.5),
    pstyle("Title Author", "EB Garamond", "SemiBold", 13, 19, tracking=240,
           space_before=24.5, extra_attrs='Capitalization="SmallCaps" '),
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
    ("i", "mB", "recto", ("frame", "st_halftitle", "sink", 151.2)),   # 2.10in sink
    ("ii", "mB", "verso", ("none",)),
    ("iii", "mB", "recto", ("frame", "st_title", "sink", 69.1)),      # 0.96in sink
    ("iv", "mB", "verso", ("frame", "st_copyright", "bottom", 216.0)),
    ("v", "mB", "recto", ("frame", "st_pubnote", "sink", 34.0)),
    ("vi", "mB", "verso", ("none",)),
]
# PREFACE BEFORE CONTENTS (Charlie's call, 2026-08-05). Chicago's contents-before-
# foreword rule assumes a chapter list used for navigation; this "contents" is an
# ANALYTICAL contents — a 65-entry synopsis of the encyclical's own numbered paragraphs,
# i.e. apparatus for the text, most useful immediately before it. The preface is the
# reader's on-ramp and shouldn't sit behind a five-page list. To revert, swap these
# two loops back.
for i in range(N_PREFACE_PAGES):
    side = "recto" if i % 2 == 0 else "verso"                          # preface opens recto
    PLAN.append((f"pref{i}", "mC", side, ("chain", "st_preface", i)))
if N_PREFACE_PAGES % 2:                                                # keep contents on a recto
    PLAN.append((f"pref_pad", "mB", "verso", ("none",)))
for i in range(N_CONTENTS_PAGES):
    side = "recto" if i % 2 == 0 else "verso"                          # contents opens recto
    PLAN.append((f"cont{i}", "mC", side, ("chain", "st_contents", i)))
if N_CONTENTS_PAGES % 2:                                               # keep the text on a recto
    PLAN.append((f"cont_pad", "mB", "verso", ("none",)))
for i in range(N_TEXT_PAGES):
    side = "recto" if i % 2 == 0 else "verso"                          # p1 is a recto
    master = "mC" if i == 0 else "mA"                                  # opener: folio only
    PLAN.append((f"txt{i}", master, side, ("chain", "st_main", i)))

# sanity: page sides must alternate recto, verso, recto ... (book starts recto)
for idx, (_, _, side, _) in enumerate(PLAN):
    want = "recto" if idx % 2 == 0 else "verso"
    assert side == want, f"page {idx} side {side} != {want}"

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
chain_frames = {"st_contents": [], "st_preface": [], "st_main": []}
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
    if kind == "frame":
        story = spec[1]
        if spec[2] == "sink":
            y0 = BLOCK_TOP + spec[3]
            frames = text_frame(f"tf_{story}", story, x0, y0, x1, BLOCK_BOT)
            if story == "st_title":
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
    return text_frame(fid, spec[1], x0, BLOCK_TOP, x1, BLOCK_BOT, prev, next_of[idx])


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
