// apply.mjs — turn a solved plan into HTML that Paged.js cannot paginate any other way.
//
// Runs inside the galley document (same DOM the plan was measured on):
//   1. every nudged paragraph gets data-fix="<variant>";
//   2. every planned page start gets class "pgtop" (break-before: page; margin-top: 0)
//      and data-page-plan="<page number>";
//   3. a page that starts inside a paragraph is realised by SPLITTING the <p> at the
//      planned line — the first word of that line is found from its glyph rect, and
//      the two halves are serialised with Range.cloneContents (inline markup such as
//      <em> is closed and reopened correctly). The head fragment gets "splt"
//      (text-align-last: justify, so its last line stays justified); the tail gets
//      "cont" (no indent, no drop cap) and "pgtop";
//   4. a page that starts at item k of a list splits the <ol>/<ul>/<dl> into two
//      containers so the second can carry the forced break with no top margin.
// Paged.js then only has to honour forced breaks; every page still fits because
// the heights were measured on this very DOM.

export const APPLY_JS = `(plan) => {
  const flow = document.querySelector('.flow');
  const byEid = (e) => flow.querySelector('[data-eid="' + e + '"]:not([data-frag])');
  const errors = [];
  const kp = window.__kp || {};
  const kpBox = (el) => el.tagName === 'LI' ? el.querySelector('.kpb') : el;
  for (const [eid, v] of Object.entries(plan.variants)) { const el = byEid(eid); if (!el) { errors.push('no element ' + eid); continue; }
    const cv = kp[eid] && kp[eid].variants && kp[eid].variants[v];
    if (cv) { kpBox(el).innerHTML = cv.html; if (cv.fix) el.setAttribute('data-fix', cv.fix); else el.removeAttribute('data-fix'); continue; }   // composed: swap the pre-set lines
    if (v) el.setAttribute('data-fix', v); else el.removeAttribute('data-fix'); }
  const textRects = (el) => { const out = []; const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const r = document.createRange(); let n; while ((n = w.nextNode())) { if (!n.textContent.trim() || (n.parentNode.classList && n.parentNode.classList.contains('dc'))) continue;
      r.selectNodeContents(n); for (const b of r.getClientRects()) if (b.height > 3 && b.width > 0.5) out.push(b); } return out; };
  const lineTops = (el) => { const m = new Map(); for (const b of textRects(el)) { const k = Math.round(b.top / 3); if (!m.has(k)) m.set(k, b.top); }
    return [...m.values()].sort((a, b) => a - b); };
  const ser = (f) => { const d = document.createElement('div'); d.appendChild(f); return d.innerHTML; };
  const tails = {};                                    // eid -> { el, off, frag } for paragraphs already split once
  for (const ps of plan.pageStarts) {
    const base = byEid(ps.eid);
    if (!base) { errors.push('page ' + ps.page + ': no element ' + ps.eid); continue; }
    if (ps.line === 0) {
      if (ps.kind === 'opener') { base.setAttribute('data-page-plan', ps.page); continue; }
      if (ps.kind === 'li' || ps.kind === 'item') {
        const box = base.parentElement;
        if (base === box.firstElementChild) { box.classList.add('pgtop'); box.setAttribute('data-page-plan', ps.page); continue; }
        const nb = box.cloneNode(false); nb.classList.remove('splt'); nb.classList.add('pgtop', 'cont'); nb.setAttribute('data-page-plan', ps.page);
        const move = []; for (let x = base; x; x = x.nextSibling) move.push(x); move.forEach((x) => nb.appendChild(x));
        box.classList.add('splt'); box.after(nb); continue;
      }
      base.classList.add('pgtop'); base.setAttribute('data-page-plan', ps.page); continue;
    }
    const cur = tails[ps.eid] || { el: base, off: 0, frag: 1 };
    const k = ps.line - cur.off;
    if (cur.el.classList.contains('kp')) {
      // composed paragraph: lines are explicit blocks — move lines k.. into the tail
      const box = kpBox(cur.el); const lns = [...box.querySelectorAll(':scope > .ln')];
      if (k <= 0 || k >= lns.length) { errors.push('page ' + ps.page + ': ' + ps.eid + ' has ' + lns.length + ' composed lines, cannot split at ' + ps.line); continue; }
      const el2 = cur.el.cloneNode(false); el2.innerHTML = '';
      lns.slice(k).forEach((s) => el2.appendChild(s));
      cur.el.classList.add('splt');
      el2.classList.remove('dropcap', 'leadin', 'flush', 'splt'); el2.classList.add('cont', 'pgtop');
      el2.setAttribute('data-page-plan', ps.page); el2.setAttribute('data-frag', String(cur.frag + 1));
      cur.el.after(el2);
      tails[ps.eid] = { el: el2, off: ps.line, frag: cur.frag + 1 };
      continue;
    }
    const tops = lineTops(cur.el);
    if (k <= 0 || k >= tops.length) { errors.push('page ' + ps.page + ': ' + ps.eid + ' has ' + tops.length + ' lines, cannot split at ' + ps.line); continue; }
    const target = tops[k];
    let pos = null;
    const w = document.createTreeWalker(cur.el, NodeFilter.SHOW_TEXT); let node; const r = document.createRange();
    outer: while ((node = w.nextNode())) { const s = node.textContent; const re = /\\S+/g; let m;
      while ((m = re.exec(s))) { r.setStart(node, m.index); r.setEnd(node, m.index + m[0].length);
        const rects = [...r.getClientRects()].filter((b) => b.height > 3 && b.width > 0.5); if (!rects.length) continue;
        if (Math.abs(rects[0].top - target) < 4) { pos = { node, offset: m.index }; break outer; }
        if (rects[0].top > target + 4) break outer; } }
    if (!pos) { errors.push('page ' + ps.page + ': no word found on line ' + ps.line + ' of ' + ps.eid); continue; }
    const r1 = document.createRange(); r1.setStart(cur.el, 0); r1.setEnd(pos.node, pos.offset);
    const r2 = document.createRange(); r2.setStart(pos.node, pos.offset); r2.setEnd(cur.el, cur.el.childNodes.length);
    const h1 = ser(r1.cloneContents()), h2 = ser(r2.cloneContents());
    const el2 = cur.el.cloneNode(false); el2.innerHTML = h2; cur.el.innerHTML = h1;
    cur.el.classList.add('splt');
    el2.classList.remove('dropcap', 'leadin', 'flush', 'splt'); el2.classList.add('cont', 'pgtop');
    el2.setAttribute('data-page-plan', ps.page); el2.setAttribute('data-frag', String(cur.frag + 1));
    cur.el.after(el2);
    // sanity: the head fragment must still have exactly k lines
    const n1 = lineTops(cur.el).length; if (n1 !== k) errors.push('page ' + ps.page + ': ' + ps.eid + ' head fragment has ' + n1 + ' lines, planned ' + k);
    tails[ps.eid] = { el: el2, off: ps.line, frag: cur.frag + 1 };
  }
  return { html: flow.outerHTML, errors };
}`;

// Build the pageStarts list the APPLY_JS expects from a solver plan.
export function pageStartsFromPlan(plan, blocks) {
  return plan.pages.map((pg, i) => {
    const [b, l, v] = pg.start;
    return { page: i + 1, eid: blocks[b].eid, kind: blocks[b].kind, line: l, variant: blocks[b].v[v].name };
  });
}

export const ENGINE_CSS = `
/* ---- pagination engine (design-to-book/assets/paginator) -------------------
   .pgtop  — the block the plan puts first on a page: forced break, no top margin
   .cont   — the tail of a paragraph the plan split at a page turn
   .splt   — the head of a split paragraph/list: last line stays justified   */
.pgtop{ break-before: page; margin-top: 0 !important; }
.pgtop > :first-child{ margin-top: 0 !important; }
p.cont{ text-indent: 0 !important; }
.splt{ margin-bottom: 0 !important; }
p.splt{ text-align-last: justify; }
[data-fix="tt"]{ letter-spacing:-0.012em; word-spacing:-0.03em; }
[data-fix="lo"]{ letter-spacing: 0.012em; word-spacing: 0.04em; }
[data-fix="TT"]{ letter-spacing:-0.025em; word-spacing:-0.05em; }
[data-fix="LO"]{ letter-spacing: 0.025em; word-spacing: 0.07em; }
`;
