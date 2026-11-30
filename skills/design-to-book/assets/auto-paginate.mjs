// auto-paginate.mjs — REFERENCE IMPLEMENTATION (extracted from The 10 Commitments
// build, RLM/vault/studio/books/pocket-guides/aging-well/final-20260922/interior-55x85/src/production.mjs,
// 2026-09-22). Not a drop-in module: copy the three pieces into a book's production.mjs.
//   1. PLUMBING — every body <p>/<li>/<h2> gets data-pid (+ data-fix from FIXES) at HTML build.
//   2. DETECT_JS + FEATHER_JS — evaluated in the paginated Paged.js DOM by render(opts).
//   3. LOOP — render → detect → nudge one paragraph per defect → re-render; keeps the best pass.
// render(htmlPath, pdfPath, {detect, feather}) must evaluate DETECT_JS / FEATHER_JS after
// window.__pagedDone and before page.pdf(). See references/pagination-pass.md → "Automatic pass".

// ===== 1. PLUMBING =====
// ---- automatic pagination pass (2026-09-22) --------------------------------
// Every body <p>/<li> gets a stable source-order id (data-pid). The pagination
// loop below renders, finds widows/orphans in the paginated DOM, and assigns a
// per-paragraph tracking nudge (tt = tighten, lo = loosen, ~1.2%) that moves
// exactly one line; FIXES maps pid → class and is re-applied on every rebuild.
let PID = 0;
let FIXES = {};
const pidAttr = () => { const id = 'p' + (++PID); const f = FIXES[id]; return ` data-pid="${id}"` + (f ? ` data-fix="${f}"` : ''); };


// ===== 2. IN-PAGE SCRIPTS =====
// PAGINATION DETECTION (runs in the paginated DOM). A widow is a 1-line
// continuation fragment at the top of a page; an orphan is a 1-line split
// fragment at the foot; a list widow/orphan is a lone list item cut off from the
// rest of its list. Returns defects with candidate neighbour pids to nudge.
const DETECT_JS = `(() => {
  const pages = [...document.querySelectorAll('.pagedjs_page')];
  const textRects = (el) => { const out = []; const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const r = document.createRange(); let n; while ((n = w.nextNode())) { if (!n.textContent.trim()) continue;
      r.selectNodeContents(n); for (const b of r.getClientRects()) if (b.height > 3 && b.width > 0.5) out.push(b); } return out; };
  const lines = (el) => { const tops = new Set(); for (const b of textRects(el)) tops.add(Math.round(b.top / 3)); return tops.size; };
  const blocks = (pg) => pg ? [...pg.querySelectorAll('.pagedjs_page_content [data-pid]')] : [];
  const ids = (arr) => arr.map((e) => e.dataset.pid);
  const out = [];
  pages.forEach((pg, i) => {
    const bl = blocks(pg); if (!bl.length) return;
    // a section head with fewer than 2 body lines under it at the foot of a page
    const heads = bl.filter((e) => e.tagName === 'H2');
    const lastHead = heads[heads.length - 1];
    if (lastHead && pages[i + 1]) {
      const after = bl.slice(bl.indexOf(lastHead) + 1);
      const n = after.reduce((a, e) => a + lines(e), 0);
      if (n < 2) out.push({ type: 'strandedhead', pid: lastHead.dataset.pid, page: i + 1, near: [] });
    }
    const body = bl.filter((e) => e.tagName !== 'H2');
    if (!body.length) return;
    const first = body[0], last = body[body.length - 1];
    const prevTail = ids(blocks(pages[i - 1]).slice(-5)).reverse();
    const hereTail = ids(bl.slice(-6, -1)).reverse();
    if (first.hasAttribute('data-split-from') && lines(first) === 1)
      out.push({ type: 'widow', pid: first.dataset.pid, page: i + 1, near: prevTail });
    if (last !== first && last.hasAttribute('data-split-to') && lines(last) === 1)
      out.push({ type: 'orphan', pid: last.dataset.pid, page: i + 1, near: hereTail });
    if (first.tagName === 'LI' && !first.hasAttribute('data-split-from')) {
      const list = first.parentElement;
      if (list && list.hasAttribute('data-split-from') && list.querySelectorAll('li').length === 1)
        out.push({ type: 'listwidow', pid: first.dataset.pid, page: i + 1, near: prevTail,
          list: ids([...(blocks(pages[i - 1]).filter((e) => e.tagName === 'LI'))].slice(-12)) });
    }
    if (last.tagName === 'LI' && last !== first) {
      const list = last.parentElement;
      if (list && list.hasAttribute('data-split-to') && list.querySelectorAll('li').length === 1)
        out.push({ type: 'listorphan', pid: last.dataset.pid, page: i + 1, near: hereTail,
          list: ids(bl.filter((e) => e.tagName === 'LI').slice(-12)) });
    }
  });
  return out;
})()`;

// VERTICAL JUSTIFICATION ("feathering", Charlie 9/22: bottoms must be flush).
// On every page that is not the last page of a chapter, the leftover space
// under the last line (< 2.5 lines) is shared out as extra leading across the
// page's body lines — a fraction of a point each, invisible, and every full
// page then ends exactly on the text-block floor. Runs after pagination, so it
// cannot move a line between pages; any page that would overflow is reverted.
const FEATHER_JS = `(() => {
  const pages = [...document.querySelectorAll('.pagedjs_page')];
  const textRects = (el) => { const out = []; const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const r = document.createRange(); let n; while ((n = w.nextNode())) { if (!n.textContent.trim()) continue;
      r.selectNodeContents(n); for (const b of r.getClientRects()) if (b.height > 3 && b.width > 0.5) out.push(b); } return out; };
  const lines = (el) => { const tops = new Set(); for (const b of textRects(el)) tops.add(Math.round(b.top / 3)); return tops.size; };
  let done = 0, skipped = 0; const report = [];
  pages.forEach((pg, i) => {
    const area = pg.querySelector('.pagedjs_page_content'); if (!area) return;
    const next = pages[i + 1];
    if (!next || next.querySelector('.chapter-open')) return;          // chapter's last page: leave short
    const bl = [...area.querySelectorAll('p[data-pid], li[data-pid]')];
    if (!bl.length) return;
    const floor = area.getBoundingClientRect().bottom;
    // bottom of the last LINE BOX (block boxes, not glyphs — glyph rects stop a
    // half-leading short and would over-feather)
    const bottom = () => { let m = 0; area.querySelectorAll('[data-pid], .sec, h2, h3, dl, blockquote').forEach((e) => {
      const r = e.getBoundingClientRect(); if (r.height && r.right <= area.getBoundingClientRect().right + 1 && r.bottom > m) m = r.bottom; }); return m; };
    const lh = parseFloat(getComputedStyle(bl[0]).lineHeight);
    const L = floor - bottom();
    if (L < 0.5 || L > 2.5 * lh) { if (L > 2.5 * lh) skipped++; return; }
    const n = bl.reduce((a, e) => a + lines(e), 0); if (n < 12) return;
    const d = L / n;
    const saved = bl.map((e) => e.style.lineHeight);
    const before = textRects(area).length;
    bl.forEach((e) => { e.style.lineHeight = (parseFloat(getComputedStyle(e).lineHeight) + d) + 'px'; });
    // Paged.js lays a page out as a CSS column: overflow does NOT fall below the
    // floor, it wraps into an invisible second column to the RIGHT and is clipped.
    // So the check is containment in both axes, text count included.
    const ar = area.getBoundingClientRect();
    const escaped = textRects(area).some((b) => b.right > ar.right + 1 || b.left < ar.left - 1 || b.bottom > floor + 0.5) || bottom() > floor + 0.5;
    if (escaped || textRects(area).length !== before) { bl.forEach((e, k) => { e.style.lineHeight = saved[k]; }); skipped++; return; }
    done++; report.push([i + 1, +(L / lh).toFixed(2)]);
  });
  return { feathered: done, skipped, pages: report };
})()`;


// ===== 3. LOOP (inside the interior build) =====
// Pagination loop: detect → nudge one paragraph per defect → re-render, until
// clean (or 10 passes). Each defect walks its own ladder of candidate nudges;
// the fixes persist in out/pagination-fixes.json so a rebuild starts solved.
const FIX_PATH = join(out, 'pagination-fixes.json');
FIXES = existsSync(FIX_PATH) ? JSON.parse(readFileSync(FIX_PATH, 'utf8')) : {};
const ladders = {};
// A step is [pids[], class]. Widow: pull it back (tighten it or a paragraph
// above) or push a second line down to join it (loosen a paragraph above).
// Orphan: push its line down (loosen above) or pull a partner up (tighten above).
// Lone list item: tighten the whole list's spacing on the page above in one step.
const ladderFor = (d) => {
  const one = (arr, c) => arr.map((p) => [[p], c]);
  if (d.type === 'widow') return [[[d.pid], 'tt'], [[d.pid], 'lo'], ...one(d.near, 'tt'), ...one(d.near, 'lo'),
    [[d.pid], 'TT'], ...one(d.near, 'TT'), ...one(d.near, 'LO')];   // last resort: 2.5% nudges
  if (d.type === 'orphan') return [...one(d.near, 'lo'), ...one(d.near, 'tt'), ...one(d.near, 'LO'), ...one(d.near, 'TT')];
  if (d.type === 'strandedhead') return [[[d.pid], 'pb']];
  return [[d.list, 'tt'], ...one(d.near, 'tt'), ...one(d.near, 'lo')];
};
let interior, best = null;
for (let pass = 1; pass <= 16; pass++) {
  writeFileSync(interiorHtmlPath, wrap(`<div class="flow">\n${convertInterior(printBody)}\n${backMatter()}\n</div>\n`, 'interior'));
  interior = await render(interiorHtmlPath, join(out, 'interior.pdf'), { detect: true, feather: true });
  const ds = interior.defects;
  if (!best || ds.length < best.n) best = { n: ds.length, fixes: { ...FIXES }, defects: ds };
  console.log(`pagination pass ${pass}: ${ds.length} defect(s)` + (ds.length ? ' — ' + ds.map((d) => `${d.type}@${d.page}`).join(', ') : ''));
  if (!ds.length) break;
  let changed = false;
  for (const d of ds) {
    const key = d.type + ':' + d.pid;
    const lad = ladders[key] || (ladders[key] = { steps: ladderFor(d), at: -1, applied: null });
    if (lad.applied) lad.applied.forEach((p) => delete FIXES[p]);
    lad.at++;
    while (lad.at < lad.steps.length && lad.steps[lad.at][0].some((p) => FIXES[p])) lad.at++;
    if (lad.at >= lad.steps.length) { lad.applied = null; console.log(`  unresolved ${key} (ladder exhausted)`); continue; }
    const [pids, cls] = lad.steps[lad.at];
    pids.forEach((p) => { FIXES[p] = cls; }); lad.applied = pids; changed = true;
  }
  if (!changed) break;
  if (pass === 16) console.log('pagination: stopped after 16 passes');
}
if (interior.defects.length) {                       // still dirty → render the BEST pass seen, feathered
  FIXES = best.fixes;
  writeFileSync(interiorHtmlPath, wrap(`<div class="flow">\n${convertInterior(printBody)}\n${backMatter()}\n</div>\n`, 'interior'));
  interior = await render(interiorHtmlPath, join(out, 'interior.pdf'), { feather: true });
  console.log(`pagination: best pass left ${best.n} defect(s): ` + best.defects.map((d) => `${d.type}@${d.page}`).join(', '));
}
writeFileSync(FIX_PATH, JSON.stringify(FIXES, null, 1));
console.log(`pagination: ${Object.keys(FIXES).length} paragraph nudge(s); feathered ${interior.feathered ? interior.feathered.feathered : 0} page(s)`);

/* ===== CSS the loop relies on =====
/* One-line movers set by the pagination loop (src/production.mjs). ~1.2% tracking
   is below what a reader notices and reliably gains or loses one line. * /
[data-fix="tt"]{ letter-spacing:-0.012em; word-spacing:-0.03em; }
[data-fix="lo"]{ letter-spacing: 0.012em; word-spacing: 0.04em; }
/* Opening paragraph too short for a drop cap: small-caps lead-in instead. * /
p.leadin{ text-indent:0; }
p.leadin::first-line{ font-variant: small-caps; letter-spacing:.05em; }
/* Intro title: "Not Commandments" never breaks. * /
.chapter-open .nw{ white-space:nowrap; }
.chapter-open .ch-title--wide{ max-width: 27pc; }
/* More air above every chapter opener (Charlie 9/22, p.61: "more padding on the top"). * /
.chapter-open{ padding-top: 0.75in; }
/* list items tightened as a group by the pagination loop: less air between items * /
ol.ord > li[data-fix="tt"], ul.tiret > li[data-fix="tt"]{ margin-top:.18em; margin-bottom:.18em; }
/* section head pushed to the next page by the pagination loop (stranded at a foot) * /
h2.sec[data-fix="pb"]{ break-before: page; margin-top: 0; }
/* last-resort movers (pagination loop), used only when the 1.2% nudge cannot move a line * /
[data-fix="TT"]{ letter-spacing:-0.025em; word-spacing:-0.05em; }
[data-fix="LO"]{ letter-spacing: 0.025em; word-spacing: 0.07em; }

*/
