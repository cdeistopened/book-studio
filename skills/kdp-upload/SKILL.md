---
name: kdp-upload
description: Drive Amazon KDP paperback setup from Claude — trim size, manuscript/cover
  upload, AI-content disclosure, Print Previewer, pricing. Use for uploading/updating
  a KDP book, changing trim size, replacing files, or the AI disclosure. Includes
  file-picker workaround.
argument-hint: '[title or KDP draft URL]'
---

# KDP Upload

Driving KDP's paperback setup from an agent. Written 2026-07-26 against the *new-look* Content and Rights & Pricing pages, from a real run: Cross & Plough Vol. II No. 4, 8.5×11 → 7.44×9.69.

**Publishing is an outward-facing, irreversible act.** Get explicit permission in chat before clicking *Publish Your Paperback Book*, and never sign in on the user's behalf. Everything up to that button is a reversible draft — set it all up, then stop and ask.

## Before you touch the browser

Verify the files first. KDP's own quality review rejects for margins, bleed, spine text, and barcode overlap, and a rejection costs days. If the project has gates (`verify_interior.py` / `verify_cover.py` in Cross & Plough), run them and only proceed on PASS.

The two failure modes that actually bite:

- **Interior margins.** KDP for 24–150pp, no bleed: gutter ≥ 0.375in, outer/top/bottom ≥ 0.25in. The gutter alternates — recto binds left, verso binds right — so apply parity per page or half the book measures wrong.
- **Long-book margin tiers.** Never reuse the 24–150-page gutter for a collected volume. Read KDP's current tier from the configured page count and paper stock, then re-run the bound-volume proof. The 424-page Cross & Plough groundwood build required a **0.625in gutter (187.5px at 300 dpi)**; six verso leaves that passed their issue-sized proofs missed the bound-volume limit by only 2–3 pixels.
- **Back-cover barcode.** KDP overprints a barcode with a **white box background** in the lower-right of the back cover. Measured off KDP's own render: **1.967 × 1.170in, inset 0.268in, top edge 1.438in above the bottom trim.** So back-cover text must clear the bottom trim by ~1.45in — and clearing it by a hair is not enough, because the review checks this by hand. Aim for ≥1.55in.

## Which browser

The in-app Browser pane (`mcp__Claude_Browser__*`) usually already carries the user's KDP session — try it before asking them to fix the Chrome extension.

Check the active browser tool's documented capabilities before choosing an upload method. Codex's browser supported a file chooser in the Hildegard test: register `waitForEvent('filechooser')` before clicking Upload, then use the returned chooser's `setFiles([absolutePath])`. Use this when supported. If a hidden-input click does not open the chooser, inspect fresh UI state and click the visible upload control through the supported native accessibility API.

The older Claude Browser pane lacked that capability; the fallback below is specific to tools that permit page mutation. Do not use it through a read-only evaluation API.

## Uploading a file without a file picker

Legacy fallback only, when the active tool permits this method: serve the file locally with CORS, then attach it in-page via `DataTransfer`. Chrome treats `http://127.0.0.1` as a trustworthy origin, so an HTTPS page may fetch from it without mixed-content blocking.

```python
# serve_cors.py — run from the directory holding the PDFs
import http.server, socketserver
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin','*')
        super().end_headers()
socketserver.TCPServer.allow_reuse_address=True
socketserver.TCPServer(("127.0.0.1",8777),H).serve_forever()
```

Then, via `javascript_tool` (input 0 is the manuscript, input 1 is the cover):

```js
(async function(){
  const inp=[...document.querySelectorAll('input[type=file]')][1];
  const name='BOOK-COVER.pdf';
  const b=await (await fetch('http://127.0.0.1:8777/'+name)).blob();
  const dt=new DataTransfer(); dt.items.add(new File([b],name,{type:'application/pdf'}));
  inp.files=dt.files;
  inp.dispatchEvent(new Event('input',{bubbles:true}));
  inp.dispatchEvent(new Event('change',{bubbles:true}));
  return inp.files[0].name+' '+inp.files[0].size;
})()
```

Confirm it actually uploaded — the "uploaded successfully!" banner may be left over from the *previous* file. Check `read_network_requests` for `generate-asset-upload-url` and `save-draft` returning 200, and check that the displayed filename changed. Then wait out "Processing your file…" (30–60s for a 16MB interior).

## Page-by-page

### Paperback runs: lessons from the CLM set (2026-08-04)

Use this checklist for a multi-title paperback batch. Treat each title as its own state
machine; a file-upload success banner is not a Previewer pass.

1. **Record the exact local artifacts before opening KDP.** Keep the interior and cover
   paths, measured page count, paper stock, trim, bleed, finish, and current PDF checks in
   the session handoff. For a sibling set, calculate every spine from the same paper-stock
   constant. Cream stock is `pages × 0.0025in`; do not reuse the white-paper constant.
2. **Repair malformed PDFs before retrying.** If KDP rejects a known-good PDF during
   processing and `qpdf --check` reports an object-count warning, make a repaired copy with
   `qpdf --object-streams=disable input.pdf repaired.pdf`, re-run `qpdf --check`, and upload
   the repaired copy. Never overwrite the source artifact silently.
3. **Verify print options before every upload.** The new-look page can retain a prior
   selection. Read back ink/paper, trim, bleed, and finish after the click; do not infer
   them from the cover or from a previous title.
4. **Re-tick the AI attestation after either file changes.** KDP re-arms the confirmation
   checkbox after a new interior or cover, even when the disclosure values themselves
   persist. Save the exact disclosure values in the handoff.
5. **Previewer is the gate.** Launch it at ≥1200×600, inspect the complete issue list, and
   distinguish blocking `ERROR` items from review-only notices. A review notice can be
   acceptable after visual inspection; an ERROR cannot. Save only after Approve returns to
   the content page, and record the “saved as a draft” alert.
6. **For named plate pages, margins must mirror by parity.** A fixed left gutter on an
   `@page plate` rule is wrong for verso pages. Use a symmetric base margin plus explicit
   `@page plate:left` / `@page plate:right` rules, then preview the first flagged verso and
   recto. KDP's “image/object outside margins” often identifies a real parity error, not a
   harmless plate warning.
7. **Do not trust a draft URL as completion.** Classify each title as `draft saved`,
   `files uploaded / processing`, `Previewer approved`, or `blocked`. Keep unresolved
   visual questions (for example, excessive bottom air on a facing spread) in the handoff
   rather than approving them by momentum.
8. **Do not publish as part of the batch.** Save as Draft, leave price and publication
   submission for an explicit final decision, and preserve rights gates (for example, a
   title that must remain draft until a future date).

### Details
Title, subtitle, author, description, categories, keywords, publication date. Series name and **book number** live here. No AI question on this page.

### Content — where the work is
Order matters: **set print options before uploading files.**

1. **ISBN** — a free KDP ISBN, once assigned, stays with the title.
2. **Ink and paper** — select by the visible ink/paper label and read back the checked option. Do not infer a label from a remembered ID: in the 2026-10-19 Hildegard test, `ink-paper-COLOR_WHITE` meant Standard color and `ink-paper-COLOR_COLOR` meant Premium color, contrary to the handoff. **Check this against the spine width the cover was built for** — a cover built on KDP's white-paper constant (0.002252 in/page) is wrong if the draft is set to groundwood.
3. **Bleed** — `bleed-no` / `bleed-yes`. A no-bleed interior on a "Bleed" draft will mis-scale.
4. **Trim size** — a custom combobox (`role="combobox"`, id like `select--ra-`), not a `<select>`. It genuinely fights automation:

   **Hard gate:** setting the PDF or cover dimensions does not set KDP's trim. After choosing a listed or custom trim, read the rendered selection back from the page before uploading either file. For Cross & Plough annual and complete volumes the value is **6.69 × 9.61 inches**, not 6 × 9 and not 7 × 10. A missed trim selection can make sound files look undersized and trigger a pageful of false preview errors.
   - `scrollIntoView`, then click it with `computer` at its viewport centre.
   - **Do not screenshot while it is open** — that closes it. Enumerate with JS instead: `document.querySelectorAll('[role="option"]')` gives text + coordinates.
   - Click the option by coordinate, then read back `#select--ra--value` to confirm.
   - Trim size is editable while the book is a **draft**. After publication it is locked and needs a new edition, so check draft-vs-live before promising a size change.
5. **Manuscript**, then **Cover** (see upload methods above).
6. **AI-Generated Content** — see below.
7. **Launch Previewer**, approve, then **Save and Continue**.

### The AI-Generated Content disclosure

KDP defaults this to **No**. If AI was used, it must be changed — this is an attestation, so answer from facts and report exactly what was submitted.

`input[name="has-ai-content"][value="yes"]` reveals three graded dropdowns:

- **Texts / Translations**: None · Some sections, minimal or no editing · Some sections, extensive editing · Entire work, minimal or no editing · Entire work, extensive editing
- **Images**: None · One or a few AI-generated images (minimal / extensive) · Many AI-generated images (minimal / extensive)

Then a **required free-text field per category naming the tools** ("Enter at least one AI tool…"), and a checkbox **"By clicking this, I confirm that my answers are accurate."**

Notes from the real run:
- The tool fields only appear after a category is set to something other than None, and are *required* — the page blocks until filled.
- The confirmation checkbox **re-arms every time you upload a new manuscript or cover**. Re-tick it after any re-upload.
- Its `aria-checked` reads stale immediately after `.click()`; re-query before concluding it failed.
- Element ids (`select--rk-`, `input--rq-`, …) are **regenerated on every page load**. Never cache them across a reload — re-discover by placeholder (`e.g. ChatGPT`, `e.g. DALL-E`) or by dropdown order.
- The answers persist server-side across reloads even though the ids change.

For a scanned-facsimile reissue, the honest shape is usually: Texts *some sections* (the modern editorial apparatus, not the historical text), Images *many, extensive editing* (every page rendered by an image model), Translations *None* (a reproduced historical translation is not AI).

### Print Previewer
- Requires a viewport of at least **1200×600** — `resize_window` to 1400×900 first, or you get a "browser window is too small" dialog.
- Opens in the same tab; the *Approve* control is a legacy Amazon widget, not a `<button>`. Find `span.a-button-text` with text "Approve", then click `closest('.a-button').querySelector('input')`.
- **Best verification trick:** the previewer exposes `KDP_PRINT_COVER_PREVIEW` (an `<img>`) and a *Download a PDF proof* link, both signed S3 URLs. Pull the cover preview with `curl` and measure it locally — this is KDP's own render **with the barcode drawn**, and it is the only way to prove the barcode misses the text.
  - When measuring, note the barcode box has a **dark border**. Detecting the white interior and measuring "ink immediately above" returns ~1px every time, which looks like a collision and is an artifact. Back off a few pixels above the box before searching for text.

### Rights & Pricing
- Territories (`worldwide-rights` / `individual-territories`), then list price per marketplace (`price-input-usd`, `-gbp`, `-eur`, …). Setting USD auto-converts the rest.
- **Printing cost is not the $1.00 + $0.012/page formula** for short books. A 26pp B&W white-paper book at 7.44×9.69 costs **$2.84**, not $1.31. Read the number KDP shows rather than computing it. At $9.99 that is a $3.15 royalty, not $4.71.
- Expanded Distribution is unavailable on some trim/interior combinations and simply shows a "must meet our current requirements" notice.
- Buttons: *Save as Draft* and *Publish Your Paperback Book*. **Stop at Save as Draft and get the go-ahead.**

## Setting values on this React app

Radios and the custom checkbox take `.click()`. Text inputs need the native setter or React ignores them:

```js
const s=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;
s.call(el, '9.99');
el.dispatchEvent(new Event('input',{bubbles:true}));
el.dispatchEvent(new Event('change',{bubbles:true}));
el.dispatchEvent(new Event('blur',{bubbles:true}));
```

## Gotchas, collected

| Symptom | Cause |
|---|---|
| "uploaded successfully!" but nothing changed | Stale banner from the previous file — check the filename and the network calls |
| AI answers vanish after a reload | They didn't; the element ids changed. Re-query |
| Confirmation checkbox unticked again | Any new manuscript/cover re-arms it |
| Trim dropdown closes when inspected | Screenshotting closes it. Use JS to enumerate |
| Previewer refuses to open | Viewport under 1200×600 |
| Page-range field changes but the spread does not | Enter may not commit navigation; try Tab/blur or thumbnails, then verify the displayed spread before capturing evidence |
| Barcode "overlaps" by ~1px in your measurement | You measured the box's own border |
| Spine width disagrees with the Cover Calculator | Paper type is groundwood/cream, not white |
| "Processing your file…" never clears | The UI hangs; the upload already finished. Reload the content page for true server state |

## Upload the file you think you're uploading

Before each upload, write the SHA-256 of every file you will send, its page count read from the PDF itself, and which cover art it carries, into the package README; after upload, compare against what KDP shows. On the Peat book (Nov 2026) a file named `…-370pp.pdf` was really a 348-page build, and the first proof was requested on the old-tiger cover. Request a proof only after the interior and the cover in the draft are both the current ones. A proof checkout window is 24 hours; tell Charlie the deadline when you request it.

## Changing the page count changes the cover

Spine width is a function of page count (white paper: 0.002252 in/page). Drop a book from 26pp to 24pp and the spine goes 0.0586 → 0.0540 and the whole wrap narrows 15.190 → 15.183 in. **Rebuild and re-upload the cover in the same pass**, or KDP is matching a 24pp block to a 26pp wrap.

KDP re-processes the cover on its own when the page count moves, which looks like your new cover uploaded when it didn't. Re-upload it explicitly and check the byte size.

## Page order is not free — parity first

Two constraints fight each other in a short book, and the previewer pairs pages as (even | odd), with page 1 a lone recto:

- **A facsimile's folios must start on a recto.** Shift them by one and every original spread breaks: the cover ends up facing page 2, two sides of the same leaf that no reader ever saw together. So front matter must be an **even** count.
- That forces back matter to **start on a recto** — so a two-page back matter lands on (odd, even) and is split across two spreads, never facing.

The consequence worth knowing before promising a layout: with an even front matter and an even folio count, **two back-matter pages cannot face each other** unless you add a page.

**The fix is a blank leaf, not a redesign.** Insert one blank before the apparatus whenever the running count would land the first back-matter page on a recto. It costs one or two pages, it is what a book does anyway at a section break, and it is far cheaper than reordering content or breaking folio parity. Ask before assuming blanks are unacceptable — they usually aren't.
