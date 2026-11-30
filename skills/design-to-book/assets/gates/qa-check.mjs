// qa-check.mjs — zero-token text-layer QA for the built book PDF.
//
// Catches the defect classes that have actually shipped from this pipeline
// (2026-07-23 post-mortem): raw LaTeX/math, markdown artifacts, doubled
// captions, asterisk drop caps, untranslated French leakage, production tags,
// near-empty pages, visible footnote markup, encoding garbage.
//
// Usage:  node src/qa-check.mjs [path/to.pdf]     (default: out/The-Strength-Code.pdf)
// Exit 1 if any defects found. Costs no model tokens — pure pdftotext + rules.
// For a visual pass (layout/overlap/image issues) see PIPELINE.md → "QA".
import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const pdf = process.argv[2] || join(root, 'out', 'The-Strength-Code.pdf');
if (!existsSync(pdf)) { console.error(`no such pdf: ${pdf}`); process.exit(2); }

const pages = parseInt(
  execFileSync('pdfinfo', [pdf]).toString().match(/^Pages:\s+(\d+)/m)[1], 10);

// [name, regex, why]
const RULES = [
  ['latex',        /\\text\{|\\begin\{|\\end\{|\\phantom|\\frac|&=|\$\$/, 'raw LaTeX/math survived translation'],
  ['inline-math',  /\$[-+]?\d[^$\n]{0,40}\$(?!\d)|\d\$\s?[-+=]/, 'inline $…$ math remnant'],
  ['md-artifact',  /!\[|\]\(|^#{1,4} |\| *---|\*\*[A-Za-z]/m, 'raw markdown leaked into typeset text'],
  ['comment',      /<!--/, 'HTML comment visible'],
  ['capture-tag',  /capture p\d|· capture/, 'production caption tag'],
  ['footnote-raw', /\[\^\w+\]/, 'unrendered footnote marker'],
  ['french-leak',  /CHAPITRE|ÉPREUVES|FILLETTES|COTATION/, 'untranslated French block'],
  ['asterisk-cap', /^\s*[*✱]\s*$/m, 'stray asterisk (drop-cap bug)'],
  ['encoding',     /[��]|[ぁ-んァ-ヶ一-龯]/, 'encoding garbage / CJK in Latin text'],
  ['frontispiece', /Frontispiece/, 'frontispiece should be cut'],
];

const defects = [];
let prevLines = [];
for (let p = 1; p <= pages; p++) {
  const text = execFileSync('pdftotext', ['-f', String(p), '-l', String(p), pdf, '-'])
    .toString();
  for (const [name, re, why] of RULES) {
    const m = text.match(re);
    if (!m) continue;
    // the chapter-opener asterism renders as a lone "*" line beside a "* *"
    // line — a legitimate ornament, not the drop-cap bug
    if (name === 'asterisk-cap' && /\*\s*\*/.test(text)) continue;
    defects.push({ page: p, rule: name, why, sample: m[0].slice(0, 40) });
  }
  // doubled consecutive near-identical lines (caption duplication class)
  const lines = text.split('\n').map((l) => l.trim()).filter((l) => l.length > 12);
  for (let i = 1; i < lines.length; i++) {
    const a = lines[i - 1].toLowerCase().replace(/[^a-z0-9]/g, '');
    const b = lines[i].toLowerCase().replace(/[^a-z0-9]/g, '');
    // short repeated lines are usually legitimate repeated table row labels
    // ("Throw for distance", "Swim") — only long duplicates indicate the
    // caption-duplication defect class
    if (a && a === b && a.length > 28) defects.push({ page: p, rule: 'doubled-line', why: 'caption/paragraph duplicated', sample: lines[i].slice(0, 40) });
  }
  // near-empty page (not necessarily wrong — openers/plates — but worth eyes)
  const words = text.split(/\s+/).filter(Boolean).length;
  if (words < 8 && p > 2 && p < pages - 1) defects.push({ page: p, rule: 'near-empty', why: `only ${words} words`, sample: '' });
  prevLines = lines;
}

if (!defects.length) {
  console.log(`QA CLEAN — ${pages} pages, 0 defects.`);
  process.exit(0);
}
console.log(`QA: ${defects.length} defect(s) across ${pages} pages\n`);
for (const d of defects) {
  console.log(`  p${String(d.page).padStart(3)}  [${d.rule}] ${d.why}${d.sample ? ` — "${d.sample}"` : ''}`);
}
process.exit(1);
