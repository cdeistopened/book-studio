#!/usr/bin/env python3
"""Vector-preserving print export. Keep input as the linked review/digital PDF.
Needs qpdf, pdffonts, pikepdf and PyMuPDF. Never rasterizes page content.
Usage: print-export.py REVIEW.pdf PRINT.pdf [--force] [--report audit.json]
       print-export.py --check PRINT.pdf
Printable annotation appearances are flattened; unfamiliar or nonprinting review
annotations fail closed. This is NOT a transparency/layer-flattening engine.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import pikepdf
import pymupdf

# Navigation/actions can be discarded without altering a printed appearance.
REMOVE = {'/OpenAction', '/AA', '/A', '/Dest', '/Dests', '/Outlines', '/AcroForm',
          '/JavaScript', '/JS', '/EmbeddedFiles', '/AF', '/Collection', '/Threads',
          '/PresSteps', '/Perms', '/StructTreeRoot', '/MarkInfo'}
# These require a different native export, not deleting a controlling dictionary.
UNSUPPORTED = {'/OCProperties', '/OC', '/RichMediaContent', '/RichMediaSettings',
               '/XFA', '/3DD', '/Movie', '/Sound'}
FORBIDDEN = REMOVE | UNSUPPORTED | {'/Annots'}
AP_TYPES = {'/Text', '/FreeText', '/Line', '/Square', '/Circle', '/Polygon',
            '/PolyLine', '/Highlight', '/Underline', '/Squiggly', '/StrikeOut',
            '/Stamp', '/Caret', '/Ink', '/Widget', '/Link'}
ACTION_TYPES = {'/GoTo', '/GoToR', '/GoToE', '/Launch', '/Thread', '/URI', '/Sound',
                '/Movie', '/Hide', '/Named', '/SubmitForm', '/ResetForm', '/ImportData',
                '/JavaScript', '/SetOCGState', '/Rendition', '/Trans', '/GoTo3DView'}


def dictionaries(pdf):
    # Indirect objects are enumerated once; direct children must also be visited.
    def direct(obj, depth=0):
        if depth > 100:
            raise ValueError('Unfamiliar deeply nested PDF object')
        if isinstance(obj, (pikepdf.Dictionary, pikepdf.Stream)):
            yield obj
            for _, child in obj.items():
                if isinstance(child, (pikepdf.Dictionary, pikepdf.Stream, pikepdf.Array)) and not child.is_indirect:
                    yield from direct(child, depth + 1)
        elif isinstance(obj, pikepdf.Array):
            for child in obj:
                if isinstance(child, (pikepdf.Dictionary, pikepdf.Stream, pikepdf.Array)) and not child.is_indirect:
                    yield from direct(child, depth + 1)
    for obj in pdf.objects:
        yield from direct(obj)


def scan(pdf):
    findings = []
    for obj in dictionaries(pdf):
        findings.extend(str(key) for key in obj.keys() if str(key) in FORBIDDEN)
        if str(obj.get('/Type', '')) in {'/Annot', '/Action'}:
            findings.append(str(obj['/Type']))
        if str(obj.get('/S', '')) in ACTION_TYPES:
            findings.append('action:' + str(obj['/S']))
        if '/Names' in obj and obj is pdf.Root:
            findings.append('/Names')
    if '/Names' in pdf.Root:  # object wrappers need not share Python identity
        findings.append('/Names')
    return sorted(set(findings))


def invisible_link(a):
    if str(a.get('/Subtype', '')) != '/Link' or '/AP' in a:
        return False
    border = a.get('/Border', [0, 0, 1])
    width = a.get('/BS', {}).get('/W', border[2] if len(border) >= 3 else 1)
    return float(width) == 0


def preflight(pdf):
    for obj in dictionaries(pdf):
        bad = UNSUPPORTED.intersection(str(k) for k in obj.keys())
        if bad:
            raise ValueError(f'Native flatten/export required for {sorted(bad)}')
    if pdf.Root.get('/AcroForm', {}).get('/NeedAppearances', False):
        raise ValueError('Form appearances are stale; regenerate in the source application')
    names = pdf.Root.get('/Names', {})
    unknown = set(str(k) for k in names.keys()) - {'/Dests', '/JavaScript', '/EmbeddedFiles'}
    if unknown:
        raise ValueError(f'Unfamiliar name-tree entries: {sorted(unknown)}')
    counts = {'invisibleLinks': 0, 'printableAppearances': 0}
    for i, page in enumerate(pdf.pages, 1):
        for a in page.obj.get('/Annots', []):
            if invisible_link(a):
                counts['invisibleLinks'] += 1
                continue
            subtype = str(a.get('/Subtype', ''))
            flags = int(a.get('/F', 0))
            # Do not silently burn review comments into a book or discard visible marks.
            if subtype not in AP_TYPES or not flags & 4 or flags & (1 | 2 | 32):
                raise ValueError(f'Page {i}: {subtype} is nonprinting/hidden or unsupported; resolve in source')
            normal = a.get('/AP', {}).get('/N')
            if isinstance(normal, pikepdf.Dictionary):
                normal = normal.get(a.get('/AS', pikepdf.Name('/Off')))
            if not isinstance(normal, pikepdf.Stream):
                raise ValueError(f'Page {i}: {subtype} has no usable normal appearance; cannot flatten safely')
            counts['printableAppearances'] += 1
    return counts


def check(path):
    with pikepdf.open(path) as pdf:
        findings = scan(pdf)
    if findings:
        raise ValueError(f'Interactive/nonprinting objects remain: {findings}')
    return {'interactiveObjects': 0}


def parity(before, after, dpi=144, text_reference=None):
    with pymupdf.open(before) as a, pymupdf.open(after) as b, pymupdf.open(text_reference or before) as text_before:
        if len(a) != len(b):
            raise ValueError('Print export changed page count')
        changed, text_changed = [], []
        for i, (pa, pb) in enumerate(zip(a, b)):
            if pa.rect != pb.rect or pa.get_pixmap(dpi=dpi, alpha=False).samples != pb.get_pixmap(dpi=dpi, alpha=False).samples:
                changed.append(i + 1)
            if text_before[i].get_text() != pb.get_text():
                text_changed.append(i + 1)
        if changed or text_changed:
            raise ValueError(f'Appearance/text changed: raster pages {changed}; text pages {text_changed}')
        return {'pages': len(a), 'rasterDpi': dpi, 'rasterChangedPages': [], 'textChangedPages': []}


def export(src, dst, report=None, force=False):
    src, dst = Path(src).resolve(), Path(dst).resolve()
    if src == dst or (dst.exists() and not force):
        raise ValueError('Use a separate new PRINT path (or --force for an existing generated output)')
    dst.parent.mkdir(parents=True, exist_ok=True)
    with pikepdf.open(src) as pdf:
        counts = preflight(pdf)
    with tempfile.TemporaryDirectory(prefix='print-export-', dir=dst.parent) as tmp:
        tmp = Path(tmp)
        flat, clean = tmp / 'appearances.pdf', tmp / 'print.pdf'
        subprocess.run(['qpdf', '--flatten-annotations=print', str(src), str(flat)], check=True, capture_output=True)
        with pikepdf.open(flat) as pdf:
            for i, page in enumerate(pdf.pages, 1):
                remaining = list(page.obj.get('/Annots', []))
                if any(not invisible_link(a) for a in remaining):
                    raise ValueError(f'Page {i}: qpdf did not flatten an appearance; refusing removal')
                if '/Annots' in page.obj:
                    del page.obj['/Annots']
            for obj in dictionaries(pdf):
                for key in list(obj.keys()):
                    if str(key) in REMOVE:
                        del obj[key]
            if '/Names' in pdf.Root:
                del pdf.Root['/Names']
            pdf.save(clean)  # unreachable annotation/action objects are omitted
        check(clean)
        proof = parity(src, clean, text_reference=flat)
        fonts = subprocess.check_output(['pdffonts', str(clean)], text=True)
        rows = [re.search(r'\s(yes|no)\s+(yes|no)\s+(yes|no)\s+\d+\s+\d+\s*$', l) for l in fonts.splitlines()[2:] if l.strip()]
        if any(not m or m[1] != 'yes' for m in rows):
            raise ValueError('Print export contains an unembedded or unrecognized font row')
        subprocess.run(['qpdf', '--check', str(clean)], check=True, capture_output=True)
        os.replace(clean, dst)
    result = {'source': str(src), 'print': str(dst), **counts, **proof,
              'interactiveObjects': 0, 'embeddedFontRows': len(rows), 'qpdfClean': True,
              'sourceSHA256': hashlib.sha256(src.read_bytes()).hexdigest(),
              'printSHA256': hashlib.sha256(dst.read_bytes()).hexdigest()}
    if report:
        Path(report).write_text(json.dumps(result, indent=2) + '\n')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', nargs='?'); p.add_argument('output', nargs='?')
    p.add_argument('--check', metavar='PRINT_PDF'); p.add_argument('--report')
    p.add_argument('--force', action='store_true')
    a = p.parse_args()
    if a.check:
        result = check(a.check)
    elif a.input and a.output:
        result = export(a.input, a.output, a.report, a.force)
    else:
        p.error('Provide REVIEW.pdf PRINT.pdf, or --check PRINT.pdf')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
