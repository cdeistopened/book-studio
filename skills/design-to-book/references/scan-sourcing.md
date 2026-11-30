# Sourcing pages from a scan — never screenshot

Validated 2026-07-26 on `poultryarchitect00fisk` (archive.org). Every endpoint below was confirmed returning HTTP 200 with real bytes.

## The rule

**Do not screenshot a PDF viewer to capture pages.** Permission is usually not the issue on public-domain material; **resolution is.**

A KDP full-page plate at 5×8 needs **1,500 × 2,400 px** (300 DPI). A browser screenshot gives you roughly the viewport — about 1,000 × 1,300 at best — and those pixels have already been through the viewer's downscale and re-compression. That loss is unrecoverable, and on a period reprint the plates *are* the visual argument for the edition.

## Route 1 — archive.org (best; most library scans are mirrored here)

Find the identifier, then hit the file endpoints directly. **Use `curl -L`** — archive.org redirects to a storage node, and without following it you get a silent **0-byte file** that looks like "no text layer exists." This exact mistake produced a wrong conclusion mid-session before it was caught.

```bash
ID=poultryarchitect00fisk

# OCR text layer — verified 206 KB of clean text
curl -sL "https://archive.org/download/$ID/${ID}_djvu.txt" -o text.txt

# every page at full resolution (master JP2s) — 61.7 MB for 156 pages
curl -sL "https://archive.org/download/$ID/${ID}_jp2.zip" -o pages.zip

# ONE page at full resolution, no zip needed — n<N> is 0-indexed, w<PX> sets width
curl -sL "https://archive.org/download/$ID/page/n30_w1200.jpg" -o page31.jpg

# what formats exist at all
curl -s "https://archive.org/metadata/$ID" | python3 -m json.tool | grep -A1 '"format"'
```

Finding the identifier by publisher, unauthenticated, one call:

```bash
curl -s 'https://archive.org/advancedsearch.php?q=publisher%3A%28%22orange+judd%22%29+AND+mediatype%3Atexts&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=year&fl%5B%5D=downloads&sort%5B%5D=downloads+desc&rows=100&output=json'
```

The `format` field listing `DjVuTXT` is **not** proof the text layer has content — fetch it and check the byte count before believing it.

## Route 2 — the holding library's IIIF endpoint

For items that exist only at a university (Cornell CHLA, Gallica, Bavarian State Library), the platform is usually IIIF-capable. The manifest yields full-resolution tiles through a documented API rather than by scraping pixels off a viewer. Get the manifest URL from the item page, then pull `full/max/0/default.jpg` per canvas.

## Route 3 — you only ever have the PDF

```bash
pdfimages -all book.pdf out/page   # extracts the EMBEDDED raster at native resolution, losslessly
pdfimages -list book.pdf           # inspect DPI per image first
```

This recovers the original 300–600 DPI master that the viewer was downscaling for display.

## Why this doesn't contradict `markitright`

`markitright`'s core principle is *"screenshot regions, don't extract bytes"* — and that is correct **for figures inside digital-born PDFs**, where axis labels, legends, and captions are drawn *on top of* the embedded image, so raw byte extraction silently drops them.

A **scanned page** is the opposite case: the embedded raster *is* the whole page, nothing is drawn over it, and `pdfimages` returns the master. Route by source type, not by habit.
