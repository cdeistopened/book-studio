# Requirements & API keys

book-studio is deliberately **mostly local**. The layout engine (interiors, facsimiles, cover wraps) is CSS + headless Chrome — no cloud service, no per-page cost. API keys are only needed for the *optional* image-generation and OCR lanes.

## System dependencies (all lanes)

These are command-line tools the skills shell out to. Install once:

| Tool | Used by | Install (macOS) |
|---|---|---|
| **Headless Chrome / Chromium** | every layout skill (renders HTML→PDF) | Google Chrome, or `npx playwright install chromium` |
| **Playwright (`playwright-core`)** | `design-to-book`, `kdp-cover-wrap` | `npm install playwright-core` |
| **Poppler** (`pdftoppm`, `pdfunite`, `pdffonts`, `pdfimages`, `pdftotext`) | interior/facsimile assembly + gates | `brew install poppler` |
| **qpdf** | PDF structure checks & repair before KDP upload | `brew install qpdf` |
| **pandoc** | `.docx` / markdown ↔ `.icml` conversion (`design-to-idml`) | `brew install pandoc` |
| **Python 3** + **Pillow**, **NumPy**, **pikepdf**, **fontTools**, **PyMuPDF** | measurement, `TrimBox`/`BleedBox`, print finishing, font subsetting | `pip install pillow numpy pikepdf fonttools pymupdf` |
| **Node.js** | the `.mjs` build, pagination, and DOM gate scripts | `brew install node` |
| **LanguageTool** + **Vale** *(optional)* | deterministic spelling/grammar/style lint (`manuscript-finisher`) | `brew install languagetool vale` |

No API key is needed for **design-to-book**, **design-to-idml**, **css-facsimile**, **kdp-cover-wrap** (HTML/CSS layout), **manuscript-finisher**, **book-workshop**, **kdp-upload**, or **spin-design**. That is the point: a full book interior, editable IDML, and cover wrap can be produced with zero cloud API spend.

## API keys (optional lanes only)

Set these as environment variables. A skill that needs one will say so; if it's unset, that lane is simply unavailable.

| Key | Needed by | For |
|---|---|---|
| `OPENAI_API_KEY` | **facsimile-edition**, **kdp-cover-wrap** (art option), **cover-concept** | `gpt-image` — regenerating scanned pages as clean art, and generating cover concept imagery |
| `GEMINI_API_KEY` | **markitright** | vision OCR: PDF → clean, figure-preserving markdown |
| **Codex CLI** *(optional)* | **print-reimpression**, **facsimile-edition** | local image restoration via built-in `image_gen` (`scripts/reink.sh`) |
| `DATAFORSEO_LOGIN` / `DATAFORSEO_PASSWORD` / `APIFY_TOKEN` | **niche-scout** | Amazon keyword search volume and BSR scraping |

Notes:
- **cover-concept / kdp-cover-wrap** can also use "nano-banana" (Gemini image models) — same `GEMINI_API_KEY`, or the OpenAI path. Either works; pick what you have.
- The image lanes are *escalations*, not the default. For a text-only book you never touch them.
- If you run inside Claude Code, model reasoning (drafting, proofing, judgment) goes through the harness — no separate `ANTHROPIC_API_KEY` required for those skills.

## Fonts

The layout skills reference self-hosted web fonts (e.g. Cardo, Libre Caslon Text, Cormorant Garamond) as local `.woff2` files. Swap in whatever licensed faces your book needs — the CSS is yours to edit. Google Fonts' open licenses cover the defaults.
