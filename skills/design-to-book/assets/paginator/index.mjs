// index.mjs — the pagination engine, end to end:
//   measure galley  →  solve page breaks globally  →  apply plan to the DOM  →  HTML
// The caller renders the returned HTML with Paged.js and runs VERIFY_JS on the result.
import { writeFileSync } from 'node:fs';
import { galleyHtml, measureGalley, VARIANTS } from './galley.mjs';
import { COMPOSER_CSS, DEFAULT_COMPOSE } from './compose.mjs';
import { solve, describePlan } from './solver.mjs';
import { APPLY_JS, pageStartsFromPlan, ENGINE_CSS } from './apply.mjs';
export { VERIFY_JS } from './verify.mjs';
export { ENGINE_CSS, VARIANTS, describePlan, COMPOSER_CSS, DEFAULT_COMPOSE };

/**
 * @param {object} a
 * @param {import('playwright-core').Browser} a.browser  launched Chromium
 * @param {string} a.head        <style>/<link> markup: fonts + the production CSS + ENGINE_CSS
 * @param {string} a.flow        the interior body markup (a single .flow element)
 * @param {number} a.width       Paged.js column width in px (page width − left − right margins)
 * @param {number} a.height      Paged.js content height in px (page height − top − bottom margins)
 * @param {string} a.galleyPath  where to write the galley HTML (must sit where fonts/ resolves)
 * @param {string} [a.modelPath]  optional: write the measured model (blocks, lh, H) as JSON for offline solver runs
 * @param {object} [a.solver]    solver options: weights, minFrag, minStub, eps, maxDelta
 * @param {boolean} [a.snapUnits]  move openers/quotes/scene-breaks/lists to the nearest whole line (default true)
 * @param {object} [a.variantCost] { '':0, tt:1, lo:1, TT:9, LO:9 } — cost of each tracking variant per paragraph
 * @param {string} [a.lang]      html lang (hyphenation dictionary)
 * @param {boolean|object} [a.compose]  run the Knuth–Plass paragraph composer first (compose.mjs); an object overrides DEFAULT_COMPOSE
 */
export async function paginate({ browser, head, flow, width, height, galleyPath, modelPath = null, solver = {}, snapUnits = true, variantCost, lang = 'en', compose = false, log = console.log }) {
  const t0 = Date.now();
  writeFileSync(galleyPath, galleyHtml({ head, flow, width, lang }));
  const { page, blocks, lh, snaps, composer } = await measureGalley(browser, galleyPath, { snapUnits, compose, ...(variantCost ? { variantCost } : {}) });
  const t1 = Date.now();
  const nPara = blocks.filter((b) => b.splittable).length;
  const movable = blocks.filter((b) => b.splittable && b.v.some((v, i) => i && v.n !== b.v[0].n)).length;
  if (composer) {
    const rs = composer.rs; const abs = rs.map(Math.abs).sort((a, b) => a - b); const p95 = abs.length ? abs[Math.floor(abs.length * 0.95)] : 0;
    log(`composer: ${composer.composed} paragraphs (${composer.ragged} ragged, ${composer.lines} lines, ${composer.hyphens} hyphenated ends, ${composer.lsLines} letter-spaced, ${composer.fallback} greedy fallback), ` +
      `tolerance rungs ${composer.rungs.join('/')}, max |r| ${composer.maxR.toFixed(2)}, p95 |r| ${p95.toFixed(2)}, ` +
      `variants l−/l+/tt/lo ${composer.variants['l-']}/${composer.variants['l+']}/${composer.variants.tt}/${composer.variants.lo} — ${(composer.ms / 1000).toFixed(1)}s`);
  }
  if (snaps.length) log(`grid: ${snaps.length} unit(s) snapped to the leading — ` + snaps.map((x) => `${x.kind}:${x.eid}${x.deltaLines >= 0 ? '+' : ''}${x.deltaLines}L`).join(' '));
  log(`galley: ${blocks.length} blocks (${nPara} paragraphs/items, ${movable} movable by a nudge), lh ${lh.toFixed(3)}px, H ${height}px = ${(height / lh).toFixed(2)} lines — ${((t1 - t0) / 1000).toFixed(1)}s`);
  if (modelPath) writeFileSync(modelPath, JSON.stringify({ blocks, lh, H: height }));
  const plan = solve({ blocks, lh, H: height }, solver);
  const t2 = Date.now();
  const nudges = Object.entries(plan.variants).filter(([, v]) => v);
  log(`solver: ${plan.pages.length} pages, cost ${plan.cost.toFixed(1)}, ${nudges.length} nudge(s) — ${((t2 - t1) / 1000).toFixed(1)}s`);
  const pageStarts = pageStartsFromPlan(plan, blocks);
  const variants = {};
  for (const [eid, vi] of nudges) variants[eid] = blocks.find((b) => b.eid === eid).v[vi].name;
  const applied = await page.evaluate(`(${APPLY_JS})(${JSON.stringify({ variants, pageStarts })})`);
  await page.close();
  if (applied.errors.length) log('apply: ' + applied.errors.length + ' problem(s)\n  ' + applied.errors.join('\n  '));
  return { html: applied.html, plan, blocks, lh, snaps, pageStarts, variants, applyErrors: applied.errors, composer,
    timings: { galley: t1 - t0, solve: t2 - t1, apply: Date.now() - t2 } };
}
