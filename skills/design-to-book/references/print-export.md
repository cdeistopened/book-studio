# Separate linked review and print exports

Default: keep a linked review/digital PDF and upload a separately named `*-PRINT.pdf` to
KDP. Semantic endnote numbers and note text are printed content. Links, destinations,
forms, actions, bookmarks, and review metadata are not required for print.

Use `assets/print-export.py REVIEW.pdf PRINT.pdf --report export.json`. Install the Python
dependencies from `assets/print-export-requirements.txt`; qpdf and Poppler/pdffonts must be
on PATH. Vendor this helper and requirements in a standalone book project rather than
requiring an unversioned temporary script. The helper never overwrites its input and only
replaces an existing output with `--force`.

The export first validates annotation appearances. Explicitly printable supported marks
with valid appearances are flattened with qpdf; invisible borderless links are removed.
Nonprinting review comments, hidden marks, missing/stale appearances, unknown annotations,
and optional-content/layer controls are rejected for resolution in the source application.
Do not burn review comments into a book automatically. Do not remove a visible mark merely
to silence a warning. After flattening, navigation/actions are removed with pikepdf, and a
separate structural gate verifies the saved PDF. The original remains the digital copy.

The export must pass: zero interactive leftovers; same pages/geometry; exact all-page
raster parity at 144 dpi; same flattened-appearance text; embedded fonts; qpdf clean. Raster
comparison is a verification step, not the output method: the print PDF retains original
vector text and page content. This helper is not PDF/X conversion, color management, or a
general transparency flattener. Resolve transparent layers in the source application.

Sources checked for the 30 October 2026 Ten Commitments correction:
- KDP, [Fix Paperback and Hardcover Formatting Issues](https://kdp.amazon.com/en_US/help/topic/G202145060):
  comments, forms, and other nonprinting objects may be removed; flatten transparent objects
  and layers in the source application.
- qpdf [annotation flattening issue 1039](https://github.com/qpdf/qpdf/issues/1039): annotation
  flattening does not remove Links without appearance streams. An explicit removal and
  post-export inspection step is required.

Observed case: KDP retained all 26 superscripts and all printed glyphs while removing 52
link annotations from the 198-page interior. Separate print export prevents those known
interactive objects reaching KDP; the live preview still decides whether other notices exist.

## Runtime setup

Use Python 3.10 or newer; this export was verified with Python 3.12. The macOS system
Python 3.9 is not the assumed runtime. Prefer a project-local virtual environment; no global
Python changes are needed:

```bash
/path/to/python3.12 -m venv .venv-print
.venv-print/bin/python -m pip install -r <skill>/assets/print-export-requirements.txt
source .venv-print/bin/activate
python <skill>/assets/print-export.py REVIEW.pdf PRINT.pdf --report export.json
bash <skill>/assets/gates/run-gates.sh PRINT.pdf manuscript.md [book geometry options]
```

For a book that vendors the helper under `src/`, install from
`src/print-export-requirements.txt` and run its Node build with
`BOOK_PYTHON="$PWD/.venv-print/bin/python" node src/production.mjs`.
The gate battery invokes `python3` from PATH, so activate that same environment first.
