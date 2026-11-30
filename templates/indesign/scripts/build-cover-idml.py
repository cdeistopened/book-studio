#!/usr/bin/env python3
"""
build-cover-idml.py — RN cover wrap as a native editable InDesign document.

Translates the CANONICAL Gleaners wrap (design-full-pass-20260802/covers/
rerum-novarum-wrap.html — the Amazon-finalization design, 2026-08-03) into IDML:
trim 12.145 x 9.0in (back 6.0 | spine 0.145 | front 6.0), 0.125in bleed.
Dark-green back panel spanning the spine, gold accents, cream front with the
framed Millet painting, papal insignia, and centered display type.
All Cormorant Garamond; art placed + linked from Links/.
"""
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
CLM = ROOT.parent.parent
ART = CLM / "design-full-pass-20260802" / "covers" / "art"
SKELETON = ROOT / "skeleton"
OUT = ROOT / "rerum-novarum-cover.idml"
LINKS = ROOT / "Links"
LINKS.mkdir(exist_ok=True)

IMAGES = {  # file -> (px_w, px_h)
    "millet-gleaners.jpg": (1280, 958),
    "clm-logo-white.png": (1365, 1365),
    "papal-insignia.png": (1910, 2593),
    "ihs-press-logo-cream.png": (1104, 200),   # generated cream variant, lives in Links/
}
for f in IMAGES:
    if (ART / f).exists():
        shutil.copy(ART / f, LINKS / f)
uri = lambda f: "file:" + str(LINKS / f).replace(" ", "%20")

# ---------------------------------------------------------------- geometry ---
# canvas (incl. bleed) 12.395 x 9.25in; trim 12.145 x 9.0; spine 0.145in
IN = 72.0
TRIM_W, TRIM_H = 12.145 * IN, 9.0 * IN
BLEED = 9.0
HW, HH = TRIM_W / 2, TRIM_H / 2                 # 437.22, 324
SP = 0.145 * IN / 2                             # 5.22 — spine half-width
cx = lambda x_in: x_in * IN - (6.1975 * IN)     # canvas-inches -> page pts (x)
cy = lambda y_in: y_in * IN - (4.625 * IN)      # canvas-inches -> page pts (y)

esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def geom(x0, y0, x1, y1):
    return (
        '<Properties><PathGeometry><GeometryPathType PathOpen="false"><PathPointArray>'
        f'<PathPointType Anchor="{x0:.2f} {y0:.2f}" LeftDirection="{x0:.2f} {y0:.2f}" RightDirection="{x0:.2f} {y0:.2f}"/>'
        f'<PathPointType Anchor="{x0:.2f} {y1:.2f}" LeftDirection="{x0:.2f} {y1:.2f}" RightDirection="{x0:.2f} {y1:.2f}"/>'
        f'<PathPointType Anchor="{x1:.2f} {y1:.2f}" LeftDirection="{x1:.2f} {y1:.2f}" RightDirection="{x1:.2f} {y1:.2f}"/>'
        f'<PathPointType Anchor="{x1:.2f} {y0:.2f}" LeftDirection="{x1:.2f} {y0:.2f}" RightDirection="{x1:.2f} {y0:.2f}"/>'
        "</PathPointArray></GeometryPathType></PathGeometry></Properties>"
    )


def rect(self_id, x0, y0, x1, y1, fill, stroke="Swatch/None", stroke_w=0):
    return (
        f'<Rectangle Self="{self_id}" ContentType="Unassigned" StrokeWeight="{stroke_w}" '
        f'FillColor="{fill}" StrokeColor="{stroke}" '
        'AppliedObjectStyle="ObjectStyle/$ID/[Normal Graphics Frame]" ItemTransform="1 0 0 1 0 0">'
        + geom(x0, y0, x1, y1) + "</Rectangle>"
    )


def image(self_id, fname, x0, y0, x1, y1, fit="cover", pos=(0.5, 0.5)):
    """Placed linked image. fit='cover' fills the frame (object-fit:cover);
    fit='contain' scales to fit inside."""
    pw, ph = IMAGES[fname]
    rw, rh = x1 - x0, y1 - y0
    s = (max if fit == "cover" else min)(rw / pw, rh / ph)
    sw, sh = pw * s, ph * s
    tx = x0 + pos[0] * (rw - sw)
    ty = y0 + pos[1] * (rh - sh)
    fmt = "$ID/JPEG" if fname.endswith(".jpg") else "$ID/Portable Network Graphics (PNG)"
    return (
        f'<Rectangle Self="{self_id}" ContentType="GraphicType" StrokeWeight="0" '
        'FillColor="Swatch/None" StrokeColor="Swatch/None" '
        'AppliedObjectStyle="ObjectStyle/$ID/[Normal Graphics Frame]" ItemTransform="1 0 0 1 0 0">'
        + geom(x0, y0, x1, y1)
        + '<FrameFittingOption AutoFit="false" FittingOnEmptyFrame="FillProportionally" '
        'FittingAlignment="CenterAnchor" LeftCrop="0" TopCrop="0" RightCrop="0" BottomCrop="0"/>'
        + f'<Image Self="{self_id}_img" ItemTransform="{s:.6f} 0 0 {s:.6f} {tx:.3f} {ty:.3f}" '
        'ActualPpi="72 72" ImageRenderingIntent="UseColorSettings">'
        '<Properties><Profile type="string">$ID/Embedded</Profile>'
        f'<GraphicBounds Left="0" Top="0" Right="{pw}" Bottom="{ph}"/></Properties>'
        f'<Link Self="{self_id}_lnk" AssetURL="$ID/" AssetID="$ID/" LinkResourceURI="{uri(fname)}" '
        f'LinkResourceFormat="{fmt}" StoredState="Normal" LinkClassID="35906" LinkClientID="257" '
        'LinkResourceModified="false" LinkObjectModified="false" ShowInUI="true" CanEmbed="true" '
        'CanUnembed="true" CanPackage="true" ImportPolicy="NoAutoImport" ExportPolicy="NoAutoExport"/>'
        "</Image></Rectangle>"
    )


def tframe(self_id, story_id, x0, y0, x1, y1, vjust="TopAlign"):
    return (
        f'<TextFrame Self="{self_id}" ParentStory="{story_id}" PreviousTextFrame="n" NextTextFrame="n" '
        'ContentType="TextType" StrokeWeight="0" FillColor="Swatch/None" StrokeColor="Swatch/None" '
        'AppliedObjectStyle="ObjectStyle/$ID/[Normal Text Frame]" ItemTransform="1 0 0 1 0 0">'
        + geom(x0, y0, x1, y1)
        + f'<TextFramePreference TextColumnCount="1" VerticalJustification="{vjust}" '
        'FirstBaselineOffset="AscentOffset" AutoSizingType="Off"/>'
        "</TextFrame>"
    )


# ------------------------------------------------------------------ stories --
def story(self_id, inner):
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<idPkg:Story xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
        f'<Story Self="{self_id}" TrackChanges="false" StoryTitle="" AppliedTOCStyle="n" AppliedNamedGrid="n">'
        '<StoryPreference OpticalMarginAlignment="false" OpticalMarginSize="12" '
        'FrameType="TextFrameType" StoryOrientation="Horizontal" StoryDirection="LeftToRightDirection"/>'
        f"{inner}</Story></idPkg:Story>"
    )


def para(style, text, runs=None):
    if runs is None:
        runs = [("CharacterStyle/$ID/NormalCharacterStyle", text)]
    body = "".join(
        f'<CharacterStyleRange AppliedCharacterStyle="{cs}"><Content>{esc(t)}</Content></CharacterStyleRange>'
        for cs, t in runs)
    return (f'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/{esc(style)}">'
            f"{body}</ParagraphStyleRange>")


BR = "<Br />"
N = "CharacterStyle/$ID/NormalCharacterStyle"
IT = "CharacterStyle/Italic"

stories = {
    # split at the divider: the rule–star–rule row is drawn as vector art between
    # the two frames (no Cormorant cut carries any ornament glyph)
    "cs_back_top": story("cs_back_top",
        para("Back Header", "WHAT'S OLD IS NEW")
        + BR + para("Back Epigraph", None, runs=[
            (N, "“Pope Leo XIII in his historic Encyclical "),
            (IT, "Rerum Novarum"),
            (N, " addressed the social question in the context of the first great industrial "
                "revolution. In our own day, the Church offers to everyone the treasury of her "
                "social teaching in response to another industrial revolution and to developments "
                "in the field of artificial intelligence…”")])
        + BR + para("Back Attrib", "—Pope Leo XIV, Address to the College of Cardinals, May 2025")),
    "cs_back_bot": story("cs_back_bot",
        para("Back Body", None, runs=[
            (N, "In 1891, Pope Leo XIII watched the medieval world die. Born before photography "
                "existed, he lived to see moving pictures—and workers ground down by machines in "
                "ways that made socialist revolution seem inevitable. His response, "),
            (IT, "Rerum Novarum"),
            (N, " (“Of New Things”), confronted both industrial slavery and Marxist false promises.")])
        + BR + para("Back Pullquote",
            "“A small number of very rich men have been able to lay upon the teeming masses "
            "of the laboring poor a yoke little better than that of slavery itself.”")),
    "cs_back_url": story("cs_back_url", para("Back URL", "CatholicLandMovement.info")),
    "cs_title": story("cs_title",
        para("Cover Title", "RERUM")
        + BR + para("Cover Title", "NOVARUM")
        + BR + para("Cover Subtitle", "On Capital and Labor")),
    "cs_author": story("cs_author", para("Cover Author", "POPE LEO XIII")),
}

# ------------------------------------------------------------------- styles --
def pstyle(name, fstyle, size, leading, color, just="LeftAlign", *,
           tracking=0, space_before=0.0, space_after=0.0, left_indent=0.0, extra=""):
    return (
        f'<ParagraphStyle Self="ParagraphStyle/{esc(name)}" Name="{esc(name)}" '
        f'FontStyle="{fstyle}" PointSize="{size}" Justification="{just}" FirstLineIndent="0" '
        f'SpaceBefore="{space_before}" SpaceAfter="{space_after}" Tracking="{tracking}" '
        f'LeftIndent="{left_indent}" FillColor="{color}" Hyphenation="false" {extra}>'
        "<Properties>"
        '<BasedOn type="object">$ID/NormalParagraphStyle</BasedOn>'
        '<AppliedFont type="string">Cormorant Garamond Light</AppliedFont>'
        f'<Leading type="unit">{leading}</Leading></Properties></ParagraphStyle>'
    )


STYLES = "".join([
    '<ParagraphStyle Self="ParagraphStyle/$ID/[No paragraph style]" Name="$ID/[No paragraph style]"/>',
    '<ParagraphStyle Self="ParagraphStyle/$ID/NormalParagraphStyle" Name="$ID/NormalParagraphStyle"/>',
    # back (values straight from the canonical wrap CSS)
    pstyle("Back Header", "SemiBold", 18.72, 22.8, "Color/Gold", tracking=340),
    pstyle("Back Epigraph", "Italic", 16.56, 24.8, "Color/CreamText", space_before=21.6),
    pstyle("Back Attrib", "Regular", 11.88, 16.0, "Color/AttribTone", space_before=10.8),
    pstyle("Back Divider", "Regular", 9.36, 12, "Color/Gold", "CenterAlign",
           space_before=21.6, space_after=21.6),
    pstyle("Back Body", "Regular", 14.04, 21.8, "Color/BodyCream"),
    pstyle("Back Pullquote", "Italic", 13.68, 20.5, "Color/Gold",
           left_indent=13.0, space_before=15.8),
    pstyle("Back URL", "Regular", 11.16, 14, "Color/BodyCream", tracking=40),
    # front
    pstyle("Cover Title", "Medium", 48.024, 52.8, "Color/InkGreen", "CenterAlign", tracking=140),
    pstyle("Cover Subtitle", "Medium Italic", 22.32, 31.9, "Color/SubTone", "CenterAlign",
           tracking=45, space_before=9.4),
    pstyle("Cover Author", "SemiBold", 19.008, 25.7, "Color/InkGreen", "CenterAlign", tracking=280),
])
CHARS = "".join([
    '<CharacterStyle Self="CharacterStyle/$ID/[No character style]" Name="$ID/[No character style]"/>',
    '<CharacterStyle Self="CharacterStyle/$ID/NormalCharacterStyle" Name="$ID/NormalCharacterStyle"/>',
    '<CharacterStyle Self="CharacterStyle/Italic" Name="Italic" FontStyle="Italic">'
    '<Properties><BasedOn type="object">$ID/NormalCharacterStyle</BasedOn></Properties></CharacterStyle>',
])
styles_xml = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<idPkg:Styles xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
    f'<RootCharacterStyleGroup Self="rcsg">{CHARS}</RootCharacterStyleGroup>'
    f'<RootParagraphStyleGroup Self="rpsg">{STYLES}</RootParagraphStyleGroup>'
    '<RootObjectStyleGroup Self="rosg">'
    '<ObjectStyle Self="ObjectStyle/$ID/[None]" Name="$ID/[None]"/>'
    '<ObjectStyle Self="ObjectStyle/$ID/[Normal Text Frame]" Name="$ID/[Normal Text Frame]"/>'
    '<ObjectStyle Self="ObjectStyle/$ID/[Normal Graphics Frame]" Name="$ID/[Normal Graphics Frame]"/>'
    "</RootObjectStyleGroup>"
    '<RootTableStyleGroup Self="rtsg"><TableStyle Self="TableStyle/$ID/[No table style]" Name="$ID/[No table style]"/></RootTableStyleGroup>'
    '<RootCellStyleGroup Self="rcellsg"><CellStyle Self="CellStyle/$ID/[None]" Name="$ID/[None]"/></RootCellStyleGroup>'
    "</idPkg:Styles>"
)

graphic_xml = (SKELETON / "Resources" / "Graphic.xml").read_text()
PALETTE = {
    "DarkGreen": "28 35 29",     # 1C231D — back panel + spine
    "Cream": "242 236 221",      # F2ECDD — front ground
    "Gold": "196 168 96",        # C4A860
    "CreamText": "245 239 221",  # F5EFDD
    "AttribTone": "201 189 158", # C9BD9E
    "BodyCream": "221 211 184",  # DDD3B8
    "InkGreen": "35 40 31",      # 23281F
    "SubTone": "107 98 80",      # 6B6250
    "RuleTone": "90 87 68",      # 5A5744
    "FrameGold": "160 140 87",   # A08C57
}
extra = "".join(
    f'<Color Self="Color/{n}" Model="Process" Space="RGB" ColorValue="{v}" Name="{n}" '
    'ColorOverride="Normal" AlternateSpace="NoAlternateColor" AlternateColorValue=""/>'
    for n, v in PALETTE.items())
graphic_xml = graphic_xml.replace("</idPkg:Graphic>", extra + "</idPkg:Graphic>")

# ------------------------------------------------------------------- layout --
items = []
# grounds: cream full canvas, dark green over back+spine (canvas x 0 -> 6.27in)
items.append(rect("rec_ground", -HW - BLEED, -HH - BLEED, HW + BLEED, HH + BLEED, "Color/Cream"))
items.append(rect("rec_back_panel", -HW - BLEED, -HH - BLEED, cx(6.27), HH + BLEED, "Color/DarkGreen"))

# back column: canvas x 0.605 -> 5.645in, split at the divider row
bx0, bx1 = cx(0.605), cx(5.645)
DIV_Y = cy(4.0)                                   # divider row center (below the 6-line epigraph)
items.append(tframe("tf_back_top", "cs_back_top", bx0, cy(0.665), bx1, DIV_Y - 14))
items.append(tframe("tf_back_bot", "cs_back_bot", bx0, DIV_Y + 14, bx1, cy(7.6)))


def star6(self_id, cx_pt, cy_pt, R, fill):
    """Six-point star (hexagram) as a single 12-point polygon."""
    import math
    pts = []
    r = R * 0.5
    for k in range(12):
        a = math.radians(k * 30 - 90)
        rad = R if k % 2 == 0 else r
        pts.append((cx_pt + rad * math.cos(a), cy_pt + rad * math.sin(a)))
    path = "".join(
        f'<PathPointType Anchor="{x:.2f} {y:.2f}" LeftDirection="{x:.2f} {y:.2f}" RightDirection="{x:.2f} {y:.2f}"/>'
        for x, y in pts)
    return (
        f'<Polygon Self="{self_id}" ContentType="Unassigned" FillColor="{fill}" '
        'StrokeColor="Swatch/None" StrokeWeight="0" '
        'AppliedObjectStyle="ObjectStyle/$ID/[Normal Graphics Frame]" ItemTransform="1 0 0 1 0 0">'
        '<Properties><PathGeometry><GeometryPathType PathOpen="false"><PathPointArray>'
        + path + "</PathPointArray></GeometryPathType></PathGeometry></Properties></Polygon>"
    )


bcx = (bx0 + bx1) / 2
GAP = 10.1                                        # 0.14in flex gap
items.append(rect("rec_rule_l", bx0, DIV_Y - 0.36, bcx - GAP - 4.7, DIV_Y + 0.36, "Color/RuleTone"))
items.append(rect("rec_rule_r", bcx + GAP + 4.7, DIV_Y - 0.36, bx1, DIV_Y + 0.36, "Color/RuleTone"))
items.append(star6("poly_star", bcx, DIV_Y, 4.7, "Color/Gold"))
# CLM logo + url, bottom-left of back
items.append(image("img_clm_logo", "clm-logo-white.png",
                   bx0, HH - 0.66 * IN - 0.84 * IN, bx0 + 0.84 * IN, HH - 0.66 * IN, fit="contain"))
items.append(tframe("tf_back_url", "cs_back_url", bx0, HH - 0.34 * IN - 16, bx0 + 300, HH - 0.34 * IN))
# IHS Press mark. MUST NOT sit bottom-right of the back panel — that is KDP's barcode
# keep-clear zone (2.0 x 1.2in, inset 0.400in from the right trim and 0.325in from the
# bottom); KDP composites its own barcode plate there and would print straight over the
# logo. Caught by Charlie 2026-08-05: "on the cover of the IHS logo is where the barcode
# should be." Now sits beside the CLM seal at bottom-LEFT, vertically centred on it, and
# ends well clear of the zone's left edge (cx(3.725)).
ihs_h = 0.26 * IN
ihs_w = ihs_h * 1104 / 200
seal_top = HH - 0.66 * IN - 0.84 * IN
seal_bot = HH - 0.66 * IN
ihs_x0 = bx0 + 0.84 * IN + 14                    # 14pt gap right of the CLM seal
ihs_y0 = (seal_top + seal_bot) / 2 - ihs_h / 2   # optically centred on the seal
assert ihs_x0 + ihs_w < cx(3.725), "IHS mark would enter the barcode keep-clear zone"
items.append(image("img_ihs", "ihs-press-logo-cream.png",
                   ihs_x0, ihs_y0, ihs_x0 + ihs_w, ihs_y0 + ihs_h, fit="contain"))

# front: title block (bottom-aligned in canvas band 0.125->3.025in)
fx0, fx1 = cx(6.27), HW
items.append(tframe("tf_title", "cs_title", fx0, -HH, fx1, cy(3.025) - 21.6, vjust="BottomAlign"))
# framed painting: canvas x 6.87 -> 11.67, y 3.025 -> 7.305
px0, py0, px1, py1 = cx(6.87), cy(3.025), cx(11.67), cy(7.305)
items.append(rect("rec_frame", px0, py0, px1, py1, "Color/Cream", stroke="Color/FrameGold", stroke_w=1.4))
inset = 0.087 * IN
items.append(image("img_gleaners", "millet-gleaners.jpg",
                   px0 + inset, py0 + inset, px1 - inset, py1 - inset, fit="cover", pos=(0.5, 0.55)))
# papal insignia, centered: height 0.52in at canvas y 7.465
ins_h = 0.52 * IN
ins_w = ins_h * IMAGES["papal-insignia.png"][0] / IMAGES["papal-insignia.png"][1]
fcx = (fx0 + fx1) / 2
items.append(image("img_insignia", "papal-insignia.png",
                   fcx - ins_w / 2, cy(7.465), fcx + ins_w / 2, cy(7.465) + ins_h, fit="contain"))
items.append(tframe("tf_author", "cs_author", fx0, cy(8.145), fx1, cy(8.145) + 30))

master = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<idPkg:MasterSpread xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
    '<MasterSpread Self="mCover" Name="A-Cover" NamePrefix="A" BaseName="Cover" '
    'ShowMasterItems="true" PageCount="1" ItemTransform="1 0 0 1 0 0">'
    f'<Page Self="mCoverPage" Name="A" AppliedMaster="n" GeometricBounds="0 0 {TRIM_H} {TRIM_W}" '
    f'ItemTransform="1 0 0 1 {-HW} {-HH}" UseMasterGrid="true" OverrideList="" '
    'GridStartingPoint="TopOutside" TabOrder="">'
    '<Properties><PageColor type="enumeration">UseMasterColor</PageColor></Properties></Page>'
    "</MasterSpread></idPkg:MasterSpread>"
)
spread = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<idPkg:Spread xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
    '<Spread Self="sprCover" FlattenerOverride="Default" ShowMasterItems="true" PageCount="1" '
    'BindingLocation="0" AllowPageShuffle="true" ItemTransform="1 0 0 1 0 0" '
    'PageTransitionType="None" PageTransitionDirection="NotApplicable" PageTransitionDuration="Medium">'
    f'<Page Self="pgCover" AppliedMaster="mCover" Name="1" GeometricBounds="0 0 {TRIM_H} {TRIM_W}" '
    f'ItemTransform="1 0 0 1 {-HW} {-HH}" UseMasterGrid="true" MasterPageTransform="1 0 0 1 0 0" '
    'OverrideList="" GridStartingPoint="TopOutside" TabOrder="">'
    '<Properties><PageColor type="enumeration">UseMasterColor</PageColor></Properties>'
    '<MarginPreference ColumnCount="1" ColumnGutter="12" Top="0" Bottom="0" Left="0" Right="0"/>'
    "</Page>" + "".join(items) + "</Spread></idPkg:Spread>"
)

CG = "Cormorant Garamond Light"
fonts_xml = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<idPkg:Fonts xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
    f'<FontFamily Self="ff_cg" Name="{CG}">'
    + "".join(
        f'<Font Self="f_cg_{i}" FontFamily="{CG}" Name="{CG} {s}" '
        f'PostScriptName="CormorantGaramondLight-{s.replace(" ", "")}" Status="Installed" '
        f'FontStyleName="{s}" FontType="TrueType" WritingScript="0" FullName="{CG} {s}" '
        f'FullNameNative="{CG} {s}" FontStyleNameNative="{s}"/>'
        for i, s in enumerate(["Regular", "Medium", "SemiBold", "Bold", "Italic", "Medium Italic"]))
    + "</FontFamily></idPkg:Fonts>"
)

preferences_xml = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<idPkg:Preferences xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="8.0">'
    f'<DocumentPreference PageHeight="{TRIM_H:g}" PageWidth="{TRIM_W:g}" PagesPerDocument="1" '
    f'FacingPages="false" DocumentBleedTopOffset="{BLEED}" DocumentBleedBottomOffset="{BLEED}" '
    f'DocumentBleedInsideOrLeftOffset="{BLEED}" DocumentBleedOutsideOrRightOffset="{BLEED}" '
    'DocumentBleedUniformSize="true" SlugTopOffset="0" SlugBottomOffset="0" '
    'SlugInsideOrLeftOffset="0" SlugRightOrOutsideOffset="0" DocumentSlugUniformSize="false" '
    'PreserveLayoutWhenShuffling="true" AllowPageShuffle="true" OverprintBlack="true" '
    'PageBinding="LeftToRight" ColumnDirection="Horizontal" Intent="PrintIntent" '
    'CreatePrimaryTextFrame="false" SnippetImportUsesOriginalLocation="false"/>'
    '<ViewPreference HorizontalMeasurementUnits="Points" VerticalMeasurementUnits="Points" RulerOrigin="PageOrigin"/>'
    '<MarginPreference Top="0" Bottom="0" Left="0" Right="0" ColumnCount="1" ColumnGutter="12"/>'
    "</idPkg:Preferences>"
)

story_list = " ".join(stories)
designmap = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<?aid style="50" type="document" readerVersion="6.0" featureSet="257" product="8.0(370)" ?>\n'
    '<?aid SnippetType="InDesignDocument"?>\n'
    '<Document xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" '
    f'DOMVersion="8.0" Self="doc_rn_cover" StoryList="{story_list}" Name="rerum-novarum-cover.idml" '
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
    '<idPkg:MasterSpread src="MasterSpreads/MasterSpread_mCover.xml"/>'
    '<idPkg:Spread src="Spreads/Spread_sprCover.xml"/>'
    '<idPkg:BackingStory src="XML/BackingStory.xml"/>'
    + "".join(f'<idPkg:Story src="Stories/Story_{s}.xml"/>' for s in stories)
    + "</Document>"
)

files = {
    "designmap.xml": designmap,
    "META-INF/container.xml": (SKELETON / "META-INF" / "container.xml").read_text(),
    "Resources/Graphic.xml": graphic_xml,
    "Resources/Fonts.xml": fonts_xml,
    "Resources/Styles.xml": styles_xml,
    "Resources/Preferences.xml": preferences_xml,
    "XML/Tags.xml": (SKELETON / "XML" / "Tags.xml").read_text(),
    "XML/BackingStory.xml": (SKELETON / "XML" / "BackingStory.xml").read_text(),
    "MasterSpreads/MasterSpread_mCover.xml": master,
    "Spreads/Spread_sprCover.xml": spread,
}
for sid, content in stories.items():
    files[f"Stories/Story_{sid}.xml"] = content

with zipfile.ZipFile(OUT, "w") as z:
    z.writestr(zipfile.ZipInfo("mimetype"), "application/vnd.adobe.indesign-idml-package",
               compress_type=zipfile.ZIP_STORED)
    for name, content in files.items():
        z.writestr(name, content, compress_type=zipfile.ZIP_DEFLATED)
print(f"wrote {OUT.name}: Gleaners wrap, trim {TRIM_W/IN:.3f}x{TRIM_H/IN:.1f}in, "
      f"spine 0.145in, {len(stories)} stories, {OUT.stat().st_size//1024}KB")
