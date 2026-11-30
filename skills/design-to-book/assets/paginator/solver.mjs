// solver.mjs — optimal pagination by dynamic programming (Plass 1981 / Knuth–Plass
// applied to page breaks instead of line breaks).
//
// Input: the measured block stream from galley.mjs (heights, gaps, line tops per
// tracking variant) and the page capacity H in px. Output: where every page starts
// (block + line offset) and which tracking variant each paragraph gets, chosen to
// minimise a global cost — NOT page by page.
//
// STATE  = (b, l, v): the next page starts at line l of block b, block b having
//          been set in variant v (v only matters when l > 0, i.e. the page opens
//          with the tail of a split paragraph).
// PAGE   = from a state, fill the page with whole blocks (each paragraph choosing
//          a variant), optionally ending inside a paragraph. An inner DP over
//          (line-delta, lines-since-last-head) keeps the variant choice tractable:
//          a page's height is base + delta*lh, so only the total delta matters.
// HARD   : nothing overflows; a split paragraph keeps >= minFrag lines on each
//          side (>= 3 beside a drop cap); no page turns on a hyphenated line;
//          a head is never the last block and always has >= 2 body lines below it;
//          a list never leaves a single item on either side of a break;
//          atomic blocks (quotes, hr, practice items, openers) never split;
//          a chapter opener always starts a page.
// SOFT   : empty space at the foot of a non-chapter-final page (quadratic in
//          lines), nudged paragraphs (tt/lo cheap, TT/LO dear), a break inside a
//          paragraph (tiny), 2-line fragments (small), a scene-break ornament at
//          a page edge, a chapter-final stub of < minStub lines, and a per-page
//          cost so the book does not bloat.

export const DEFAULT_WEIGHTS = {
  short: 3.0,      // × (empty lines at foot)^2, non-chapter-final pages
  split: 0.2,      // a page break inside a paragraph
  twoLine: 0.5,    // a 2-line fragment on either side
  hrEdge: 3.0,     // scene-break ornament first or last on a page
  stub: 2.0,       // × missing lines when a chapter-final page has < minStub lines
  page: 1.0,       // per page
  overfill: 0,     // unused: overflow is hard
};

export function solve(model, opts = {}) {
  const { blocks, lh, H } = model;
  const W = { ...DEFAULT_WEIGHTS, ...(opts.weights || {}) };
  const minFrag = opts.minFrag ?? 2;
  const minStub = opts.minStub ?? 5;
  const eps = opts.eps ?? -0.3;                      // px of tolerance on the floor: NEGATIVE — Chrome throws anything even 0.1px over the column height into the overflow column
  const maxDelta = opts.maxDelta ?? 4;               // |Σ line deltas| on one page
  const liSplitMin = opts.liSplitMin ?? Infinity;    // list items never split (a split <li> makes Paged.js split the <ol>); raise only for page-long items
  const N = blocks.length;

  // A state is stored as { cost, prev, page } keyed by "b:l:v", bucketed by b.
  const states = new Map();
  const buckets = Array.from({ length: N + 1 }, () => []);
  const key = (b, l, v) => `${b}:${l}:${v}`;
  const relax = (k, rec) => { const cur = states.get(k); if (!cur) buckets[rec.b].push(k); if (!cur || rec.cost < cur.cost) states.set(k, rec); };
  relax(key(0, 0, 0), { cost: 0, prev: null, page: null, b: 0, l: 0, v: 0 });

  const canEndAfter = (j) => {                       // hard constraints on block j being last on a page
    const blk = blocks[j];
    if (blk.kind === 'head') return false;
    if (blk.list) { const { idx, len } = blk.list; const after = len - idx - 1; if (after > 0 && (idx + 1 < 2 || after < 2)) return false; }
    return true;
  };
  const shortfallCost = (leftPx) => { const L = Math.max(0, leftPx) / lh; return W.short * L * L; };

  // Process states in (b, l) order: every transition moves strictly forward, so a
  // state's cost is final by the time it is expanded. New states at the same b
  // (l ascending) can appear while expanding — a paragraph longer than a page.
  for (let b = 0; b < N; b++) {
    const seen = new Set();
    for (;;) {
      let pick = null;
      for (const k of buckets[b]) { if (seen.has(k)) continue; const rec = states.get(k); if (!pick || rec.l < pick.rec.l) pick = { k, rec }; }
      if (!pick) break;
      seen.add(pick.k);
      expand(pick.k, pick.rec);
    }
  }

  function expand(sk, s) {
    const { b, l, v } = s;
    const firstIsFrag = l > 0;
    let uBase = 0, baseN = 0;                        // px used and body lines on the page (normal variants)
    let j0 = b;
    if (firstIsFrag) {
      const fr = blocks[b].v[v]; uBase = fr.h - fr.lines[l]; baseN = fr.n - l; j0 = b + 1;
      // the opening fragment is itself longer than a page: split it again (state (b, k, v))
      if (uBase > H + eps) {
        for (let k = l + minFrag; k <= fr.n - minFrag; k++) {
          if (fr.hyph && fr.hyph[k - 1]) continue;
          const hgt = fr.lines[k] - fr.lines[l]; if (hgt > H + eps) break;
          const c = W.split + W.page + shortfallCost(H - hgt) + (fr.n - k === 2 ? W.twoLine : 0);
          relax(key(b, k, v), { cost: s.cost + c, prev: sk, b, l: k, v,
            page: { start: [b, l, v], end: [b, k, v], picks: null, used: hgt, lines: k - l, chapterFinal: false } });
        }
        return;
      }
    }
    // inner DP: key d|la → { cost, picks: linked list of [j, vi], baseSum, baseN }
    let g = new Map([[`0|2`, { d: 0, la: 2, cost: 0, picks: null, baseSum: 0, baseN: 0 }]]);
    const pageFirst = firstIsFrag ? b : j0;

    for (let j = j0; j <= N; j++) {
      const blk = j < N ? blocks[j] : null;
      const lastIdx = j - 1;
      // ---- option A: end the page after block j-1 (or after the opening fragment) ----
      if (lastIdx >= pageFirst && (lastIdx >= j0 || firstIsFrag)) {
        const chapterFinal = j === N || blk.chapterStart;
        const okEnd = lastIdx < j0 ? true : canEndAfter(lastIdx);
        if (okEnd) {
          for (const st of g.values()) {
            if (st.la < 2) continue;                                   // head with < 2 lines under it
            const used = uBase + st.baseSum + st.d * lh;
            const lines = baseN + st.baseN + st.d;
            let c = st.cost + W.page;
            if (!chapterFinal) c += shortfallCost(H - used);
            else if (lines < minStub) c += W.stub * (minStub - lines);
            if (lastIdx >= j0 && blocks[lastIdx].kind === 'hr') c += W.hrEdge;
            if (blk && blk.kind === 'hr') c += W.hrEdge;
            const nk = key(j, 0, 0);
            relax(nk, { cost: s.cost + c, prev: sk, b: j, l: 0, v: 0,
              page: { start: [b, l, v], end: [j, 0, 0], picks: st.picks, used, lines, chapterFinal } });
          }
        }
      }
      if (j === N) break;
      if (blk.chapterStart && j > pageFirst) break;                    // an opener always starts a page
      const gapj = (j === pageFirst) ? 0 : blk.gap;
      const ng = new Map();
      let any = false;
      for (const st of g.values()) {
        const usedSoFar = uBase + (st.baseSum || 0) + st.d * lh;
        // ---- option B: split block j at line k (page ends inside it) ----
        // k >= minFrag >= 2 lines always satisfies any head above, so `la` is moot here.
        if (blk.splittable) {
          const minK = Math.max(minFrag, blk.dropcap ? 3 : 0);
          const okList = !blk.list || blk.v[0].n >= liSplitMin;
          if (okList) for (let vi = 0; vi < blk.v.length; vi++) {
            const va = blk.v[vi];
            if (vi > 0 && va.n === blk.v[0].n) continue;               // variant that moves nothing: pointless
            for (let k = minK; k <= va.n - minFrag; k++) {
              if (va.hyph && va.hyph[k - 1]) continue;                 // never turn a page on a hyphen
              const hgt = usedSoFar + gapj + va.lines[k];
              if (hgt > H + eps) break;
              let c = st.cost + va.cost + W.split + W.page + shortfallCost(H - hgt);
              if (k === 2 || va.n - k === 2) c += W.twoLine;
              if (lastIdx >= j0 && blocks[lastIdx].kind === 'hr') { /* hr then a split para: fine */ }
              const nk = key(j, k, vi);
              relax(nk, { cost: s.cost + c, prev: sk, b: j, l: k, v: vi,
                page: { start: [b, l, v], end: [j, k, vi], picks: st.picks, used: hgt, lines: baseN + (st.baseN || 0) + st.d + k, chapterFinal: false } });
            }
          }
        }
        // ---- option C: add block j whole, in each useful variant ----
        for (let vi = 0; vi < blk.v.length; vi++) {
          const va = blk.v[vi];
          if (vi > 0 && va.n === blk.v[0].n) continue;
          const dn = va.n - blk.v[0].n;
          const d2 = st.d + dn;
          if (Math.abs(d2) > maxDelta) continue;
          const hgt = usedSoFar + gapj + va.h;
          if (hgt > H + eps) continue;
          let la2;
          if (blk.kind === 'head') la2 = 0;
          else if (st.la < 2) la2 = Math.min(2, st.la + va.n);
          else la2 = 2;
          const c = st.cost + va.cost;
          const k2 = `${d2}|${la2}`;
          const cur = ng.get(k2);
          if (!cur || c < cur.cost) ng.set(k2, { d: d2, la: la2, cost: c, picks: vi ? { j, vi, next: st.picks } : st.picks,
            baseSum: (st.baseSum || 0) + gapj + blk.v[0].h, baseN: (st.baseN || 0) + blk.v[0].n });
          any = true;
        }
      }
      if (!any) break;
      g = ng;
    }
  }

  const goal = states.get(key(N, 0, 0));
  if (!goal) throw new Error('paginator: no feasible pagination (constraints too tight)');
  // walk back
  const pages = [];
  for (let k = key(N, 0, 0); ; ) { const st = states.get(k); if (!st.prev) break; pages.push(st.page); k = st.prev; }
  pages.reverse();
  const variants = {};
  for (const pg of pages) {
    for (let p = pg.picks; p; p = p.next) variants[blocks[p.j].eid] = p.vi;
    const [eb, el, ev] = pg.end; if (el > 0 && ev) variants[blocks[eb].eid] = ev;
    const [sb, sl, sv] = pg.start; if (sl > 0 && sv) variants[blocks[sb].eid] = sv;
  }
  return { cost: goal.cost, pages, variants, H, lh };
}

// Human-readable plan summary for the build log.
export function describePlan(plan, blocks) {
  const lines = [];
  plan.pages.forEach((pg, i) => {
    const [sb, sl, sv] = pg.start; const [eb, el] = pg.end;
    const left = ((plan.H - pg.used) / plan.lh).toFixed(2);
    lines.push(`page ${String(i + 1).padStart(3)}  start ${blocks[sb].eid}${sl ? '+' + sl + 'L' : ''}  end ${el ? blocks[eb].eid + '@' + el + 'L' : 'after ' + blocks[eb - 1].eid}  lines ${String(pg.lines).padStart(2)}  leftover ${left}L${pg.chapterFinal ? '  (chapter end)' : ''}`);
  });
  return lines.join('\n');
}
