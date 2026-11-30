// verify.mjs — after Paged.js has rendered the planned HTML, prove the plan was
// realised: every page's first block is the one the plan put there, Paged.js
// split nothing on its own, the page count matches, and no text escaped into
// the invisible overflow column. Also measures each page's leftover (px under
// the last line box) BEFORE feathering, for the metrics table.
export const VERIFY_JS = `(expectedPages) => {
  const pages = [...document.querySelectorAll('.pagedjs_page')];
  const textRects = (el) => { const out = []; const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const r = document.createRange(); let n; while ((n = w.nextNode())) { if (!n.textContent.trim() || (n.parentNode.classList && n.parentNode.classList.contains('dc'))) continue;
      r.selectNodeContents(n); for (const b of r.getClientRects()) if (b.height > 3 && b.width > 0.5) out.push(b); } return out; };
  const mismatches = []; const perPage = []; const lnOverflow = [];
  pages.forEach((pg, i) => {
    const area = pg.querySelector('.pagedjs_page_content'); const ar = area.getBoundingClientRect();
    const first = area.querySelector('[data-page-plan], [data-eid]');
    const planned = first ? first.getAttribute('data-page-plan') : null;
    const firstDesc = first ? (first.tagName.toLowerCase() + (first.dataset.eid ? '#' + first.dataset.eid : '') + (first.dataset.frag ? '.f' + first.dataset.frag : '')) : '(empty)';
    if (String(i + 1) !== planned) mismatches.push({ page: i + 1, planned, actualFirst: firstDesc });
    // Paged.js stamps data-split-* on the wrapper chain (section/.body/.flow) of every page; only CONTENT splits are unplanned
    const splits = area.querySelectorAll('p[data-split-from], p[data-split-to], li[data-split-from], li[data-split-to], h2[data-split-from], h2[data-split-to], ol[data-split-from], ul[data-split-from], dl[data-split-from], blockquote[data-split-from], blockquote[data-split-to], .pr-item[data-split-from]').length;
    if (splits) mismatches.push({ page: i + 1, pagedjsSplit: splits, actualFirst: firstDesc });
    const rects = textRects(area);
    const escaped = rects.filter((b) => b.right > ar.right + 1 || b.bottom > ar.bottom + 0.5).length;
    if (escaped) mismatches.push({ page: i + 1, escapedRects: escaped });
    // composed lines: each .ln must be exactly one line box (never re-broken) and must not overflow its measure
    let wrapped = 0, over = 0;
    area.querySelectorAll('.kp .ln').forEach((ln) => { const r = ln.getBoundingClientRect(); const lhp = parseFloat(getComputedStyle(ln).lineHeight);
      if (r.height > lhp * 1.5) wrapped++;
      const rr = textRects(ln); const right = rr.length ? Math.max(...rr.map((b) => b.right)) : 0; const o = right - r.right;
      if (o > 0.5) { over++; lnOverflow.push({ page: i + 1, px: +o.toFixed(2), text: ln.textContent.slice(0, 40) }); } });
    if (wrapped) mismatches.push({ page: i + 1, composedLinesWrapped: wrapped });
    let bottom = 0; area.querySelectorAll('[data-eid], .sec, h2, dl, blockquote, hr').forEach((e) => { const r = e.getBoundingClientRect();
      if (r.height && r.right <= ar.right + 1 && r.bottom > bottom) bottom = r.bottom; });
    const tops = new Set(); rects.forEach((b) => tops.add(Math.round(b.top / 3)));
    perPage.push({ page: i + 1, lines: tops.size, leftover: +(ar.bottom - bottom).toFixed(2), first: firstDesc });
  });
  if (pages.length !== expectedPages) mismatches.push({ pageCount: pages.length, planned: expectedPages });
  return { pages: pages.length, mismatches, perPage, lnOverflow };
}`;
