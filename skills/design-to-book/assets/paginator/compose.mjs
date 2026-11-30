// compose.mjs — paragraph composer: Knuth–Plass total-fit line breaking for every
// justified body paragraph, rendered as PRE-SET LINES that Chrome cannot re-break.
//
// Runs inside the galley document (same DOM the pagination model is measured on),
// after ENUMERATE_JS and before MEASURE_JS. For each justified <p>/<li>:
//
//   1. the inline content is tokenised into TeX items — boxes (words, or word
//      fragments at the hyphenation points hypher finds with the TeX en-US
//      patterns), glue (a space: width w, stretch w/2, shrink w/3 — Knuth's
//      proportions), penalties (hyphenation points carry the hyphen's width and
//      a penalty of 50; explicit hyphens/dashes 50; the end of the paragraph is a
//      forced break after infinitely stretchable glue);
//   2. every box is measured with the REAL webfont, in a nowrap clone of the
//      element sitting in a clone of its ancestor chain (so `ol.ord > li`, `em`,
//      `strong`, `blockquote p` all resolve): a Range over the fragment gives
//      Chrome's own shaped width, kerning and ligatures included;
//   3. the optimum line set is found by the Knuth–Plass dynamic program over
//      (breakpoint, line number, fitness class, hyphen run) with TeX's demerits
//      (linepenalty 10, doublehyphendemerits, finalhyphendemerits, adjdemerits),
//      a hard cap of two consecutive hyphenated line ends, and a tolerance
//      ladder |r| ≤ 1 → 2 (pure word-spacing; rung 1 is what Bringhurst/InDesign
//      call a tight fit: no space wider than 1.5× or narrower than 0.67× normal),
//      then |r| ≤ 2 → 4 → 10 with an InDesign-style per-line letter-spacing
//      allowance of ±1.2 % for the paragraphs a 60-character measure defeats;
//      keeping the line number in the state gives TeX's \looseness for free —
//      the best −1 and +1 line settings come out of the same run;
//   4. the paragraph is rewritten as one block-level <span class="ln"> per line,
//      white-space:nowrap, with a computed word-spacing that brings the line's
//      natural width to (measure − 1px); text-align-last:justify then lets
//      Chrome distribute exactly that last 1px, so every line is flush and the
//      spacing is uniform per line, exactly as the composer modelled it. The last
//      line is ragged. A hyphenated line ends in a real U+2010 (what Chrome's own
//      hyphens:auto renders and what pdftotext emits), so the text layer and the
//      drop-audit see the same thing as before.
//
// The looseness variants (and, only where looseness cannot deliver a direction,
// a ±1.2 % tracking re-composition) are kept in window.__kp[eid].variants as
// ready-to-swap HTML; galley.mjs turns them into the solver's per-paragraph
// line-count choices and apply.mjs swaps them in.
//
// Judgment calls are marked JC in the code.

export const HYPHEN = '‐';

// Chrome's ::first-letter drop cap becomes an explicit float; the neutralising
// rule keeps the pseudo-element from styling the next letter. Book CSS supplies
// the `.dc` styling itself (copy the ::first-letter rule to `p.dropcap.kp > .dc`).
export const COMPOSER_CSS = `
/* ---- paragraph composer (design-to-book/assets/paginator/compose.mjs) ----
   .kp     — a composed paragraph/list item: pre-set lines, no Chrome breaking
   .ln     — one line: nowrap block, justified by word-spacing + text-align-last
   .last   — the paragraph's true last line (ragged)
   .kpb    — the text container of a composed <li>; the marker is positioned   */
.kp .ln{ display:block; white-space:nowrap; text-align:justify; text-align-last:justify; text-indent:0; word-spacing:0;
         hyphens:manual; -webkit-hyphens:manual; }   /* word-spacing:0 — a tracking class's word-spacing must never reach a composed line */
.kp .ln.last, .kp .ln.rg{ text-align-last:start; }
/* a composed <li>: the hanging marker (a .ord-n span or a ::before) is moved INTO the first line
   as an inline-block, so nothing is positioned — positioned boxes paint in a later phase and
   would put the item's text out of order in the PDF text layer (drop-audit, 2026-09-22) */
li.kp{ text-indent:0; }
li.kp::before{ content:none !important; }
li.kp > .kpb{ display:block; }
.kp .ln > .kp-marker{ display:inline-block; text-indent:0; }
p.dropcap.kp::first-letter{ float:none; font:inherit; color:inherit; padding:0; margin:0; }
`;

export const DEFAULT_COMPOSE = {
  // tolerance ladder: { r: max |adjustment ratio|, ls: letter-spacing allowance in em per character }.
  // Rungs 1–2 are pure word-spacing (rung 1 = InDesign-tight: spaces 0.67×–1.5× normal). Rungs 3+
  // add InDesign-style per-line letter-spacing, capped at ±1.2 % — the level Charlie already accepted
  // as below notice for paragraph tracking — so a 60-character line gains ~10 px of stretch/shrink;
  // only paragraphs that fail both pure rungs (a long unhyphenatable word on a 60-character measure) get it.
  tolerance: [{ r: 1 }, { r: 2 }, { r: 2, ls: 0.012 }, { r: 4, ls: 0.012 }, { r: 10, ls: 0.012 }],
  stretch: 0.5, shrink: 1 / 3, // glue stretch/shrink as a fraction of the space width (TeX's ½ and ⅓; InDesign's 80 % floor = 0.2 was tried and cost 200 loose lines for 100 tight ones)
  linePenalty: 10, hyphenPenalty: 50, exHyphenPenalty: 50,
  doubleHyphen: 10000, finalHyphen: 5000, adj: 10000,
  maxHyphRun: 2,              // hard cap on consecutive hyphenated line ends
  runt: 3, runtDemerits: 20000, // a last line narrower than `runt` em ("it.") costs extra — a typesetter's orphan word (TeX demerits are quadratic in badness: one |r| = 1 line already costs 12 100)
  runtCost: 1.5,              // solver units added to a looseness/tracking variant that ends in a runt the normal setting does not have
  leftmin: 2, rightmin: 3,    // TeX en-US minima (the patterns were made for these)
  minWordLen: 5,              // never hyphenate a word shorter than this
  bias: 1.0,                  // px left for Chrome's text-align-last to fill on every line (absorbs sub-pixel kerning at hyphen cuts)
  variants: true,             // produce \looseness −1/+1 alternatives
  variantMaxR: 2,             // a variant is offered only if its worst line has |r| ≤ this
  tracking: { tt: { ls: -0.012, dir: -1 }, lo: { ls: 0.012, dir: 1 } },  // letter-spacing in em (the data-fix classes); only where looseness fails
  selector: '.body p, .bm-body p, .body li, .bm-body li',
  skip: '.leadin',
  // ragged-right blocks (list items here): TeX \raggedright — spaces fixed, a right-skip of
  // `raggedSkip` em absorbs the rag, so total-fit chooses the evenest rag with the same
  // hyphenation control (hyphen cap, ladders) as justified text. Off → Chrome sets them.
  ragged: true, raggedSkip: 2, raggedTolerance: [{ r: 1 }, { r: 2 }, { r: 4 }, { r: 10 }, { r: 100 }],
};

// JC: cost of a variant in the solver's units. A 1-line hole at the page foot
// costs 3 (short weight × 1²); a looseness variant whose worst line is still a
// tight fit is essentially free (0.5 — below the old ±1.2 % tracking nudge at 1,
// because nothing about the paragraph's colour changes, only its breaks); one
// that needs |r| up to 1.5 (spaces to 1.75×) costs 2; up to 2 (spaces to 2×)
// costs 5. Tracking re-compositions pay 1 more at every rung: the tracking
// itself is visible next to the neighbours.
// A variant also pays for a looser/tighter colour overall: +1 per unit of extra mean |r|
// (a paragraph whose lines go from a mean of 0.3 to 0.8 costs 0.5 more).
export function variantCost(kind, maxR, baseMaxR, meanR = 0, baseMeanR = 0) {
  const eff = maxR - Math.max(0, baseMaxR - 1);
  const base = eff <= 1 ? 0.5 : eff <= 1.5 ? 2 : eff <= 2 ? 5 : Infinity;
  return (kind === 'l' ? base : base + 1) + Math.max(0, meanR - baseMeanR);
}

export const COMPOSE_JS = `(opts) => {
  const t0 = performance.now();
  const flow = document.querySelector('.flow');
  const cfg = opts;
  const HY = '\\u2010';
  const hypher = new window.__Hypher(window.__hyphEnUs);
  const INF = 1e9;
  const costOf = ${variantCost.toString()};

  // ---------- selection ----------
  const els = [...flow.querySelectorAll(cfg.selector)].filter((el) => {
    if (cfg.skip && el.matches(cfg.skip)) return false;
    if (!el.hasAttribute('data-eid')) return false;
    const ta = getComputedStyle(el).textAlign;
    if (ta !== 'justify' && !(cfg.ragged && (ta === 'start' || ta === 'left'))) return false;
    return el.textContent.trim().length > 0;
  });

  // ---------- measuring rig: one absolute, hidden, nowrap container ----------
  const rig = document.createElement('div');
  rig.style.cssText = 'position:absolute;left:0;top:0;visibility:hidden;white-space:nowrap;width:max-content;hyphens:manual;-webkit-hyphens:manual;';
  document.body.appendChild(rig);
  const TEXT = NodeFilter.SHOW_TEXT;
  const skipNode = (n) => { for (let p = n.parentNode; p && p.nodeType === 1; p = p.parentNode) { if (p.classList.contains('ord-n') || p.classList.contains('dc')) return true; } return false; };
  const textNodes = (root) => { const out = []; const w = document.createTreeWalker(root, TEXT); let n; while ((n = w.nextNode())) if (!skipNode(n)) out.push(n); return out; };
  const rangeW = (node, s, e) => { const r = document.createRange(); r.setStart(node, s); r.setEnd(node, e); return r.getBoundingClientRect().width; };

  const isLetter = (c) => /[A-Za-z\\u00C0-\\u024F]/.test(c);
  const isPunct = (c) => /[\\u2018\\u201C"'(\\[]/.test(c);

  // ---------- tokenise one container into TeX items ----------
  // returns { items, nodes } where every box/glue/penalty refers to (ni, s, e) in nodes
  const tokenise = (nodes, cloneNodes, firstSkip, ragged) => {
    const items = [];
    const push = (it) => items.push(it);
    let lastWasBox = false;
    const spaceWByNode = new Map();
    const hyphenWByNode = new Map();
    const hyphenW = (ni) => {
      if (hyphenWByNode.has(ni)) return hyphenWByNode.get(ni);
      const cn = cloneNodes[ni]; const tmp = document.createTextNode(HY); cn.parentNode.insertBefore(tmp, cn);
      const w = rangeW(tmp, 0, 1); tmp.remove(); hyphenWByNode.set(ni, w); return w;
    };
    const spaceW = (ni, s, e) => {
      let w = rangeW(cloneNodes[ni], s, e);
      if (w > 0.1) { if (!spaceWByNode.has(ni)) spaceWByNode.set(ni, w); return w; }
      if (spaceWByNode.has(ni)) return spaceWByNode.get(ni);
      const cn = cloneNodes[ni]; const tmp = document.createTextNode('x x'); cn.parentNode.insertBefore(tmp, cn);
      w = rangeW(tmp, 1, 2); tmp.remove(); spaceWByNode.set(ni, w); return w;
    };
    const glue = (ni, s, e, nb) => { const w = spaceW(ni, s, e); return { t: 'glue', w, st: ragged ? 0 : w * cfg.stretch, sh: ragged ? 0 : w * cfg.shrink, ni, s, e, nb: !!nb, c: 1 }; };
    const addWord = (ni, s, e) => {
      const text = nodes[ni].data.slice(s, e);
      // explicit breakpoints after hyphens / dashes inside the word ("mind-body", "so\\u2014not")
      const parts = []; let a = 0;
      // Chrome's own opportunities inside a word: after a hyphen, a dash, or a solidus
      for (let k = 0; k < text.length - 1; k++) { const c = text[k]; if ((c === '-' || c === HY || c === '\\u2014' || c === '\\u2013' || c === '/') && isLetter(text[k + 1]) && k > a) { parts.push([a, k + 1]); a = k + 1; } }
      parts.push([a, text.length]);
      parts.forEach(([pa, pb], pi) => {
        if (pi) push({ t: 'pen', w: 0, p: cfg.exHyphenPenalty, flagged: text[pa - 1] !== '/', explicit: true });
        const frag = text.slice(pa, pb);
        // hyphenation: core letters only (strip leading/trailing punctuation)
        let ls = 0, le = frag.length; while (ls < le && !isLetter(frag[ls])) ls++; while (le > ls && !isLetter(frag[le - 1])) le--;
        const core = frag.slice(ls, le);
        let cuts = [];
        if (core.length >= cfg.minWordLen && /^[A-Za-z\\u00C0-\\u024F]+$/.test(core) && pb - pa === frag.length) {
          const pieces = hypher.hyphenate(core); let off = ls;
          for (let q = 0; q < pieces.length - 1; q++) { off += pieces[q].length; if (off >= ls + cfg.leftmin && (le - off) >= cfg.rightmin) cuts.push(off); }
        }
        let prev = 0;
        for (const c of cuts) {
          push({ t: 'box', w: rangeW(cloneNodes[ni], s + pa + prev, s + pa + c), ni, s: s + pa + prev, e: s + pa + c, c: c - prev });
          push({ t: 'pen', w: hyphenW(ni), p: cfg.hyphenPenalty, flagged: true, hy: true, c: 1 });
          prev = c;
        }
        push({ t: 'box', w: rangeW(cloneNodes[ni], s + pa + prev, s + pa + frag.length), ni, s: s + pa + prev, e: s + pa + frag.length, c: frag.length - prev });
      });
      lastWasBox = true;
    };
    const re = /([ \\t\\n\\r]+)|(\\u00A0)|([^\\s\\u00A0]+)/g;
    nodes.forEach((n, ni) => {
      const data = n.data; re.lastIndex = 0; let m;
      let start = 0;
      if (ni === 0 && firstSkip) start = firstSkip;
      const src = data.slice(start);
      const r2 = /([ \\t\\n\\r]+)|(\\u00A0)|([^\\s\\u00A0]+)/g;
      while ((m = r2.exec(src))) {
        const s = start + m.index, e = s + m[0].length;
        if (m[1]) { if (lastWasBox) { push({ ...glue(ni, s, e, false) }); lastWasBox = false; } }
        else if (m[2]) { if (lastWasBox) { push({ t: 'pen', w: 0, p: INF, flagged: false }); push(glue(ni, s, e, true)); lastWasBox = false; } }
        else {
          // a word continuing straight from the previous text node (no whitespace between): merge as adjacent boxes
          if (lastWasBox && items.length && items[items.length - 1].t === 'box') push({ t: 'pen', w: 0, p: INF, flagged: false });
          addWord(ni, s, e);
        }
      }
    });
    while (items.length && items[items.length - 1].t !== 'box') items.pop();     // trailing glue/penalty
    // paragraph end: infinitely stretchable glue + forced break
    push({ t: 'glue', w: 0, st: INF, sh: 0, ni: -1, nb: true, fin: true });
    push({ t: 'pen', w: 0, p: -INF, flagged: false, fin: true });
    return items;
  };

  // ---------- Knuth–Plass with line numbers in the state (gives \\looseness) ----------
  // widths: (lineIndex) => available width. Returns { byLines: Map(n -> {dem, breaks:[...]}) } or null.
  const kp = (items, widthAt, rung, lsPx, rskip) => {
    const tol = rung.r; const ls = rung.ls ? rung.ls * lsPx : 0; rskip = rskip || 0;
    const n = items.length;
    // running sums (C = characters, for the letter-spacing allowance: Chrome spaces every character, spaces included)
    const W = new Float64Array(n + 1), St = new Float64Array(n + 1), Sh = new Float64Array(n + 1), C = new Float64Array(n + 1);
    for (let i = 0; i < n; i++) { const it = items[i]; W[i + 1] = W[i] + (it.t === 'pen' ? 0 : it.w); St[i + 1] = St[i] + (it.t === 'glue' ? it.st : 0); Sh[i + 1] = Sh[i] + (it.t === 'glue' ? it.sh : 0); C[i + 1] = C[i] + (it.t === 'pen' ? 0 : it.c || 0); }
    // a line from break a (exclusive of the glue at a if a is glue) to break b
    const lineStart = (a) => { let i = a + 1; while (i < n && items[i].t === 'glue') i++; return i; };
    const measure = (a, b) => {
      const s = a < 0 ? 0 : lineStart(a);
      let w = W[b] - W[s], st = St[b] - St[s], sh = Sh[b] - Sh[s], c = C[b] - C[s];
      if (items[b].t === 'pen') { w += items[b].w; c += items[b].c || 0; }
      if (ls) { st += ls * c; sh += ls * c; }
      if (rskip) st += rskip;
      return { w, st, sh };
    };
    let active = [{ pos: -1, line: 0, fit: 1, run: 0, dem: 0, prev: null, r: 0 }];
    const finals = new Map();
    for (let b = 0; b < n; b++) {
      const it = items[b];
      const legal = (it.t === 'glue' && !it.nb && b > 0 && items[b - 1].t === 'box') || (it.t === 'pen' && it.p < INF);
      if (!legal) continue;
      const forced = it.t === 'pen' && it.p <= -INF;
      const next = new Map(); const keep = [];
      for (const a of active) {
        const { w, st, sh } = measure(a.pos, b);
        const L = widthAt(a.line);
        let r;
        if (w < L) r = st > 0 ? (L - w) / st : (st >= INF ? 0 : INF);
        else if (w > L) r = sh > 0 ? (L - w) / sh : -INF;
        else r = 0;
        if (st >= INF) r = w <= L ? 0 : r;
        if (r < -1 || forced) { /* a is finished after this breakpoint */ } else keep.push(a);
        if (r < -1 || r > tol) continue;
        const bad = 100 * Math.pow(Math.abs(r), 3);
        const flagged = it.t === 'pen' && it.flagged;
        const run = flagged ? a.run + 1 : 0;
        if (run > cfg.maxHyphRun) continue;
        let d;
        const lp = cfg.linePenalty;
        if (it.t === 'pen' && it.p >= 0 && !forced) d = Math.pow(lp + bad + it.p, 2);
        else if (it.t === 'pen' && it.p < 0 && !forced) d = Math.pow(lp + bad, 2) - it.p * it.p;
        else d = Math.pow(lp + bad, 2);
        if (flagged && a.flagged) d += cfg.doubleHyphen;
        if (forced && a.flagged) d += cfg.finalHyphen;
        if (forced && cfg.runt && w < cfg.runt * lsPx) d += cfg.runtDemerits;   // lsPx is the em size
        const fit = r < -0.5 ? 0 : r <= 0.5 ? 1 : r <= 1 ? 2 : 3;
        if (Math.abs(fit - a.fit) > 1) d += cfg.adj;
        const node = { pos: b, line: a.line + 1, fit, run, dem: a.dem + d, prev: a, r, flagged, ls: ls ? r * ls : 0 };
        if (forced) { const cur = finals.get(node.line); if (!cur || node.dem < cur.dem) finals.set(node.line, node); continue; }
        const k = node.line + '|' + fit + '|' + run;
        const cur = next.get(k); if (!cur || node.dem < cur.dem) next.set(k, node);
      }
      active = keep.concat([...next.values()]);
      if (!active.length) break;
    }
    if (!finals.size) return null;
    const unwind = (node) => { const out = []; for (let x = node; x && x.pos >= 0; x = x.prev) out.push({ pos: x.pos, r: x.r, ls: x.ls }); return out.reverse(); };
    const byLines = new Map(); for (const [ln, node] of finals) byLines.set(ln, { dem: node.dem, breaks: unwind(node) });
    return byLines;
  };

  // greedy last resort (a box wider than the measure, e.g. a URL): first-fit, shrink to -1, overfull allowed
  const greedy = (items, widthAt) => {
    const n = items.length; const breaks = []; let line = 0, s = 0;
    while (s < n - 2) {
      let w = 0, st = 0, sh = 0, lastLegal = -1, lastR = 0, i = s;
      for (; i < n; i++) {
        const it = items[i]; const L = widthAt(line);
        const legal = (it.t === 'glue' && !it.nb && i > s) || (it.t === 'pen' && it.p < INF);
        if (legal) { const ww = w + (it.t === 'pen' ? it.w : 0); const r = ww <= L ? (st > 0 ? (L - ww) / st : 0) : (sh > 0 ? (L - ww) / sh : -INF);
          if (r >= -1 || lastLegal < 0) { lastLegal = i; lastR = Math.max(-1, Math.min(r, 99)); } if (ww > L && lastLegal < i) break; if (it.t === 'pen' && it.p <= -INF) break; }
        if (it.t !== 'pen') { w += it.w; if (it.t === 'glue') { st += it.st; sh += it.sh; } }
        if (w > widthAt(line) + 0.001 && lastLegal >= 0 && lastLegal < i) break;
      }
      if (lastLegal < 0) lastLegal = i;
      breaks.push({ pos: lastLegal, r: lastR }); line++;
      s = lastLegal + 1; while (s < n && items[s].t === 'glue' && !items[s].fin) s++;
      if (items[lastLegal].fin || lastLegal >= n - 1) break;
    }
    return breaks;
  };

  // ---------- rendering ----------
  const sliceInline = (container, sn, so, en, eo) => {
    const r = document.createRange(); r.setStart(sn, so); r.setEnd(en, eo);
    let frag = r.cloneContents();
    let anc = r.commonAncestorContainer; if (anc.nodeType === 3) anc = anc.parentNode;
    while (anc && anc !== container) { const shell = anc.cloneNode(false); shell.appendChild(frag); frag = document.createDocumentFragment(); frag.appendChild(shell); anc = anc.parentNode; }
    return frag;
  };
  const lastText = (frag) => { const w = document.createTreeWalker(frag, TEXT); let n, last = null; while ((n = w.nextNode())) last = n; return last; };
  const renderLines = (container, nodes, items, breaks, widthAt, indentPx, dcHtml, baseLs, em, ragged, markerHtml) => {
    const out = []; const hyph = []; const rs = []; let lastRunt = false;
    let s = 0;
    breaks.forEach((bk, li) => {
      const b = bk.pos;
      // first box of the line
      let i = s; while (i < b && items[i].t !== 'box') i++;
      let j = b - 1; while (j > i && items[j].t !== 'box') j--;
      const first = items[i], last = items[j];
      const hy = items[b].t === 'pen' && items[b].hy;
      const isLast = !!items[b].fin;
      // natural width + spaces
      let nat = 0, g = 0, ch = 0;
      for (let k = i; k <= j; k++) { const it = items[k]; if (it.t === 'box') { nat += it.w; ch += it.c || 0; } else if (it.t === 'glue') { nat += it.w; g++; ch += 1; } }
      if (hy) { nat += items[b].w; ch += 1; }
      if (isLast && cfg.runt && nat < cfg.runt * em) lastRunt = true;
      const lsLine = bk.ls || 0;                           // emergency letter-spacing chosen by the DP for this line (px); a last line only has it when it had to shrink
      nat += lsLine * ch;
      const frag = sliceInline(container, nodes[first.ni], first.s, nodes[last.ni], last.e);
      if (hy) { const t = lastText(frag); if (t) t.data += HY; }
      const span = document.createElement('span'); span.className = 'ln' + (isLast ? ' last' : '') + (ragged ? ' rg' : '');
      if (li === 0 && markerHtml) span.insertAdjacentHTML('afterbegin', markerHtml);
      span.appendChild(frag);
      const L = widthAt(li);
      let style = '';
      if (li === 0 && indentPx) style += 'text-indent:' + indentPx.toFixed(3) + 'px;';
      // every justified line gets the word-spacing that makes its natural width (measure − bias);
      // the ragged last line only when it is over the measure (TeX lets the last line shrink)
      if (g > 0 && !ragged && (!isLast || nat > L - cfg.bias)) { const x = (L - nat - cfg.bias) / g; style += 'word-spacing:' + x.toFixed(3) + 'px;'; }
      // letter-spacing is inherited from a tracked paragraph, so a line that sets its own must add the paragraph's
      if (lsLine) style += 'letter-spacing:' + ((baseLs || 0) + lsLine).toFixed(3) + 'px;';
      if (lsLine) span.setAttribute('data-ls', (lsLine / em).toFixed(4));
      if (style) span.setAttribute('style', style);
      if (hy) span.setAttribute('data-hy', '1');
      span.setAttribute('data-r', (isLast ? 0 : bk.r).toFixed(2));
      span.setAttribute('data-nat', nat.toFixed(2) + '/' + L.toFixed(2));
      out.push(span.outerHTML); hyph.push(hy); rs.push(isLast ? 0 : bk.r);
      s = b + 1;
    });
    return { html: (dcHtml || '') + out.join(''), hyph, rs, runt: lastRunt };
  };

  // ---------- per element ----------
  const registry = {}; window.__kp = registry;
  const stats = { composed: 0, ragged: 0, lines: 0, hyphens: 0, lsLines: 0, fallback: 0, rungs: cfg.tolerance.map(() => 0), raggedRungs: (cfg.raggedTolerance || []).map(() => 0), variants: { 'l-': 0, 'l+': 0, tt: 0, lo: 0 }, maxR: 0, rs: [], spaceW: [], skipped: 0 };
  for (const el of els) {
    const eid = el.dataset.eid;
    const isLi = el.tagName === 'LI';
    const cs = getComputedStyle(el);
    const em = parseFloat(cs.fontSize);
    const lh = parseFloat(cs.lineHeight);
    // container of the text: the <li>'s text span (the marker span stays outside) or the <p> itself
    let container = el;
    if (isLi) { const spans = [...el.children].filter((c) => c.tagName === 'SPAN' && !c.classList.contains('ord-n')); if (spans.length !== 1) { stats.skipped++; continue; } container = spans[0]; }
    const rect = el.getBoundingClientRect();
    const padL = parseFloat(cs.paddingLeft) || 0, padR = parseFloat(cs.paddingRight) || 0;
    const Wfull = rect.width - padL - padR;
    let indent = parseFloat(cs.textIndent) || 0;
    // list marker: an explicit .ord-n span, or the li's ::before — becomes an inline-block at the head of line 0 in the hanging indent
    let markerHtml = '', markerW = 0;
    if (isLi) {
      const orn = [...el.children].find((c) => c.classList.contains('ord-n'));
      if (orn) { const mr = orn.getBoundingClientRect(); markerW = mr.width; const m = orn.cloneNode(true); m.classList.add('kp-marker'); markerHtml = m.outerHTML; orn.remove(); }
      else { const ps = getComputedStyle(el, '::before'); const ct = ps.content;
        if (ct && ct !== 'none' && ct !== 'normal') { const txt = ct.replace(/^["']|["']$/g, '');
          markerW = parseFloat(ps.width) || 0;
          markerHtml = '<span class="kp-marker" style="width:' + ps.width + ';color:' + ps.color + ';font-weight:' + ps.fontWeight + ';font-style:' + ps.fontStyle + '">' + txt.replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</span>'; } }
      if (!markerHtml) indent = 0;
    }
    // drop cap: explicit float replaces ::first-letter
    const dropcap = el.classList.contains('dropcap');
    // ----- clone into the rig, inside the ancestor chain -----
    rig.innerHTML = '';
    let host = rig;
    const chain = []; for (let a = el.parentElement; a && a !== flow; a = a.parentElement) chain.unshift(a);
    for (const a of chain) { const sh = a.cloneNode(false); host.appendChild(sh); host = sh; }
    const clone = el.cloneNode(true); clone.removeAttribute('data-eid');
    clone.style.cssText += ';white-space:nowrap;text-indent:0;width:max-content;hyphens:manual;-webkit-hyphens:manual;';
    host.appendChild(clone);
    const cloneContainer = isLi ? [...clone.children].filter((c) => c.tagName === 'SPAN' && !c.classList.contains('ord-n'))[0] : clone;
    const nodes = textNodes(container), cnodes = textNodes(cloneContainer);
    if (!nodes.length || nodes.length !== cnodes.length) { stats.skipped++; continue; }
    let firstSkip = 0, dcHtml = '', dcW = 0, dcLines = 0;
    if (dropcap) {
      // leading punctuation + first letter, as ::first-letter would take
      const d0 = nodes[0].data; let k = 0; while (k < d0.length && isPunct(d0[k])) k++; if (k < d0.length) k++;
      firstSkip = k;
      const dcText = d0.slice(0, k);
      // measure the float in a block-width clone (width matters only for the float's own box)
      const probe = clone.cloneNode(true); probe.classList.add('kp'); probe.style.cssText += ';width:' + Wfull + 'px;white-space:normal;';
      const pn = textNodes(isLi ? probe : probe)[0]; pn.data = pn.data.slice(k);
      const dc = document.createElement('span'); dc.className = 'dc'; dc.textContent = dcText; probe.insertBefore(dc, probe.firstChild);
      host.appendChild(probe);
      const dr = dc.getBoundingClientRect(); const dcs = getComputedStyle(dc);
      dcW = dr.width + (parseFloat(dcs.marginLeft) || 0) + (parseFloat(dcs.marginRight) || 0);
      const dcTop = (parseFloat(dcs.marginTop) || 0); const dcBottom = dcTop + dr.height + (parseFloat(dcs.marginBottom) || 0);
      dcLines = Math.ceil((dcBottom - 0.01) / lh);
      probe.remove();
      dcHtml = dc.outerHTML;
    }
    const widthAt = (li) => Wfull - (li === 0 ? indent + markerW : 0) - (li < dcLines ? dcW : 0);
    const ragged = getComputedStyle(el).textAlign !== 'justify';
    const rskip = ragged ? cfg.raggedSkip * em : 0;
    const ladder = ragged ? cfg.raggedTolerance : cfg.tolerance;
    const items = tokenise(nodes, cnodes, firstSkip, ragged);
    if (items.length < 3) { stats.skipped++; continue; }
    if (cfg.debugEid === eid) window.__kpItems = items.map((it) => ({ ...it, text: it.t === 'box' ? nodes[it.ni].data.slice(it.s, it.e) : it.t === 'glue' ? '·' : (it.hy ? '-' : it.fin ? '¶' : '|') }));
    for (const it of items) if (it.t === 'glue' && !it.fin) stats.spaceW.push(it.w);
    // ----- compose: tolerance ladder -----
    // The first two rungs are both solved and the lower total demerits wins: TeX's own
    // pass structure would take any rung-1 setting over any rung-2 one, which lets a runt
    // ("it." alone on the last line, 20 000 demerits) or a hyphen ladder survive when one
    // line at |r| = 1.1 would have cured it. Later rungs are fallbacks only.
    const solved = new Map();
    const solveRung = (t) => { if (!solved.has(t)) solved.set(t, kp(items, widthAt, ladder[t], em, rskip)); return solved.get(t); };
    const bestOf = (byLines) => { let b = null, n = 0; if (byLines) for (const [ln, sol] of byLines) if (!b || sol.dem < b.dem) { b = sol; n = ln; } return b && { best: b, n0: n }; };
    let pick = null, rung = -1;
    for (let t = 0; t < Math.min(2, ladder.length); t++) { const c = bestOf(solveRung(t)); if (c && (!pick || c.best.dem < pick.best.dem)) { pick = c; rung = t; } }
    for (let t = 2; !pick && t < ladder.length; t++) { const c = bestOf(solveRung(t)); if (c) { pick = c; rung = t; } }
    let best, n0;
    if (pick) { ({ best, n0 } = pick); if (ragged) stats.raggedRungs[rung]++; else stats.rungs[rung]++; }
    else { best = { dem: Infinity, breaks: greedy(items, widthAt) }; n0 = best.breaks.length; stats.fallback++; }
    const maxAbsR = (br) => br.reduce((m, x, i) => (i === br.length - 1 ? m : Math.max(m, Math.abs(x.r))), 0);
    const meanAbsR = (br) => br.length > 1 ? br.slice(0, -1).reduce((a, x) => a + Math.abs(x.r), 0) / (br.length - 1) : 0;
    const baseMaxR = maxAbsR(best.breaks), baseMeanR = meanAbsR(best.breaks);
    const normal = renderLines(container, nodes, items, best.breaks, widthAt, indent, dcHtml, 0, em, ragged, markerHtml);
    const entry = { n: n0, hyph: normal.hyph, rs: normal.rs, maxR: baseMaxR, rung, variants: {} };
    // ----- \\looseness variants: -1 / +1 lines at the tolerance ladder up to variantMaxR -----
    if (cfg.variants && n0 >= 2) {
      const want = { 'l-': n0 - 1, 'l+': n0 + 1 };
      const solAt = solveRung;
      for (const [name, ln] of Object.entries(want)) {
        if (ln < 1) continue;
        let sol = null;
        for (let t = 0; t < ladder.length; t++) { const tol = ladder[t]; if (tol.r > cfg.variantMaxR && tol.r > baseMaxR) break; const s = solAt(t); if (s && s.has(ln)) { sol = s.get(ln); break; } }
        if (!sol) continue;
        const mr = maxAbsR(sol.breaks); const cost = costOf('l', mr, baseMaxR, meanAbsR(sol.breaks), baseMeanR); if (!isFinite(cost)) continue;
        const r = renderLines(container, nodes, items, sol.breaks, widthAt, indent, dcHtml, 0, em, ragged, markerHtml);
        entry.variants[name] = { n: ln, cost: cost + (r.runt && !normal.runt ? cfg.runtCost : 0), maxR: mr, hyph: r.hyph, rs: r.rs, html: r.html, dir: ln - n0 };
        stats.variants[name]++;
      }
      // tracking re-composition only where looseness could not deliver that direction
      if (cfg.tracking) for (const [name, tr] of Object.entries(cfg.tracking)) {
        const ln = n0 + tr.dir; if (ln < 1) continue;
        if (Object.values(entry.variants).some((v) => v.dir === tr.dir)) continue;
        // letter-spacing widens every character, the space included; the class's word-spacing is
        // irrelevant here because every composed line sets its own (an override, not an addition)
        const ls = tr.ls * em;
        const items2 = items.map((it) => { if (it.t === 'box') return { ...it, w: it.w + ls * (it.e - it.s) }; if (it.t === 'glue' && !it.fin) return { ...it, w: it.w + ls, st: ragged ? 0 : (it.w + ls) * cfg.stretch, sh: ragged ? 0 : (it.w + ls) * cfg.shrink }; if (it.t === 'pen' && it.hy) return { ...it, w: it.w + ls }; return it; });
        let sol = null;
        // tracking is itself the emergency: a tracked re-composition never adds the per-line letter-spacing rung on top
        for (const tol of ladder.filter((t) => !t.ls)) { if (tol.r > cfg.variantMaxR && tol.r > baseMaxR) break; const s = kp(items2, widthAt, tol, em, rskip); if (s && s.has(ln)) { sol = s.get(ln); break; } }
        if (!sol) continue;
        const mr = maxAbsR(sol.breaks); const cost = costOf('t', mr, baseMaxR, meanAbsR(sol.breaks), baseMeanR); if (!isFinite(cost)) continue;
        const r = renderLines(container, nodes, items2, sol.breaks, widthAt, indent, dcHtml, ls, em, ragged, markerHtml);
        entry.variants[name] = { n: ln, cost: cost + (r.runt && !normal.runt ? cfg.runtCost : 0), maxR: mr, hyph: r.hyph, rs: r.rs, html: r.html, dir: tr.dir, fix: name };
        stats.variants[name]++;
      }
    }
    // ----- apply the normal setting to the live element -----
    container.innerHTML = normal.html;
    el.classList.add('kp');
    if (isLi) container.classList.add('kpb');
    registry[eid] = entry;
    stats.composed++; if (ragged) stats.ragged++; stats.lines += n0; if (normal.runt) stats.runts = (stats.runts || 0) + 1; stats.hyphens += normal.hyph.filter(Boolean).length; stats.lsLines += best.breaks.filter((b) => b.ls).length;
    if (!ragged) { stats.maxR = Math.max(stats.maxR, baseMaxR); for (const r of normal.rs.slice(0, -1)) stats.rs.push(+r.toFixed(3)); }
  }
  rig.remove();
  stats.spaceW.sort((a, b) => a - b); stats.medianSpacePx = stats.spaceW.length ? stats.spaceW[Math.floor(stats.spaceW.length / 2)] : 0; delete stats.spaceW;
  stats.ms = Math.round(performance.now() - t0);
  return stats;
}`;
