#!/usr/bin/env python3
"""print-finish.py — last stage of a CSS→Paged.js→Chrome book build, run on the merged PDF.

Chrome writes every black as DeviceRGB (0 0 0 rg) and every greyscale engraving as an
RGB image. On a black-and-white press (KDP B&W interior) RGB black can be separated into
rich black / CMY dots by the RIP, and RGB greyscale images carry three channels of the
same data. This stage makes the ink honest without moving a glyph:

  (a) content streams (every page and every Form XObject, recursively):
        0 0 0 rg  -> 0 g        0 0 0 RG -> 0 G
        0 0 0 sc/scn in an RGB colour space (DeviceRGB, CalRGB, 3-channel ICCBased)
                  -> 0 g / 0 G
      The graphics-state colour space is tracked through q/Q, and if a later sc/scn
      relied on the RGB space that a rewrite replaced, the space is re-selected first.
  (b) every image whose pixels are all R=G=B is re-stored as 1-channel DeviceGray,
      8 bpc, Flate (lossless). Size, placement, /SMask and /Decode-free semantics are
      unchanged (the image dictionary keeps its Width/Height; only pixels are re-encoded).

Usage:
    python3 print-finish.py <in.pdf> [out.pdf]        # out defaults to in (rewritten in place)
    python3 print-finish.py <in.pdf> --dry            # report only
Prints a one-line summary: ops rewritten, images converted. Exit 0 on success.
Verify with gates/interior-audit.py (fails on RGB black text) and a pdftotext diff.
Needs pikepdf, Pillow, numpy.
"""
import sys
import zlib

import numpy as np
import pikepdf
from pikepdf import Name, Operator, PdfImage

RGB_NAMES = {'/DeviceRGB', '/CalRGB'}


def cs_is_rgb(name, resources):
    """True if colour-space resource `name` (or a device name) is a 3-component RGB space."""
    n = str(name)
    if n in RGB_NAMES:
        return True
    try:
        cs = resources.get('/ColorSpace', {}).get(n)
    except Exception:
        cs = None
    if cs is None:
        return False
    if isinstance(cs, pikepdf.Array) and len(cs) >= 1:
        fam = str(cs[0])
        if fam == '/CalRGB':
            return True
        if fam == '/ICCBased':
            try:
                return int(cs[1].get('/N', 0)) == 3
            except Exception:
                return False
    return str(cs) in RGB_NAMES


def zero(ops):
    try:
        return len(ops) == 3 and all(float(v) == 0 for v in ops)
    except Exception:
        return False


def rewrite_stream(instrs, resources):
    out, n = [], 0
    # state: fill_cs, fill_dirty, stroke_cs, stroke_dirty ; cs is a Name or '/DeviceGray' etc.
    st = {'f': Name('/DeviceGray'), 'fd': False, 's': Name('/DeviceGray'), 'sd': False}
    stack = []
    for ops, op in instrs:
        o = str(op)
        if o == 'q':
            stack.append(dict(st))
        elif o == 'Q':
            if stack:
                st = stack.pop()
        elif o == 'cs':
            st['f'], st['fd'] = ops[0], False
        elif o == 'CS':
            st['s'], st['sd'] = ops[0], False
        elif o == 'rg':
            if zero(ops):
                out.append(([0], Operator('g'))); st['f'], st['fd'] = Name('/DeviceRGB'), True; n += 1; continue
            st['f'], st['fd'] = Name('/DeviceRGB'), False
        elif o == 'RG':
            if zero(ops):
                out.append(([0], Operator('G'))); st['s'], st['sd'] = Name('/DeviceRGB'), True; n += 1; continue
            st['s'], st['sd'] = Name('/DeviceRGB'), False
        elif o in ('g', 'k'):
            st['f'], st['fd'] = Name('/DeviceGray' if o == 'g' else '/DeviceCMYK'), False
        elif o in ('G', 'K'):
            st['s'], st['sd'] = Name('/DeviceGray' if o == 'G' else '/DeviceCMYK'), False
        elif o in ('sc', 'scn'):
            if cs_is_rgb(st['f'], resources) and zero(ops):
                out.append(([0], Operator('g'))); st['fd'] = True; n += 1; continue
            if st['fd']:
                out.append(([st['f']], Operator('cs'))); st['fd'] = False
        elif o in ('SC', 'SCN'):
            if cs_is_rgb(st['s'], resources) and zero(ops):
                out.append(([0], Operator('G'))); st['sd'] = True; n += 1; continue
            if st['sd']:
                out.append(([st['s']], Operator('CS'))); st['sd'] = False
        out.append((ops, op))
    return out, n


def gray_image(pdf, xobj):
    """Re-store an R=G=B image as DeviceGray Flate. Returns True if converted."""
    if str(xobj.get('/ColorSpace', '')) == '/DeviceGray':
        return False
    if int(xobj.get('/BitsPerComponent', 8)) != 8 or '/Decode' in xobj or xobj.get('/ImageMask', False):
        return False
    try:
        pil = PdfImage(xobj).as_pil_image()
    except Exception:
        return False
    if pil.mode not in ('RGB', 'RGBA'):
        return False
    a = np.asarray(pil.convert('RGB'))
    if not (np.array_equal(a[..., 0], a[..., 1]) and np.array_equal(a[..., 1], a[..., 2])):
        return False
    g = np.ascontiguousarray(a[..., 0])
    xobj.write(zlib.compress(g.tobytes(), 9), filter=Name.FlateDecode)
    xobj.ColorSpace = Name.DeviceGray
    xobj.BitsPerComponent = 8
    for k in ('/DecodeParms',):
        if k in xobj:
            del xobj[k]
    return True


def finish(src, dst=None, dry=False):
    pdf = pikepdf.open(src, allow_overwriting_input=True)
    seen, nops, nimg = set(), 0, 0

    def visit(holder, resources):
        nonlocal nops, nimg
        key = None if isinstance(holder, pikepdf.Page) else holder.objgen
        if key and key != (0, 0):
            if key in seen:
                return
            seen.add(key)
        instrs = pikepdf.parse_content_stream(holder)
        new, n = rewrite_stream(instrs, resources)
        if n and not dry:
            data = pikepdf.unparse_content_stream(new)
            if isinstance(holder, pikepdf.Page):
                holder.obj.Contents = pdf.make_stream(data)
            else:
                holder.write(data)
        nops += n
        xo = resources.get('/XObject', {}) if resources is not None else {}
        for name in list(xo.keys()):
            x = xo[name]
            if x.objgen in seen:
                continue
            st = str(x.get('/Subtype', ''))
            if st == '/Image':
                seen.add(x.objgen)
                if not dry and gray_image(pdf, x):
                    nimg += 1
                elif dry:
                    nimg += 0
            elif st == '/Form':
                visit(x, x.get('/Resources', resources))

    for page in pdf.pages:
        visit(page, page.obj.get('/Resources', pikepdf.Dictionary()))
    if not dry:
        pdf.save(dst or src)
    print(f'print-finish: {nops} RGB-black op(s) -> gray, {nimg} R=G=B image(s) -> DeviceGray'
          + (' (dry run)' if dry else ''))
    return nops, nimg


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if not a:
        print(__doc__); sys.exit(2)
    finish(a[0], a[1] if len(a) > 1 else None, dry='--dry' in sys.argv)
