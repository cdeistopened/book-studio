#!/usr/bin/env python3
"""series_cover_builder.py — Deterministic KDP Paperback Series Cover Engine (v2).

Builds museum-grade, zero-drift KDP full-wrap PDFs + 300-DPI PNGs + guide proofs
+ 200×320 Amazon storefront thumbnails + DOM/QA verification specs from a JSON
manifest.

Supported Front Cover Archetypes (`front_layout`):
  - "framed-plate" (default): Fine-press gallery plate (quarter-cloth with brass
    fillet, cream rubricated woodcut, or deep forest cloth) with monumental 2-line
    display title, concise italic subtitle, and clean author lockup (zero front
    metadata clutter by default).
  - "full-bleed": Literary full-bleed oil/poster canvas across the front board +
    outer bleeds (in the tradition of NYRB / Fitzcarraldo / CLM's *Cruise of the
    Nona*), paired with a deep cloth spine + back cover, atmospheric top/bottom
    tonal scrims, monumental display typography, gold rule, and anchored author.

Back Cover Architecture (High-Visibility Full-Canvas v2):
  - 18pt Cormorant Garamond display headline (high-contrast gold or vermilion)
  - Luminous lead quote (12.6pt italic, >13:1 WCAG contrast)
  - Crisp summary prose (11.5pt high-contrast body)
  - Vertical accent-bar pull-quote (2pt brass/vermilion rule + bright italic text)
  - Optional structured "INCLUDED IN THIS EDITION" contents showcase (`back_contents`)
    that absorbs bibliographical detail cleanly off the front cover
  - Bottom-left imprint seal balanced beside the blank 2.0" × 1.2" KDP barcode zone.

Usage:
  python3 series_cover_builder.py manifest.json --outdir ./out [--only slug]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pikepdf
from PIL import Image

STOCK_THICKNESS_IN = {
    "cream": 0.0025,
    "white": 0.002252,
    "color": 0.002347,
}

SERIES_PROFILES = {
    "5.5x8.5": {
        "trim_w": 5.5,
        "trim_h": 8.5,
        "bleed": 0.125,
        "series_top": 0.42,
        "plate_top": 2.58,
        "plate_bottom": 6.82,
        "plate_w": 4.28,
        "plate_gap": 0.22,
        "author_top": 7.12,
        "imprint_bottom": 0.40,
        "back_pad_top": 0.54,
        "back_pad_side": 0.46,
        "barcode": {"w_in": 2.0, "h_in": 1.2, "inset_right_in": 0.40, "inset_bottom_in": 0.325},
    },
    "6x9": {
        "trim_w": 6.0,
        "trim_h": 9.0,
        "bleed": 0.125,
        "series_top": 0.46,
        "plate_top": 2.76,
        "plate_bottom": 7.30,
        "plate_w": 4.84,
        "plate_gap": 0.26,
        "author_top": 7.60,
        "imprint_bottom": 0.42,
        "back_pad_top": 0.56,
        "back_pad_side": 0.48,
        "barcode": {"w_in": 2.0, "h_in": 1.2, "inset_right_in": 0.40, "inset_bottom_in": 0.325},
    },
}

SCHEMES = {
    "quarter-cloth": {
        "mode": "quarter-cloth",
        "hinge_overhang_in": 0.18,
        "front_bg": "#F3EDE0",
        "spine_bg": "#182019",
        "back_bg": "#182019",
        "fillet_color": "#B69B5C",
        "front_kicker": "#6B5E42",
        "front_title": "#161C17",
        "front_sub": "#4A4233",
        "front_author": "#161C17",
        "front_cred": "#524938",
        "front_imprint": "#6B5E42",
        "frame_border": "#A68E52",
        "frame_mat": "#F3EDE0",
        "vignette": True,
        "arch_border": False,
        "spine_ink": "#FAF6EB",
        "spine_accent": "#DEC278",
        "back_head": "#DEC278",
        "back_quote": "#FAF6EB",
        "back_attrib": "#DDD3B8",
        "back_rule": "#6E674F",
        "back_body": "#F3EDE0",
        "back_pull_bar": "#DEC278",
        "back_pull_ink": "#FAF6EB",
        "back_box_bg": "rgba(250,246,235,0.055)",
        "back_box_border": "rgba(222,194,120,0.38)",
        "back_imprint": "#FAF6EB",
        "back_logo": "clm-logo-white.png",
    },
    "full-bleed-dark": {
        "mode": "full-bleed",
        "hinge_overhang_in": 0.0,
        "front_bg": "#161A17",
        "spine_bg": "#161A17",
        "back_bg": "#161A17",
        "fillet_color": "#D4B66A",
        "front_kicker": "#DEC278",
        "front_title": "#FAF6EB",
        "front_sub": "#EFE6CE",
        "front_author": "#FAF6EB",
        "front_cred": "#E2D8BE",
        "front_imprint": "#DEC278",
        "frame_border": "#D4B66A",
        "frame_mat": "#161A17",
        "vignette": False,
        "arch_border": False,
        "spine_ink": "#FAF6EB",
        "spine_accent": "#DEC278",
        "back_head": "#DEC278",
        "back_quote": "#FAF6EB",
        "back_attrib": "#DDD3B8",
        "back_rule": "#6E674F",
        "back_body": "#F3EDE0",
        "back_pull_bar": "#DEC278",
        "back_pull_ink": "#FAF6EB",
        "back_box_bg": "rgba(250,246,235,0.055)",
        "back_box_border": "rgba(222,194,120,0.38)",
        "back_imprint": "#FAF6EB",
        "back_logo": "clm-logo-white.png",
    },
    "cream-woodcut": {
        "mode": "continuous",
        "hinge_overhang_in": 0.0,
        "front_bg": "#F4EFE2",
        "spine_bg": "#F4EFE2",
        "back_bg": "#F4EFE2",
        "fillet_color": "#8E2F20",
        "front_kicker": "#8E2F20",
        "front_title": "#141815",
        "front_sub": "#8E2F20",
        "front_author": "#141815",
        "front_cred": "#4A4336",
        "front_imprint": "#8E2F20",
        "frame_border": "#141815",
        "frame_mat": "#FFFFFF",
        "vignette": False,
        "arch_border": True,
        "arch_outer": "#141815",
        "arch_inner": "#8E2F20",
        "spine_ink": "#141815",
        "spine_accent": "#8E2F20",
        "back_head": "#8E2F20",
        "back_quote": "#141815",
        "back_attrib": "#4A4235",
        "back_rule": "#B5A587",
        "back_body": "#1C211D",
        "back_pull_bar": "#8E2F20",
        "back_pull_ink": "#141815",
        "back_box_bg": "rgba(20,24,21,0.035)",
        "back_box_border": "rgba(142,47,32,0.42)",
        "back_imprint": "#141815",
        "back_logo": "clm-logo-ink.png",
    },
    "forest-monumental": {
        "mode": "continuous",
        "hinge_overhang_in": 0.0,
        "front_bg": "#182019",
        "spine_bg": "#182019",
        "back_bg": "#182019",
        "fillet_color": "#DEC278",
        "front_kicker": "#DEC278",
        "front_title": "#FAF6EB",
        "front_sub": "#DEC278",
        "front_author": "#FAF6EB",
        "front_cred": "#DDD3B8",
        "front_imprint": "#DEC278",
        "frame_border": "#C8AC64",
        "frame_mat": "#182019",
        "vignette": True,
        "arch_border": True,
        "arch_outer": "#B69B5C",
        "arch_inner": "#6E674F",
        "spine_ink": "#FAF6EB",
        "spine_accent": "#DEC278",
        "back_head": "#DEC278",
        "back_quote": "#FAF6EB",
        "back_attrib": "#DDD3B8",
        "back_rule": "#6E674F",
        "back_body": "#F3EDE0",
        "back_pull_bar": "#DEC278",
        "back_pull_ink": "#FAF6EB",
        "back_box_bg": "rgba(250,246,235,0.055)",
        "back_box_border": "rgba(222,194,120,0.38)",
        "back_imprint": "#FAF6EB",
        "back_logo": "clm-logo-gold.png",
    },
}


def solve_geometry(trim_key: str, pages: int, stock: str) -> dict[str, Any]:
    prof = SERIES_PROFILES[trim_key]
    thick = STOCK_THICKNESS_IN[stock]

    def _calc(pp: int) -> tuple[float, float, float]:
        sw = round(pp * thick, 4)
        bleed = prof["bleed"]
        tw = prof["trim_w"]
        wrap_w = round(bleed + tw + sw + tw + bleed, 4)
        front_left = round(bleed + tw + sw, 4)
        assert abs((front_left + tw) - (wrap_w - bleed)) < 1e-6, (
            f"Wrap formula invariant failed at {pp}pp!"
        )
        return sw, wrap_w, front_left

    _calc(108)
    _calc(312)
    sw, wrap_w, front_left = _calc(pages)
    wrap_h = round(prof["trim_h"] + 2 * prof["bleed"], 4)
    return {
        **prof,
        "pages": pages,
        "stock": stock,
        "spine_w": sw,
        "wrap_w": wrap_w,
        "wrap_h": wrap_h,
        "front_left": front_left,
        "spine_eligible": pages >= 79,
    }


def svg_star(color: str, size_pt: float = 7.5) -> str:
    return (
        f'<svg width="{size_pt}pt" height="{size_pt}pt" viewBox="0 0 100 100" '
        f'style="display:inline-block;vertical-align:middle;flex:none;" aria-hidden="true">'
        f'<path fill="{color}" d="M50 0 L59 34.4 L93.3 25 L68 50 L93.3 75 L59 65.6 '
        f'L50 100 L41 65.6 L6.7 75 L32 50 L6.7 25 L41 34.4 Z"/></svg>'
    )


def svg_diamond(color: str, size_pt: float = 5.5) -> str:
    return (
        f'<svg width="{size_pt}pt" height="{size_pt}pt" viewBox="0 0 100 100" '
        f'style="display:inline-block;vertical-align:middle;flex:none;" aria-hidden="true">'
        f'<polygon fill="{color}" points="50,6 94,50 50,94 6,50"/></svg>'
    )


INNER_VIGNETTE = (
    '<div style="position:absolute;left:0;top:0;right:0;height:0.20in;'
    'background:linear-gradient(rgba(15,12,6,0.40),rgba(15,12,6,0));"></div>'
    '<div style="position:absolute;left:0;bottom:0;right:0;height:0.15in;'
    'background:linear-gradient(rgba(15,12,6,0),rgba(15,12,6,0.30));"></div>'
    '<div style="position:absolute;left:0;top:0;bottom:0;width:0.11in;'
    'background:linear-gradient(90deg,rgba(15,12,6,0.20),rgba(15,12,6,0));"></div>'
    '<div style="position:absolute;right:0;top:0;bottom:0;width:0.11in;'
    'background:linear-gradient(270deg,rgba(15,12,6,0.20),rgba(15,12,6,0));"></div>'
)


def font_face_css(fonts_dir: Path) -> str:
    fdir = fonts_dir.resolve().as_uri()
    return f"""
@font-face {{ font-family:'Cormorant Garamond'; font-weight:400; font-style:normal; src:url('{fdir}/clm-idml-proof-cormorant-400.ttf') format('truetype'); }}
@font-face {{ font-family:'Cormorant Garamond'; font-weight:400; font-style:italic; src:url('{fdir}/clm-idml-proof-cormorant-400-italic.ttf') format('truetype'); }}
@font-face {{ font-family:'Cormorant Garamond'; font-weight:500; font-style:normal; src:url('{fdir}/clm-idml-proof-cormorant-500.ttf') format('truetype'); }}
@font-face {{ font-family:'Cormorant Garamond'; font-weight:500; font-style:italic; src:url('{fdir}/clm-idml-proof-cormorant-500-italic.ttf') format('truetype'); }}
@font-face {{ font-family:'Cormorant Garamond'; font-weight:600; font-style:normal; src:url('{fdir}/clm-idml-proof-cormorant-600.ttf') format('truetype'); }}
@font-face {{ font-family:'EB Garamond'; font-weight:400; font-style:normal; src:url('{fdir}/EBGaramond-400.ttf') format('truetype'); }}
@font-face {{ font-family:'EB Garamond'; font-weight:400; font-style:italic; src:url('{fdir}/EBGaramond-400-italic.ttf') format('truetype'); }}
@font-face {{ font-family:'EB Garamond'; font-weight:500; font-style:normal; src:url('{fdir}/EBGaramond-500.ttf') format('truetype'); }}
@font-face {{ font-family:'EB Garamond'; font-weight:500; font-style:italic; src:url('{fdir}/EBGaramond-500-italic.ttf') format('truetype'); }}
@font-face {{ font-family:'EB Garamond'; font-weight:600; font-style:normal; src:url('{fdir}/EBGaramond-600.ttf') format('truetype'); }}
@font-face {{ font-family:'EB Garamond'; font-weight:600; font-style:italic; src:url('{fdir}/EBGaramond-600-italic.ttf') format('truetype'); }}
@font-face {{ font-family:'Cabin'; font-weight:500; font-style:normal; src:url('{fdir}/Cabin-500.ttf') format('truetype'); }}
@font-face {{ font-family:'Cabin'; font-weight:600; font-style:normal; src:url('{fdir}/Cabin-600.ttf') format('truetype'); }}
@font-face {{ font-family:'Cabin'; font-weight:700; font-style:normal; src:url('{fdir}/Cabin-700.ttf') format('truetype'); }}
"""


def build_wrap_html(
    item: dict[str, Any],
    geom: dict[str, Any],
    assets_dir: Path,
    fonts_dir: Path,
    guides: bool = False,
) -> tuple[str, float, float, tuple[int, int]]:
    sc = {**SCHEMES[item["scheme"]], **item.get("scheme_overrides", {})}
    front_layout = item.get("front_layout", "full-bleed" if sc["mode"] == "full-bleed" else "framed-plate")

    W = geom["wrap_w"]
    H = geom["wrap_h"]
    bleed = geom["bleed"]
    tw = geom["trim_w"]
    th = geom["trim_h"]
    sw = geom["spine_w"]
    front_x = geom["front_left"]
    spine_x = round(bleed + tw, 4)

    adir = assets_dir.resolve().as_uri()
    serif_disp = "'Cormorant Garamond', 'EB Garamond', Georgia, serif"
    serif_body = "'EB Garamond', Georgia, serif"
    sans = "'Cabin', sans-serif"

    overhang = float(sc["hinge_overhang_in"])
    full_cx = tw / 2.0
    board_cx = (overhang + tw) / 2.0
    opt_cx = round(0.25 * full_cx + 0.75 * board_cx, 4) if overhang > 0 else full_cx

    art_file = f"{adir}/{item['art_file']}"
    art_pos = item.get("art_pos", "50% 50%")
    art_fit = item.get("art_fit", "cover")

    # Background + Front Artwork Layering
    if front_layout == "full-bleed":
        fb_w = round(tw + bleed, 4)
        top_scrim = item.get(
            "top_scrim",
            "linear-gradient(180deg, rgba(14,18,16,0.72) 0%, rgba(14,18,16,0.44) 30%, rgba(14,18,16,0.0) 56%)",
        )
        bot_scrim = item.get(
            "bottom_scrim",
            "linear-gradient(0deg, rgba(12,15,13,0.82) 0%, rgba(12,15,13,0.42) 18%, rgba(12,15,13,0.0) 36%)",
        )
        spine_seam_rule = (
            f'<div style="position:absolute;left:{front_x}in;top:0;width:0.8pt;height:{H}in;'
            f'background:rgba(212,182,106,0.50);"></div>'
        )
        bg_layers = f"""
        <div style="position:absolute;left:0;top:0;width:{W}in;height:{H}in;background:{sc['back_bg']};"></div>
        <div style="position:absolute;left:{front_x}in;top:0;width:{fb_w}in;height:{H}in;overflow:hidden;">
          <img src="{art_file}" alt="" style="width:100%;height:100%;object-fit:cover;object-position:{art_pos};display:block;">
          <div style="position:absolute;inset:0;background:{top_scrim};"></div>
          <div style="position:absolute;inset:0;background:{bot_scrim};"></div>
        </div>
        {spine_seam_rule}
        """
        placed_art_px = (int(round(fb_w * 300)), int(round(H * 300)))
    elif sc["mode"] == "quarter-cloth":
        cloth_right_in = round(front_x + overhang, 4)
        bg_layers = f"""
        <div style="position:absolute;left:0;top:0;width:{W}in;height:{H}in;background:{sc['front_bg']};"></div>
        <div style="position:absolute;left:0;top:0;width:{cloth_right_in}in;height:{H}in;background:{sc['spine_bg']};"></div>
        <div style="position:absolute;left:{cloth_right_in}in;top:0;width:1.15pt;height:{H}in;background:{sc['fillet_color']};"></div>
        """
        plate_w = float(item.get("plate_w_in", geom["plate_w"]))
        plate_top = float(item.get("plate_top_in", geom["plate_top"]))
        plate_bot = float(item.get("plate_bottom_in", geom["plate_bottom"]))
        placed_art_px = (int(round(plate_w * 300)), int(round((plate_bot - plate_top) * 300)))
    else:
        bg_layers = f"""
        <div style="position:absolute;left:0;top:0;width:{W}in;height:{H}in;background:{sc['front_bg']};"></div>
        """
        plate_w = float(item.get("plate_w_in", geom["plate_w"]))
        plate_top = float(item.get("plate_top_in", geom["plate_top"]))
        plate_bot = float(item.get("plate_bottom_in", geom["plate_bottom"]))
        placed_art_px = (int(round(plate_w * 300)), int(round((plate_bot - plate_top) * 300)))

    # Build Title Lines + Subtitle HTML
    align = item.get("front_align", "center")
    t_lines_html = []
    for idx, tl in enumerate(item["title_lines"]):
        mt = "0in" if idx == 0 else f"{tl.get('gap_in', 0.02)}in"
        ls = tl.get("ls", "0.09em")
        ti = tl.get("ls", "0.09em") if align == "center" else "0em"
        wt = tl.get("weight", 600)
        shadow = (
            "text-shadow:0 1.5pt 8pt rgba(0,0,0,0.45);"
            if front_layout == "full-bleed"
            else ""
        )
        t_lines_html.append(
            f'<div style="margin-top:{mt};font-family:{serif_disp};font-weight:{wt};'
            f'font-size:{tl["pt"]}pt;letter-spacing:{ls};text-indent:{ti};'
            f'line-height:{tl.get("lh", 1.04)};color:{tl.get("color", sc["front_title"])};'
            f'white-space:nowrap;{shadow}">'
            f'{tl["text"]}</div>'
        )

    title_rule_html = ""
    if item.get("title_rule", front_layout == "full-bleed"):
        rw = item.get("title_rule_w_in", 1.45 if align == "center" else 2.15)
        rm = "0.14in auto 0.04in" if align == "center" else (
            "0.14in 0 0.04in auto" if align == "right" else "0.14in auto 0.04in 0"
        )
        title_rule_html = (
            f'<div style="width:{rw}in;height:0.85pt;background:{sc["fillet_color"]};margin:{rm};"></div>'
        )

    sub_html = ""
    if item.get("subtitle"):
        sub_pt = item.get("subtitle_pt", 15.6)
        sub_gap = item.get("subtitle_gap_in", 0.11)
        shadow = (
            "text-shadow:0 1pt 6pt rgba(0,0,0,0.45);"
            if front_layout == "full-bleed"
            else ""
        )
        sub_html = (
            f'<div style="margin-top:{sub_gap}in;font-family:{serif_body};font-style:italic;'
            f'font-weight:400;font-size:{sub_pt}pt;line-height:1.25;color:{sc["front_sub"]};{shadow}">'
            f'{item["subtitle"]}</div>'
        )

    # Front Panel Assembly
    if front_layout == "full-bleed":
        pad_l = 0.46
        pad_r = 0.48
        col_w = round(tw - pad_l - pad_r, 4)
        flex_align = {"center": "center", "right": "flex-end", "left": "flex-start"}[align]
        t_top = float(item.get("title_top_in", 0.62))
        auth_bot = float(item.get("author_bottom_in", 0.56))
        auth_pt = item.get("author_pt", 15.8)
        auth_ls = item.get("author_ls", "0.18em")
        auth_ti = auth_ls if align == "center" else "0em"
        front_panel = f"""
        <div style="position:absolute;left:{front_x}in;top:{bleed}in;width:{tw}in;height:{th}in;box-sizing:border-box;">
          <div data-check="title-block" data-panel="front"
               style="position:absolute;left:{pad_l}in;top:{t_top}in;width:{col_w}in;
                      display:flex;flex-direction:column;align-items:{flex_align};
                      text-align:{align};box-sizing:border-box;">
            {''.join(t_lines_html)}
            {title_rule_html}
            {sub_html}
          </div>
          <div data-check="author-block" data-panel="front"
               style="position:absolute;left:{pad_l}in;bottom:{auth_bot}in;width:{col_w}in;text-align:{align};">
            <div style="font-family:{serif_disp};font-weight:600;font-size:{auth_pt}pt;
                        letter-spacing:{auth_ls};text-indent:{auth_ti};line-height:1.2;
                        color:{sc['front_author']};text-shadow:0 1pt 6pt rgba(0,0,0,0.55);">
              {item['author']}
            </div>
          </div>
        </div>"""
    else:
        plate_w = float(item.get("plate_w_in", geom["plate_w"]))
        plate_top = float(item.get("plate_top_in", geom["plate_top"]))
        plate_bot = float(item.get("plate_bottom_in", geom["plate_bottom"]))
        plate_h = round(plate_bot - plate_top, 4)
        plate_x = round(opt_cx - plate_w / 2.0, 4)

        front_arch = ""
        if sc.get("arch_border"):
            inset = 0.30
            fw = round(tw - 2 * inset, 4)
            fh = round(th - 2 * inset, 4)
            front_arch = f"""
            <div data-check="front-frame" data-panel="front"
                 style="position:absolute;left:{inset}in;top:{inset}in;width:{fw}in;height:{fh}in;
                        box-sizing:border-box;border:1.2pt solid {sc['arch_outer']};padding:2.8pt;pointer-events:none;">
              <div style="width:100%;height:100%;box-sizing:border-box;border:0.6pt solid {sc['arch_inner']};"></div>
            </div>"""

        col_half = min(opt_cx - max(overhang + 0.16, 0.38), (tw - 0.38) - opt_cx)
        col_w = round(2 * col_half, 4)
        col_x = round(opt_cx - col_half, 4)

        series_line = item.get("series_line", "")
        series_html = ""
        if series_line:
            series_html = (
                f'<div style="font-family:{sans};font-weight:600;font-size:7.6pt;letter-spacing:0.22em;'
                f'text-indent:0.22em;text-transform:uppercase;color:{sc["front_kicker"]};line-height:1.25;'
                f'margin-bottom:0.12in;">{series_line}</div>'
            )

        title_top_in = 0.48 if sc.get("arch_border") else 0.42
        plate_gap = float(item.get("plate_gap_in", geom["plate_gap"]))
        title_box_h = round(plate_top - plate_gap - title_top_in, 4)
        title_block = f"""
        <div data-check="title-block" data-panel="front"
             style="position:absolute;left:{col_x}in;top:{title_top_in}in;width:{col_w}in;height:{title_box_h}in;
                    display:flex;flex-direction:column;align-items:center;justify-content:flex-end;
                    text-align:center;box-sizing:border-box;">
          {series_html}
          {''.join(t_lines_html)}
          {title_rule_html}
          {sub_html}
        </div>"""

        mat_pad = item.get("plate_mat_in", 0.075)
        inner_border = (
            item["plate_inner_border"]
            if "plate_inner_border" in item
            else ("none" if art_fit == "contain" else f"0.5pt solid {sc['fillet_color']}")
        )
        vig = INNER_VIGNETTE if sc.get("vignette") and item.get("vignette", True) else ""
        plate_block = f"""
        <div data-check="art-plate" data-panel="front"
             style="position:absolute;left:{plate_x}in;top:{plate_top}in;width:{plate_w}in;height:{plate_h}in;
                    box-sizing:border-box;border:1.35pt solid {sc['frame_border']};padding:{mat_pad}in;
                    background:{sc['frame_mat']};">
          <div style="position:relative;width:100%;height:100%;overflow:hidden;box-sizing:border-box;
                      border:{inner_border};background:{sc['frame_mat']};">
            <img src="{art_file}" alt="" style="width:100%;height:100%;object-fit:{art_fit};object-position:{art_pos};display:block;">
            {vig}
          </div>
        </div>"""

        auth_top = float(item.get("author_top_in", round(plate_bot + 0.34, 4)))
        auth_ls = item.get("author_ls", "0.19em")
        auth_pt = item.get("author_pt", 15.8)
        orn_html = ""
        if item.get("author_ornament", True):
            orn_html = f'<div style="margin-bottom:0.13in;line-height:1;">{svg_star(sc["fillet_color"], 7.5)}</div>'
        cred_html = ""
        if item.get("author_cred"):
            cred_html = (
                f'<div style="margin-top:0.05in;font-family:{serif_body};font-style:italic;'
                f'font-size:10.5pt;line-height:1.25;color:{sc["front_cred"]};">{item["author_cred"]}</div>'
            )
        imprint_html = ""
        if item.get("front_imprint"):
            imprint_bot = 0.48 if sc.get("arch_border") else geom["imprint_bottom"]
            imprint_html = f"""
            <div data-check="front-imprint" data-panel="front"
                 style="position:absolute;left:{col_x}in;bottom:{imprint_bot}in;width:{col_w}in;text-align:center;
                        font-family:{sans};font-weight:600;font-size:7.5pt;letter-spacing:0.25em;text-indent:0.25em;
                        text-transform:uppercase;color:{sc['front_imprint']};line-height:1.2;">
              {item['front_imprint']}
            </div>"""

        author_block = f"""
        <div data-check="author-block" data-panel="front"
             style="position:absolute;left:{col_x}in;top:{auth_top}in;width:{col_w}in;text-align:center;">
          {orn_html}
          <div style="font-family:{serif_disp};font-weight:600;font-size:{auth_pt}pt;
                      letter-spacing:{auth_ls};text-indent:{auth_ls};line-height:1.2;color:{sc['front_author']};">
            {item['author']}
          </div>
          {cred_html}
        </div>
        {imprint_html}"""

        front_panel = f"""
        <div style="position:absolute;left:{front_x}in;top:{bleed}in;width:{tw}in;height:{th}in;box-sizing:border-box;">
          {front_arch}
          {title_block}
          {plate_block}
          {author_block}
        </div>"""

    # Spine Panel (Rotated 90deg clockwise, >=79pp)
    spine_html = ""
    spine_cap_px = 0.0
    spine_box_h_px = 0.0
    if geom["spine_eligible"]:
        safe_sw = round(sw - 2 * 0.0625, 4)
        strip_h = round(min(0.24, safe_sw - 0.015), 4)
        strip_w = round(th - 0.84, 4)
        sp_pt = round(min(10.6, (safe_sw * 72.0) * 0.56), 2)
        sp_sub_pt = round(sp_pt * 0.82, 2)
        spine_cap_px = round((sp_pt * 0.70) * (300.0 / 72.0), 2)
        spine_box_h_px = round(strip_h * 300.0, 2)
        spine_cx = round(spine_x + sw / 2.0, 4)
        spine_cy = round(H / 2.0, 4)
        spine_html = f"""
        <div data-check="spine-strip" data-panel="spine"
             style="position:absolute;left:{spine_cx}in;top:{spine_cy}in;width:{strip_w}in;height:{strip_h}in;
                    transform:translate(-50%,-50%) rotate(90deg);box-sizing:border-box;
                    display:flex;align-items:center;justify-content:space-between;padding:0 0.08in;">
          <div style="display:flex;align-items:center;gap:0.10in;flex:none;">
            <span style="font-family:{sans};font-weight:600;font-size:{sp_sub_pt}pt;letter-spacing:0.16em;
                         color:{sc['spine_accent']};">{item.get('spine_vol', 'VOL. I')}</span>
            <span style="width:0.75pt;height:{round(strip_h*0.58, 3)}in;background:{sc['spine_accent']};display:inline-block;"></span>
          </div>
          <div style="display:flex;align-items:center;gap:0.12in;white-space:nowrap;">
            <span style="font-family:{serif_disp};font-weight:600;font-size:{sp_pt}pt;letter-spacing:0.14em;
                         color:{sc['spine_ink']};">{item['spine_author']}</span>
            {svg_diamond(sc['spine_accent'], 4.6)}
            <span style="font-family:{serif_disp};font-style:italic;font-weight:500;font-size:{round(sp_pt*1.06,2)}pt;
                         letter-spacing:0.04em;color:{sc['spine_ink']};">{item['spine_title']}</span>
          </div>
          <div style="display:flex;align-items:center;gap:0.07in;flex:none;">
            {svg_star(sc['spine_accent'], 6.2)}
            {f'<span style="font-family:{sans};font-weight:600;font-size:{sp_sub_pt}pt;letter-spacing:0.18em;color:{sc["spine_accent"]};">{item["spine_foot"]}</span>' if item.get("spine_foot") else ""}
          </div>
        </div>"""

    # Back Panel (High-Visibility Full-Canvas Architecture, 100% Clear of Barcode)
    b_pad_side = geom["back_pad_side"]
    b_pad_top = float(item.get("back_pad_top_in", geom["back_pad_top"]))
    b_col_w = round(tw - 2 * b_pad_side, 4)
    bc = geom["barcode"]
    left_zone_max_w = round((tw - bc["inset_right_in"] - bc["w_in"]) - b_pad_side - 0.16, 4)

    back_paras = "".join(
        f'<p style="margin:{("0" if i == 0 else "0.11in")} 0 0;font-family:{serif_body};font-weight:400;'
        f'font-size:{item.get("back_body_pt", 11.5)}pt;line-height:1.45;color:{sc["back_body"]};text-align:left;">{p}</p>'
        for i, p in enumerate(item["back_paragraphs"])
    )

    contents_html = ""
    if item.get("back_contents"):
        rows = []
        for row in item["back_contents"]:
            meta_span = (
                f' <span style="font-style:italic;color:{sc["back_attrib"]};">{row["meta"]}</span>'
                if row.get("meta")
                else ""
            )
            rows.append(
                f'<div style="display:flex;align-items:baseline;gap:0.09in;margin-top:0.055in;">'
                f'<span style="flex:none;transform:translateY(-1pt);">{svg_diamond(sc["back_head"], 4.4)}</span>'
                f'<div style="font-family:{serif_body};font-size:10.3pt;line-height:1.34;color:{sc["back_quote"]};">'
                f'<span style="font-weight:600;">{row["title"]}</span>'
                f'{meta_span}'
                f'</div></div>'
            )
        contents_kicker = item.get("back_contents_head", "INCLUDED IN THIS VOLUME")
        contents_html = f"""
        <div style="margin-top:0.19in;padding:0.13in 0.15in;background:{sc['back_box_bg']};
                    border:0.75pt solid {sc['back_box_border']};box-sizing:border-box;">
          <div style="font-family:{sans};font-weight:700;font-size:7.6pt;letter-spacing:0.20em;
                      text-transform:uppercase;color:{sc['back_head']};margin-bottom:0.04in;">
            {contents_kicker}
          </div>
          {''.join(rows)}
        </div>"""

    back_vol_badge = item.get("back_vol_badge", "Solidarism &amp; Guild<br>Library &#183; Vol. I")
    back_subline = item.get("back_subline", "Political Economy &middot; Social Philosophy")
    show_back_logo = item.get("show_back_logo", False)
    if show_back_logo and sc.get("back_logo"):
        back_imprint_inner = f"""
        <img src="{adir}/{sc['back_logo']}" alt=""
             style="height:0.74in;width:auto;display:block;flex:none;">
        <div style="display:flex;flex-direction:column;gap:0.03in;min-width:0;">
          <div style="font-family:{sans};font-weight:700;font-size:7.2pt;letter-spacing:0.13em;
                      text-transform:uppercase;color:{sc['back_head']};line-height:1.25;">
            {back_vol_badge}
          </div>
          <div style="font-family:{serif_body};font-weight:500;font-size:8.8pt;letter-spacing:0.01em;
                      color:{sc['back_imprint']};line-height:1.2;">
            {back_subline}
          </div>
        </div>"""
    else:
        back_imprint_inner = f"""
        <div style="display:flex;flex-direction:column;gap:0.045in;min-width:0;">
          <div style="display:flex;align-items:center;gap:0.08in;">
            {svg_star(sc['back_head'], 6.6)}
            <div style="width:0.55in;height:0.65pt;background:{sc['back_rule']};"></div>
          </div>
          <div style="font-family:{sans};font-weight:700;font-size:7.6pt;letter-spacing:0.14em;
                      text-transform:uppercase;color:{sc['back_head']};line-height:1.28;">
            {back_vol_badge}
          </div>
          <div style="font-family:{serif_body};font-style:italic;font-weight:400;font-size:9.6pt;
                      letter-spacing:0.01em;color:{sc['back_attrib']};line-height:1.22;">
            {back_subline}
          </div>
        </div>"""

    back_panel = f"""
    <div style="position:absolute;left:{bleed}in;top:{bleed}in;width:{tw}in;height:{th}in;box-sizing:border-box;">
      <div data-check="back-copy" data-panel="back"
           style="position:absolute;left:{b_pad_side}in;top:{b_pad_top}in;width:{b_col_w}in;">
        <div style="font-family:{serif_disp};font-weight:600;font-size:{item.get('back_head_pt', 17.5)}pt;
                    letter-spacing:0.15em;text-transform:uppercase;color:{sc['back_head']};line-height:1.18;">
          {item['back_head']}
        </div>
        <div style="margin-top:0.15in;font-family:{serif_body};font-style:italic;font-weight:400;
                    font-size:{item.get('back_quote_pt', 12.4)}pt;line-height:1.42;color:{sc['back_quote']};">
          {item['back_quote']}
        </div>
        <div style="margin-top:0.07in;font-family:{serif_body};font-weight:500;font-size:10.2pt;
                    line-height:1.28;color:{sc['back_attrib']};">
          {item['back_attrib']}
        </div>
        <div style="margin:0.16in 0;display:flex;align-items:center;gap:0.12in;">
          <div style="flex:1;height:0.7pt;background:{sc['back_rule']};"></div>
          {svg_star(sc['back_head'], 7.2)}
          <div style="flex:1;height:0.7pt;background:{sc['back_rule']};"></div>
        </div>
        {back_paras}
        <div style="margin-top:0.17in;border-left:2.2pt solid {sc['back_pull_bar']};
                    padding:0.02in 0 0.02in 0.15in;font-family:{serif_body};font-style:italic;font-weight:400;
                    font-size:11.3pt;line-height:1.40;color:{sc['back_pull_ink']};">
          {item['back_pull']}
        </div>
        {contents_html}
      </div>

      <div data-check="back-imprint" data-panel="back"
           style="position:absolute;left:{b_pad_side}in;bottom:0.44in;width:{left_zone_max_w}in;
                  display:flex;align-items:center;gap:0.10in;">
        {back_imprint_inner}
      </div>
    </div>"""

    # Guide Overlay (ONLY rendered when guides=True; completely absent from print export)
    guide_html = ""
    if guides:
        bc_x0 = round(bleed + tw - bc["inset_right_in"] - bc["w_in"], 4)
        bc_y0 = round(H - bleed - bc["inset_bottom_in"] - bc["h_in"], 4)
        guide_html = f"""
        <div data-guide-only="true" style="position:absolute;inset:0;pointer-events:none;z-index:99;">
          <div style="position:absolute;left:{bleed}in;top:{bleed}in;width:{round(W-2*bleed,4)}in;height:{th}in;
                      box-sizing:border-box;border:1.2pt dashed #00E5FF;"></div>
          <div style="position:absolute;left:{spine_x}in;top:0;width:{sw}in;height:{H}in;
                      box-sizing:border-box;border-left:1pt solid #FF4081;border-right:1pt solid #FF4081;"></div>
          <div style="position:absolute;left:{round(spine_x+0.0625,4)}in;top:{round(bleed+0.25,4)}in;
                      width:{round(sw-0.125,4)}in;height:{round(th-0.50,4)}in;
                      box-sizing:border-box;border:0.75pt dotted #FFEA00;"></div>
          <div style="position:absolute;left:{round(front_x+0.25,4)}in;top:{round(bleed+0.25,4)}in;
                      width:{round(tw-0.50,4)}in;height:{round(th-0.50,4)}in;
                      box-sizing:border-box;border:0.75pt dotted rgba(0,229,255,0.65);"></div>
          <div style="position:absolute;left:{round(front_x+full_cx,4)}in;top:{bleed}in;width:0.6pt;height:{th}in;
                      background:rgba(255,64,129,0.55);"></div>
          <div style="position:absolute;left:{round(front_x+opt_cx,4)}in;top:{bleed}in;width:0.8pt;height:{th}in;
                      background:rgba(0,230,118,0.75);"></div>
          <div style="position:absolute;left:{bc_x0}in;top:{bc_y0}in;width:{bc['w_in']}in;height:{bc['h_in']}in;
                      box-sizing:border-box;background:#FFFFFF;border:1.2pt dashed #D50000;
                      display:flex;flex-direction:column;align-items:center;justify-content:center;
                      font-family:{sans};font-size:7.5pt;font-weight:700;color:#B71C1C;text-align:center;">
            <div>KDP ISBN BARCODE ZONE</div>
            <div style="font-weight:500;font-size:6.5pt;">2.00&Prime; &times; 1.20&Prime; (Blank on Print PDF)</div>
          </div>
          <div style="position:absolute;left:{round(W/2 - 3.0, 4)}in;top:0.02in;width:6.0in;text-align:center;
                      white-space:nowrap;font-family:{sans};font-size:6.5pt;font-weight:700;color:#FFEA00;
                      background:rgba(0,0,0,0.72);padding:1pt 4pt;border-radius:2pt;">
            WRAP {W:.4f}&Prime;&times;{H:.4f}&Prime; &middot; TRIM {tw}&Prime;&times;{th}&Prime; &middot;
            {geom['pages']}pp {geom['stock'].upper()} SPINE {sw:.4f}&Prime;
          </div>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
{font_face_css(fonts_dir)}
@page {{
  size: {W}in {H}in;
  margin: 0;
}}
* {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
html, body {{
  margin: 0;
  padding: 0;
  width: {W}in;
  height: {H}in;
  overflow: hidden;
  background: {sc['front_bg']};
  font-kerning: normal;
  font-variant-ligatures: common-ligatures;
}}
#wrap-artboard {{
  position: relative;
  width: {W}in;
  height: {H}in;
  overflow: hidden;
  box-sizing: border-box;
}}
</style>
</head>
<body>
  <div id="wrap-artboard">
    {bg_layers}
    {back_panel}
    {spine_html}
    {front_panel}
    {guide_html}
  </div>
</body>
</html>
"""
    return html, spine_cap_px, spine_box_h_px, placed_art_px


RENDER_MJS = r"""
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
const candidates = [
  process.env.PLAYWRIGHT_PATH,
  'playwright-core',
  'playwright',
].filter(Boolean);
let chromium;
for (const c of candidates) {
  try { ({ chromium } = await import(c)); break; } catch (_) {}
}
if (!chromium) throw new Error('playwright-core or playwright not found (install locally or set PLAYWRIGHT_PATH)');
const [printHtml, guideHtml, outPdf, outPng, outGuidePng, wIn, hIn] = process.argv.slice(2);
const chromePath = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const browser = await chromium.launch({
  ...(existsSync(chromePath) ? { executablePath: chromePath } : {}),
  headless: true,
});

// 1. Render Print PDF + 300 DPI Print PNG (96 CSS px/in * 3.125 = 300.000 DPI exact)
const page = await browser.newPage({
  viewport: { width: Math.round(+wIn * 96), height: Math.round(+hIn * 96) },
  deviceScaleFactor: 3.125,
});
await page.goto('file://' + resolve(printHtml).replace(/ /g, '%20'), { waitUntil: 'networkidle' });
await page.evaluate(() => document.fonts.ready);
await page.evaluate(() => Promise.all(
  [...document.images].map((i) => i.complete ? null : new Promise((r) => { i.onload = i.onerror = r; }))
));
const clipW = +wIn * 96;
const clipH = +hIn * 96;
await page.screenshot({ path: outPng, clip: { x: 0, y: 0, width: clipW, height: clipH } });
await page.pdf({
  path: outPdf,
  width: `${wIn}in`,
  height: `${hIn}in`,
  margin: { top: 0, right: 0, bottom: 0, left: 0 },
  printBackground: true,
  preferCSSPageSize: false,
});
await page.close();

// 2. Render Guide Overlay PNG (150 DPI for crisp inspection)
const gPage = await browser.newPage({
  viewport: { width: Math.round(+wIn * 96), height: Math.round(+hIn * 96) },
  deviceScaleFactor: 1.5625,
});
await gPage.goto('file://' + resolve(guideHtml).replace(/ /g, '%20'), { waitUntil: 'networkidle' });
await gPage.evaluate(() => document.fonts.ready);
await gPage.evaluate(() => Promise.all(
  [...document.images].map((i) => i.complete ? null : new Promise((r) => { i.onload = i.onerror = r; }))
));
await gPage.screenshot({ path: outGuidePng, clip: { x: 0, y: 0, width: clipW, height: clipH } });
await gPage.close();

await browser.close();
"""


def stamp_pdf_boxes(pdf_path: Path, wrap_w_in: float, wrap_h_in: float, bleed_in: float) -> None:
    w_pt = round(wrap_w_in * 72.0, 2)
    h_pt = round(wrap_h_in * 72.0, 2)
    b_pt = round(bleed_in * 72.0, 2)
    with pikepdf.open(pdf_path, allow_overwriting_input=True) as pdf:
        pg = pdf.pages[0]
        pg.MediaBox = pikepdf.Array([0, 0, w_pt, h_pt])
        pg.BleedBox = pikepdf.Array([0, 0, w_pt, h_pt])
        pg.TrimBox = pikepdf.Array([b_pt, b_pt, round(w_pt - b_pt, 2), round(h_pt - b_pt, 2)])
        pdf.save(pdf_path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path, help="Cover manifest JSON")
    ap.add_argument("--outdir", type=Path, required=True, help="Output directory")
    ap.add_argument("--only", type=str, default=None, help="Build only matching slug")
    args = ap.parse_args()

    cfg = json.loads(args.manifest.read_text(encoding="utf-8"))
    base_dir = args.manifest.parent
    assets_dir = (base_dir / cfg.get("assets_dir", "art")).resolve()
    fonts_dir = (base_dir / cfg.get("fonts_dir", "fonts")).resolve()
    args.outdir.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as tf:
        tf.write(RENDER_MJS)
        render_script = Path(tf.name)

    try:
        for item in cfg["covers"]:
            slug = item["slug"]
            if args.only and slug != args.only:
                continue
            geom = solve_geometry(
                item.get("trim", cfg.get("trim", "5.5x8.5")),
                int(item.get("pages", cfg["pages"])),
                item.get("stock", cfg.get("stock", "cream")),
            )

            print_html, sp_cap_px, sp_box_h_px, placed_px = build_wrap_html(
                item, geom, assets_dir, fonts_dir, guides=False
            )
            guide_html, _, _, _ = build_wrap_html(
                item, geom, assets_dir, fonts_dir, guides=True
            )

            html_print_path = args.outdir / f"{slug}-wrap.html"
            html_guide_path = args.outdir / f"{slug}-wrap-guides.html"
            html_print_path.write_text(print_html, encoding="utf-8")
            html_guide_path.write_text(guide_html, encoding="utf-8")

            pdf_out = args.outdir / f"{slug}-wrap-PRINT-{geom['pages']}pp.pdf"
            png_out = args.outdir / f"{slug}-wrap-300dpi.png"
            guide_png_out = args.outdir / f"{slug}-wrap-guides.png"

            subprocess.run(
                [
                    "node",
                    str(render_script),
                    str(html_print_path),
                    str(html_guide_path),
                    str(pdf_out),
                    str(png_out),
                    str(guide_png_out),
                    f"{geom['wrap_w']:.4f}",
                    f"{geom['wrap_h']:.4f}",
                ],
                check=True,
            )

            stamp_pdf_boxes(pdf_out, geom["wrap_w"], geom["wrap_h"], geom["bleed"])

            wrap_im = Image.open(png_out)
            exp_w = int(round(geom["wrap_w"] * 300))
            exp_h = int(round(geom["wrap_h"] * 300))
            if wrap_im.size != (exp_w, exp_h):
                wrap_im = wrap_im.resize((exp_w, exp_h), Image.Resampling.LANCZOS)
                wrap_im.save(png_out)

            fx0 = int(round(geom["front_left"] * 300))
            fy0 = int(round(geom["bleed"] * 300))
            fw_px = int(round(geom["trim_w"] * 300))
            fh_px = int(round(geom["trim_h"] * 300))
            front_im = wrap_im.crop((fx0, fy0, fx0 + fw_px, fy0 + fh_px))
            front_png = args.outdir / f"{slug}-front-300dpi.png"
            front_im.save(front_png)

            bx0 = int(round(geom["bleed"] * 300))
            back_im = wrap_im.crop((bx0, fy0, bx0 + fw_px, fy0 + fh_px))
            back_png = args.outdir / f"{slug}-back-300dpi.png"
            back_im.save(back_png)

            thumb_im = front_im.resize((200, 320), Image.Resampling.LANCZOS)
            thumb_png = args.outdir / f"{slug}-thumb-200x320.png"
            thumb_im.save(thumb_png)

            dom_spec = {
                "wrap_w_in": geom["wrap_w"],
                "wrap_h_in": geom["wrap_h"],
                "trim_w_in": geom["trim_w"],
                "trim_h_in": geom["trim_h"],
                "bleed_in": geom["bleed"],
                "spine_w_in": geom["spine_w"],
                "safe_margin_in": 0.25,
                "barcode": geom["barcode"],
                "guides_enabled": False,
            }
            dom_spec_path = args.outdir / f"{slug}-dom-spec.json"
            dom_spec_path.write_text(json.dumps(dom_spec, indent=2), encoding="utf-8")

            art_im = Image.open(assets_dir / item["art_file"])
            qa_geom = {
                "dpi": 300,
                "bleed": round(geom["bleed"] * 300, 2),
                "trim_w": fw_px,
                "trim_h": fh_px,
                "spine_w": round(geom["spine_w"] * 300, 2),
                "barcode": {
                    "w_in": geom["barcode"]["w_in"],
                    "h_in": geom["barcode"]["h_in"],
                    "margin_in": geom["barcode"]["inset_bottom_in"],
                },
                "safe_margin_in": 0.20,
                "spine_text": {
                    "cap_height_px": sp_cap_px,
                    "text_height_px": sp_box_h_px,
                } if geom["spine_eligible"] else {},
                "text_boxes": [
                    [fx0 + int(0.45 * 300), fy0 + int(0.55 * 300), fx0 + fw_px - int(0.45 * 300), fy0 + int(2.45 * 300)],
                    [fx0 + int(0.45 * 300), fy0 + int(7.05 * 300), fx0 + fw_px - int(0.45 * 300), fy0 + int(8.00 * 300)],
                    [int((geom["bleed"] + 0.46) * 300), fy0 + int(0.54 * 300), int((geom["bleed"] + geom["trim_w"] - 0.46) * 300), fy0 + int(6.60 * 300)],
                ],
                "placed_art": [
                    {
                        "name": item["art_file"],
                        "art_px": [art_im.width, art_im.height],
                        "placed_px": [placed_px[0], placed_px[1]],
                    }
                ],
            }
            qa_geom_path = args.outdir / f"{slug}-qa-geometry.json"
            qa_geom_path.write_text(json.dumps(qa_geom, indent=2), encoding="utf-8")

            print(
                f"✓ Built {slug}: {pdf_out.name} ({geom['wrap_w']:.4f}\"×{geom['wrap_h']:.4f}\", "
                f"spine={geom['spine_w']:.4f}\", {exp_w}×{exp_h}px)"
            )
    finally:
        render_script.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
