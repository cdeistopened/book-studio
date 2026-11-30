// galley.mjs — measure the interior as ONE continuous, unpaginated galley in
// Chrome at the exact Paged.js column width, so the solver can plan page breaks
// from real line counts instead of discovering them page by page.
//
// The flow is cloned once per tracking variant (normal, tt, lo, TT, LO); every
// clone sets data-fix on all paragraphs and list items, and every block is
// measured in every clone: top/bottom (px, relative to the clone), the top of
// each text line, and whether each line ends in a hyphenated word (a page may
// never turn on a hyphen). Non-paragraph blocks are measured once.
//
// Validated 2026-09-22 on The 10 Commitments: 885/885 unsplit paragraphs have
// the same line count and height in the galley as in the Paged.js DOM once the
// galley is set at the un-rounded column width (428.15625px, not 428).

// Enumerates the flow into a linear block list, stamps data-eid on each block
// element, and returns the block metadata (kinds, list membership, flags).
export const ENUMERATE_JS = `(() => {
  const flow = document.querySelector('.flow');
  const blocks = []; let n = 0; let listN = 0;
  const push = (el, kind, extra = {}) => { const eid = 'e' + (++n); el.setAttribute('data-eid', eid);
    blocks.push({ eid, kind, tag: el.tagName.toLowerCase(), pid: el.dataset.pid || null, ...extra }); };
  const bodyChildren = (container) => {
    for (const ch of container.children) {
      const t = ch.tagName;
      if (t === 'P') push(ch, 'p', { splittable: true, dropcap: ch.classList.contains('dropcap') });
      else if (/^H[1-6]$/.test(t)) push(ch, 'head');
      else if (t === 'OL' || t === 'UL') { const items = [...ch.children].filter((c) => c.tagName === 'LI'); const id = 'L' + (++listN);
        items.forEach((li, i) => push(li, 'li', { splittable: true, list: { id, idx: i, len: items.length } })); }
      else if (t === 'DL') { const items = [...ch.children]; const id = 'L' + (++listN);
        items.forEach((it, i) => push(it, 'item', { list: { id, idx: i, len: items.length } })); }
      else if (t === 'HR') push(ch, 'hr');
      else if (t === 'BLOCKQUOTE') push(ch, 'quote');
      else if (ch.classList.contains('ch-runhead-src')) continue;
      else push(ch, 'atomic');
    }
  };
  for (const sec of flow.children) {
    for (const ch of sec.children) {
      if (ch.classList.contains('chapter-open') || ch.classList.contains('bm-open')) push(ch, 'opener', { chapterStart: true });
      else if (ch.classList.contains('ch-runhead-src')) continue;
      else if (ch.classList.contains('body') || ch.classList.contains('bm-body')) bodyChildren(ch);
      else push(ch, 'atomic');
    }
  }
  return blocks;
})()`;

// Builds one hidden clone of the flow per variant (the original flow is the
// normal variant) and measures every block in each. Returns { lh, variants:[ {eid: {...}} ] }.
export const MEASURE_JS = `(variants, snapUnits) => {
  const flow = document.querySelector('.flow');
  const textRects = (el) => { const out = []; const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const r = document.createRange(); let n; while ((n = w.nextNode())) { if (!n.textContent.trim() || (n.parentNode.classList && n.parentNode.classList.contains('dc'))) continue;
      r.selectNodeContents(n); for (const b of r.getClientRects()) if (b.height > 3 && b.width > 0.5) out.push(b); } return out; };
  const lineTops = (el) => { const m = new Map(); for (const b of textRects(el)) { const k = Math.round(b.top / 3); if (!m.has(k)) m.set(k, b.top); }
    return [...m.values()].sort((a, b) => a - b); };
  // per-line: does the line end with a word that continues (hyphenated) on the next line?
  const hyphenEnds = (el, tops) => {
    if (tops.length < 2) return tops.map(() => false);
    const lineOf = (y) => { let best = 0, bd = 1e9; tops.forEach((t, i) => { const d = Math.abs(t - y); if (d < bd) { bd = d; best = i; } }); return best; };
    const hy = tops.map(() => false);
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let node; const r = document.createRange();
    while ((node = w.nextNode())) { const s = node.textContent; const re = /\\S+/g; let m;
      while ((m = re.exec(s))) { r.setStart(node, m.index); r.setEnd(node, m.index + m[0].length);
        const rects = [...r.getClientRects()].filter((b) => b.height > 3 && b.width > 0.5); if (rects.length < 2) continue;
        const ls = new Set(rects.map((b) => lineOf(b.top))); if (ls.size > 1) { const a = Math.min(...ls); hy[a] = true; } } }
    return hy;
  };
  const measureIn = (root, wantLines) => {
    const base = root.getBoundingClientRect().top; const out = {};
    for (const el of root.querySelectorAll('[data-eid]')) {
      const r = el.getBoundingClientRect(); const rec = { top: r.top - base, bottom: r.bottom - base, h: r.height };
      // line tops normalised to LINE-BOX tops (line 0 = block top): glyph rects sit
      // a half-leading below the line box, so subtracting tops[0] makes lines[k] the
      // exact height of the first k lines and h - lines[k] the exact tail height.
      const tops = lineTops(el); rec.n = tops.length; rec.lines = tops.map((t) => t - (tops.length ? tops[0] : r.top));
      if (el.classList.contains('kp')) rec.hyph = [...el.querySelectorAll('.ln')].map((s) => s.hasAttribute('data-hy'));
      else if (wantLines(el) && tops.length >= 4) rec.hyph = hyphenEnds(el, tops);
      out[el.dataset.eid] = rec;
    }
    return out;
  };
  const isVar = (el) => el.tagName === 'P' || el.tagName === 'LI';
  // body leading = median line pitch over all paragraphs (measured, not read from CSS)
  const lhs = [];
  for (const p of flow.querySelectorAll('p[data-eid]')) { const t = lineTops(p); for (let i = 1; i < t.length; i++) lhs.push(t[i] - t[i - 1]); }
  lhs.sort((a, b) => a - b); const lh = lhs[Math.floor(lhs.length / 2)];
  // GRID SNAP. Chapter-opening furniture, epigraphs, scene breaks and lists are
  // never a multiple of the leading, so every line after them sits off the
  // baseline grid and the page ends a fraction of a line short. Each such UNIT
  // (an opener; a quote/hr/atomic block; a whole list) gets its trailing margin
  // moved to the nearest whole line (<= half a line either way, reported). Heads are
  // snapped in CSS instead (their top margin is dropped at a page top, so a
  // per-instance pad cannot serve both positions) — see the book's stylesheet.
  const snaps = [];
  if (snapUnits) {
    const all = [...flow.querySelectorAll('[data-eid]')];
    const kindOf = (el) => el.classList.contains('chapter-open') || el.classList.contains('bm-open') ? 'opener'
      : el.tagName === 'P' ? 'p' : el.tagName === 'LI' || el.classList.contains('pr-item') ? 'li' : /^H[1-6]$/.test(el.tagName) ? 'head' : 'unit';
    let i = 0;
    while (i < all.length) {
      const el = all[i]; const k = kindOf(el);
      if (k === 'p' || k === 'head') { i++; continue; }
      let last = el, j = i;
      if (k === 'li') { while (j + 1 < all.length && all[j + 1].parentElement === el.parentElement) j++; last = all[j]; }
      const next = all[j + 1]; const prev = all[i - 1];
      if (!next) break;
      const from = k === 'opener' || !prev ? el.getBoundingClientRect().top : prev.getBoundingClientRect().bottom;
      const adv = next.getBoundingClientRect().top - from;
      const r = adv - Math.floor(adv / lh + 1e-6) * lh;
      if (r > 0.5 && lh - r > 0.5) {
        const target = k === 'li' ? last.parentElement : last;          // a list pads its container
        const mb = parseFloat(getComputedStyle(target).marginBottom);
        // nearest grid line: up by (lh - r) or down by r, whichever is smaller — never below a zero margin
        let delta = (r <= lh / 2 && mb - r >= 0) ? -r : (lh - r);
        target.style.marginBottom = (mb + delta).toFixed(3) + 'px';
        snaps.push({ eid: el.dataset.eid, kind: k === 'li' ? 'list' : k, deltaPx: +delta.toFixed(2), deltaLines: +(delta / lh).toFixed(2) });
      }
      i = j + 1;
    }
  }
  const results = [];
  for (const v of variants) {
    let root = flow;
    if (v) { root = flow.cloneNode(true); root.querySelectorAll('[data-eid]').forEach((el) => { if (isVar(el)) el.setAttribute('data-fix', v); });
      root.querySelectorAll('.ch-runhead-src').forEach((e) => e.remove()); document.body.appendChild(root); }
    results.push(measureIn(root, isVar));
    if (v) root.remove();
  }
  return { lh, variants: results, snaps };
}`;

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { COMPOSE_JS, DEFAULT_COMPOSE } from './compose.mjs';
const HYPHEN_BUNDLE = () => readFileSync(join(dirname(fileURLToPath(import.meta.url)), 'vendor', 'hyphen-en-us.js'), 'utf8');

export const VARIANTS = ['', 'tt', 'lo', 'TT', 'LO'];
// Cost of setting a paragraph in each variant. ±1.2% tracking is below notice (1);
// ±2.5% is a visibly tighter/looser paragraph next to its neighbours, so it must
// pay for itself against a hole of ~1.7 lines (9 = 3 × 1.7²) — at 4 the solver
// reached for it against any hole over 1.2 lines (10 Commitments p.89, 2026-09-22).
export const VARIANT_COST = { '': 0, tt: 1, lo: 1, TT: 9, LO: 9 };

// Galley document: same fonts + CSS as production, no Paged.js, body pinned to the
// column width. `head` is the <style>/<link> markup; `flow` is the interior body.
export function galleyHtml({ head, flow, width, lang = 'en' }) {
  return `<!DOCTYPE html>
<html lang="${lang}"><head><meta charset="utf-8"><title>galley</title>
${head}
<style>html,body{width:${width}px;margin:0;padding:0;background:#fff;} .flow{width:${width}px;}</style>
</head><body>${flow}</body></html>`;
}

// Opens the galley in an already-launched Playwright browser and measures it.
// Leaves the page open (returned) so applyPlan can reuse the same DOM.
// `compose`: false | true | { ...DEFAULT_COMPOSE overrides }. When on, every justified
// paragraph is set by the Knuth–Plass composer (compose.mjs) BEFORE measuring, and its
// solver variants are the composer's \looseness settings (−1/+1 lines) instead of the
// tracking clones; uncomposed blocks (list items, lead-ins) keep the tracking variants.
export async function measureGalley(browser, galleyPath, { variants = VARIANTS, snapUnits = true, variantCost = VARIANT_COST, compose = false } = {}) {
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('galley pageerror:', e.message));
  await page.goto('file://' + galleyPath.replace(/ /g, '%20'));
  await page.evaluate('document.fonts.ready');
  const blocks = await page.evaluate(ENUMERATE_JS);
  let composer = null;
  if (compose) {
    await page.addScriptTag({ content: HYPHEN_BUNDLE() });
    const opts = { ...DEFAULT_COMPOSE, ...(compose === true ? {} : compose) };
    composer = await page.evaluate(`(${COMPOSE_JS})(${JSON.stringify(opts)})`);
    composer.entries = await page.evaluate('(() => { const o = {}; for (const [k, v] of Object.entries(window.__kp)) o[k] = { n: v.n, hyph: v.hyph, rs: v.rs, maxR: v.maxR, rung: v.rung, variants: Object.fromEntries(Object.entries(v.variants).map(([n, x]) => [n, { n: x.n, cost: x.cost, maxR: x.maxR, hyph: x.hyph, rs: x.rs, fix: x.fix || null }])) }; return o; })()');
  }
  const m = await page.evaluate(`(${MEASURE_JS})(${JSON.stringify(variants)}, ${snapUnits})`);
  const lh = m.lh;
  for (let i = 0; i < blocks.length; i++) {
    const b = blocks[i];
    b.v = variants.map((v, k) => {
      const rec = m.variants[k][b.eid] || m.variants[0][b.eid];
      return { name: v, cost: variantCost[v] ?? 0, h: rec.h, n: rec.n, lines: rec.lines, hyph: rec.hyph || null };
    });
    if (!b.splittable) b.v = [b.v[0]];
    const ce = composer && composer.entries[b.eid];
    if (ce) {
      // composed paragraph: the normal setting is what was measured; a looseness variant is
      // the same block with ±1 line, so its height is h ± lh and its line tops extend the
      // measured pitch — no clone needed, and the render cannot differ (the lines are pre-set)
      const v0 = b.v[0]; const n0 = v0.n;
      if (n0 !== ce.n) console.warn(`composer: ${b.eid} composed ${ce.n} lines but measured ${n0}`);
      const pitch = n0 > 1 ? v0.lines[n0 - 1] / (n0 - 1) : lh;
      v0.hyph = ce.hyph; v0.rs = ce.rs; v0.maxR = ce.maxR;
      b.v = [v0];
      b.composed = true;
      for (const [name, x] of Object.entries(ce.variants)) {
        const dn = x.n - n0;
        const lines = Array.from({ length: x.n }, (_, k) => (k < n0 ? v0.lines[k] : v0.lines[n0 - 1] + (k - n0 + 1) * pitch));
        b.v.push({ name, cost: x.cost, h: v0.h + dn * pitch, n: x.n, lines, hyph: x.hyph, rs: x.rs, maxR: x.maxR, fix: x.fix });
      }
    }
    const me = m.variants[0][b.eid], prev = i ? m.variants[0][blocks[i - 1].eid] : null;
    b.gap = b.chapterStart || !prev ? 0 : me.top - prev.bottom;
    b.top = me.top; b.bottom = me.bottom;
  }
  if (composer) delete composer.entries;
  return { page, blocks, lh, snaps: m.snaps, composer };
}
