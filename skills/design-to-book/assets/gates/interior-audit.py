#!/usr/bin/env python3
"""Print-readiness audit for book interiors, one row per PDF.
Checks the two defect classes found on 2026-08-05:
  INK   — any text painted in something other than pure K black (gray halftones
          into visible dots on KDP's B&W press). Since 2026-09-30 RGB black
          (0 0 0 rg, or 0 0 0 sc/scn in an RGB space — Chrome's default) also FAILS
          as "ink=RGB black (not K)": fix it with ../print-finish.py.
  FONT  — Type 3 (Chrome rasterised the font instead of embedding a real
          subset; fragile through a print RIP) or non-embedded fonts
Read-only. Reports; changes nothing. Exit 1 if any PDF fails INK or FONT."""
import subprocess
import sys
from collections import Counter

import pikepdf


def ink(path):
    pdf = pikepdf.open(path)
    colors = Counter()
    for page in pdf.pages:
        try:
            content = pikepdf.parse_content_stream(page)
        except Exception:
            continue
        in_text = False
        cur = None
        fcs = "/DeviceGray"
        res = page.obj.get("/Resources", {})
        for instr in content:
            op = str(instr.operator)
            o = instr.operands
            if op == "BT":
                in_text = True
            elif op == "ET":
                in_text = False
            elif op == "cs":
                fcs = str(o[0])
            elif op in ("sc", "scn") and len(o) == 3:
                cs = fcs
                try:
                    arr = res.get("/ColorSpace", {}).get(fcs)
                    if arr is not None and str(arr[0]) in ("/ICCBased", "/CalRGB"):
                        cs = "/DeviceRGB"
                except Exception:
                    pass
                if cs in ("/DeviceRGB", "/CalRGB"):
                    cur = ("rgb", tuple(round(float(v), 3) for v in o))
            elif op in ("sc", "scn") and len(o) == 1:
                cur = ("gray", round(float(o[0]), 3))
            elif op == "rg":
                cur = ("rgb", tuple(round(float(v), 3) for v in o))
            elif op == "g":
                cur = ("gray", round(float(o[0]), 3))
            elif op == "k":
                cur = ("cmyk", tuple(round(float(v), 3) for v in o))
            elif op in ("Tj", "TJ", "'", '"') and in_text:
                colors[cur] += 1
    return colors


def is_black(c):
    if c is None:
        return True            # inherited default = black
    kind, v = c
    if kind == "gray":
        return v == 0
    if kind == "rgb":
        return False           # RGB black is not K black (see docstring)
    if kind == "cmyk":
        return v[:3] == (0, 0, 0) and v[3] == 1.0
    return False


def fonts(path):
    out = subprocess.run(["pdffonts", path], capture_output=True, text=True).stdout
    rows = [r for r in out.splitlines()[2:] if r.strip()]
    t3 = sum(1 for r in rows if "Type 3" in r)
    noemb = 0
    for r in rows:
        f = r.split()
        if len(f) >= 5 and f[-4] == "no":
            noemb += 1
    return len(rows), t3, noemb


FAILED = False
for path in sys.argv[1:]:
    label = path.split("/publishing/")[-1]
    try:
        pages = int(subprocess.run(["pdfinfo", path], capture_output=True, text=True)
                    .stdout.split("Pages:")[1].split()[0])
    except Exception:
        pages = -1
    try:
        c = ink(path)
        bad = {k: n for k, n in c.items() if not is_black(k)}
        total = sum(c.values())
        badn = sum(bad.values())
        rgbk = sum(n for k, n in bad.items() if k and k[0] == "rgb" and all(x == 0 for x in k[1]))
        other = badn - rgbk
        ink_v = "OK pure black" if not bad else " ".join(filter(None, [
            f"RGB black (not K) {rgbk}/{total} ops" if rgbk else "",
            (f"GRAY {other}/{total} ops " + ", ".join(str(k) for k in list(bad)[:3])) if other else ""]))
        if bad:
            FAILED = True
    except Exception as e:
        ink_v = f"ERR {e}"
    try:
        nf, t3, noemb = fonts(path)
        if t3 or noemb:
            FAILED = True
        f_v = "OK all embedded" if (t3 == 0 and noemb == 0) else \
            f"{'TYPE3 ' + str(t3) + '/' + str(nf) if t3 else ''}{' NOT-EMBEDDED ' + str(noemb) if noemb else ''}"
    except Exception as e:
        f_v = f"ERR {e}"
    print(f"{label}\n    pages={pages}  ink={ink_v}  fonts={f_v}")
sys.exit(1 if FAILED else 0)
