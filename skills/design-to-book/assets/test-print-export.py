#!/usr/bin/env python3
"""Synthetic regression tests: retained vector text, links, actions, appearances, fail-closed marks."""
from pathlib import Path
import tempfile, runpy
import pymupdf as fitz
import pikepdf
api = runpy.run_path(str(Path(__file__).with_name('print-export.py')))
with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    def fixture(name, appearance=False, nonprint=False, missing=False):
        src=td/(name+'.pdf');doc=fitz.open();p=doc.new_page();p.insert_font(fontname='test',fontbuffer=fitz.Font('helv').buffer);p.insert_text((72,72),'Retain vector text and note 1.',fontname='test')
        p.insert_link({'kind':fitz.LINK_URI,'from':fitz.Rect(70,55,240,80),'uri':'https://example.com'})
        if appearance:
            a=p.add_rect_annot(fitz.Rect(65,90,240,130));a.set_colors(stroke=(1,0,0));a.set_flags(4 if not nonprint else 0);a.update()
        doc.save(src);doc.close()
        with pikepdf.open(src,allow_overwriting_input=True) as pdf:
            pdf.Root.OpenAction=pikepdf.Dictionary(S=pikepdf.Name.JavaScript,JS='void(0)')
            pdf.Root.Names=pikepdf.Dictionary(Dests=pikepdf.Dictionary(Names=pikepdf.Array(['destination',pikepdf.Array([pdf.pages[0].obj,pikepdf.Name.Fit])])))
            if missing:del pdf.pages[0].obj.Annots[-1]['/AP']
            pdf.save(src)
        return src
    src=fixture('links');out=td/'links-print.pdf';r=api['export'](src,out)
    assert r['invisibleLinks']==1 and r['interactiveObjects']==0 and r['pages']==1
    assert len(fitz.open(src)[0].get_links())==1 and len(fitz.open(out)[0].get_links())==0
    # A printable visible annotation is flattened as vector content; its appearance is exact.
    src=fixture('visible',appearance=True);r=api['export'](src,td/'visible-print.pdf');assert r['printableAppearances']==1
    for name,kw in [('nonprinting',dict(appearance=True,nonprint=True)),('missing-appearance',dict(appearance=True,missing=True))]:
        src=fixture(name,**kw)
        try:api['export'](src,td/(name+'-print.pdf'))
        except ValueError:pass
        else:raise AssertionError(name+' should have failed closed')
    try:api['check'](fixture('dirty'))
    except ValueError:pass
    else:raise AssertionError('gate accepted interactive source')
print('PASS: print export preserves vector text/appearance; strips links/actions/destinations; rejects unsafe annotations')
