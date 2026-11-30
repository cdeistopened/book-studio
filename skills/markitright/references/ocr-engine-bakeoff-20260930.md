# OCR engine findings for period print (30 Sep 2026)

Benchmark on the April 1937 *Guildsman* (15 pages, two-column 1930s letterpress), 33 hard spots on four pages, judged **blind against the scan**.

## What held

| Model, mode | Right of 33 | $ per page |
|---|---|---|
| Gemini 3.8 Flash, one page image per call | 32 | 0.021 |
| Gemini 2.5 Pro / 3.1 Pro, per page | 31 | 0.029 / 0.056 |
| Gemini 2.5 Flash, per page | 30 | 0.006 |
| Luna (gpt-5.6-luna via Codex), per page | 21 to 24 | ~0.002 (plan) |
| Gemini 2.5 Flash-Lite, per page | 20 to 22 | ~0.0005 |
| Gemini 3.8 Flash, whole PDF in one call | 13 | |

## Rules that follow

1. **Never trust a referee from a contestant's family.** A Luna referee scored Luna 30/33 and Gemini 24; blind, it was the reverse. Luna silently emends ("that", "one", "correlated" for printed "corelated") and a Luna judge credits emendation.
2. **One page per call.** Whole-PDF calls paraphrase and drop lines.
3. **Same-model reruns are useless for diffing.** Temperature 0 reruns are token-identical; at 0.7 the errors are still correlated (both "fix" "$1:50" to "$1.50"). A diff only catches errors when the two runs come from *different* model families.
4. **A zoomed-crop checker is nearly free and works:** locate the disputed words with `tesseract <img> stdout tsv`, crop two lines at 2x, ask Flash-Lite which reading is printed (about $0.00005 per dispute; 3/3 real, 8/14 synthetic; Flash 12/14).
5. **Default pipeline:** Gemini 3.8 Flash per page (batch API should roughly halve cost; untested). For print-bound work, add a run from a different family (Luna) and crop-check only the disagreements.
6. **Tesseract** (free) is for search only: 75 to 84% word agreement with the vision models.
7. Gemini can refuse well-known texts (RECITATION block, seen on *A Living Wage*); none on the Guildsman.

Sample size is small (33 spots, one scan); the Gemini models are effectively tied, only the gap to Luna is clear.

## Price-accuracy sweep, 11 models (30 Sep, bakeoff-4)

Right of 33 and $ per page: 2.5 Flash-Lite 20, $0.0005 · 3.1 Flash-Lite 28, $0.0018 · 3.5 Flash-Lite 29, $0.0027 · **2.5 Flash 30, $0.0061** · 3.7 Flash 31, $0.0133 · 3.8 Flash 32, $0.0209 · 3.6 Flash 31, $0.0253 · 2.5 Pro 31, $0.0292 · 3.1 Pro 31, $0.056 · 3 Flash preview 30, $0.0589 · 3.5 Flash 29, $0.1069.
Frontier: the Flash-Lites, 2.5 Flash, 3.7 Flash, 3.8 Flash. The 3.6/3.7/3.8 Flash prices are promotional to 31 Dec 2026 and double after. 3.x Flash thinking is billed as output and varies (3.5 Flash once used 30.7K thinking tokens on one page). The 2.5 models use 258 image tokens per page vs 1,102 on 3.x; media_resolution is untested.
