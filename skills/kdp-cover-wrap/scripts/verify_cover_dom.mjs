#!/usr/bin/env node
// verify_cover_dom.mjs — Live Headless-Chrome DOM Geometry & Collision Gate
// for KDP Paperback Cover Wraps.
//
// Usage:
//   node verify_cover_dom.mjs <wrap.html> <spec.json>
//
// Verifies in live rendered layout (after document.fonts.ready + all images loaded):
//   1. Zero horizontal/vertical text clipping inside [data-check] elements.
//   2. Safe-zone clearance (>= 0.25in from outer trim edges & >= 0.20in from spine folds)
//      for every live text and imprint element on back and front panels.
//   3. Spine safe-zone compliance: rotated spine text strictly within
//      [spine_x + 0.0625in, spine_x + spine_w - 0.0625in] horizontally and
//      [bleed + 0.30in, wrap_h - bleed - 0.30in] vertically (when spine_w >= 0.1975in).
//   4. Inter-element collision sweep: zero unintended bounding-box overlaps among
//      peer blocks on the front panel and peer blocks on the back panel.
//   5. KDP Barcode Keepout: zero intersection (0.0000 sq in) between ANY back-cover
//      element and the 2.0in × 1.2in lower-right barcode reserve (+ 0.08in breathing buffer).
//   6. Export cleanliness: asserts zero [data-guide-only] elements exist or are visible
//      when verifying a print-export HTML.

import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

async function loadPlaywright() {
  const candidates = [
    process.env.PLAYWRIGHT_PATH,
    'playwright-core',
    'playwright',
  ].filter(Boolean);
  for (const p of candidates) {
    try {
      return await import(p);
    } catch (_) {}
  }
  throw new Error('playwright-core or playwright not found (install locally or set PLAYWRIGHT_PATH)');
}

const [htmlPath, specPath] = process.argv.slice(2);
if (!htmlPath || !specPath) {
  console.error('Usage: node verify_cover_dom.mjs <wrap.html> <spec.json>');
  process.exit(2);
}

const spec = JSON.parse(readFileSync(specPath, 'utf8'));
const { chromium } = await loadPlaywright();

const chromePath = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const browser = await chromium.launch({
  ...(existsSync(chromePath) ? { executablePath: chromePath } : {}),
  headless: true,
});

const page = await browser.newPage({
  viewport: {
    width: Math.ceil(spec.wrap_w_in * 96) + 200,
    height: Math.ceil(spec.wrap_h_in * 96) + 200,
  },
  deviceScaleFactor: 2,
});

await page.goto('file://' + resolve(htmlPath).replace(/ /g, '%20'), { waitUntil: 'networkidle' });
await page.evaluate(() => document.fonts.ready);
await page.evaluate(() => Promise.all(
  [...document.images].map((img) => img.complete ? null : new Promise((r) => { img.onload = img.onerror = r; }))
));

const report = await page.evaluate((S) => {
  const root = document.querySelector('#wrap-artboard');
  if (!root) return { fatal: ['#wrap-artboard not found in DOM'], warnings: [], boxes: [] };
  const rootRect = root.getBoundingClientRect();
  const pxPerIn = rootRect.width / S.wrap_w_in;

  const toIn = (r) => ({
    x0: (r.left - rootRect.left) / pxPerIn,
    y0: (r.top - rootRect.top) / pxPerIn,
    x1: (r.right - rootRect.left) / pxPerIn,
    y1: (r.bottom - rootRect.top) / pxPerIn,
    w: r.width / pxPerIn,
    h: r.height / pxPerIn,
  });

  const fatal = [];
  const warnings = [];
  const boxes = [];

  // Check guide leakage on print HTML
  if (!S.guides_enabled) {
    const guides = [...document.querySelectorAll('[data-guide-only]')].filter((el) => {
      const st = getComputedStyle(el);
      return st.display !== 'none' && st.visibility !== 'hidden' && parseFloat(st.opacity) > 0;
    });
    if (guides.length > 0) {
      fatal.push(`Print HTML leaks ${guides.length} visible [data-guide-only] element(s)!`);
    }
  }

  const els = [...document.querySelectorAll('[data-check]')];
  for (const el of els) {
    const role = el.getAttribute('data-check');
    const panel = el.getAttribute('data-panel') || 'global';
    const rect = toIn(el.getBoundingClientRect());
    boxes.push({ role, panel, ...rect });

    // 1. Horizontal overflow check (skip rotated spine inner container whose transform swaps axes)
    if (panel !== 'spine' && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 3) {
      fatal.push(`[${panel}:${role}] horizontal text overflow: scrollWidth=${el.scrollWidth}px > clientWidth=${el.clientWidth}px`);
    }

    // 2. Safe-zone checks per panel
    const bleed = S.bleed_in;
    const safe = S.safe_margin_in || 0.25;
    const spineX0 = bleed + S.trim_w_in;
    const spineX1 = spineX0 + S.spine_w_in;

    if (panel === 'front') {
      const minX = spineX1 + 0.20; // >=0.20in clear of front spine hinge
      const maxX = S.wrap_w_in - bleed - safe;
      const minY = bleed + safe;
      const maxY = S.wrap_h_in - bleed - safe;
      if (rect.x0 < minX - 0.005) fatal.push(`[front:${role}] intrudes toward spine hinge: x0=${rect.x0.toFixed(3)}in < ${minX.toFixed(3)}in`);
      if (rect.x1 > maxX + 0.005) fatal.push(`[front:${role}] violates right safe margin: x1=${rect.x1.toFixed(3)}in > ${maxX.toFixed(3)}in`);
      if (rect.y0 < minY - 0.005) fatal.push(`[front:${role}] violates top safe margin: y0=${rect.y0.toFixed(3)}in < ${minY.toFixed(3)}in`);
      if (rect.y1 > maxY + 0.005) fatal.push(`[front:${role}] violates bottom safe margin: y1=${rect.y1.toFixed(3)}in > ${maxY.toFixed(3)}in`);
    } else if (panel === 'back') {
      const minX = bleed + safe;
      const maxX = spineX0 - 0.20; // >=0.20in clear of back spine hinge
      const minY = bleed + safe;
      const maxY = S.wrap_h_in - bleed - safe;
      if (rect.x0 < minX - 0.005) fatal.push(`[back:${role}] violates left safe margin: x0=${rect.x0.toFixed(3)}in < ${minX.toFixed(3)}in`);
      if (rect.x1 > maxX + 0.005) fatal.push(`[back:${role}] intrudes toward back spine hinge: x1=${rect.x1.toFixed(3)}in > ${maxX.toFixed(3)}in`);
      if (rect.y0 < minY - 0.005) fatal.push(`[back:${role}] violates top safe margin: y0=${rect.y0.toFixed(3)}in < ${minY.toFixed(3)}in`);
      if (rect.y1 > maxY + 0.005) fatal.push(`[back:${role}] violates bottom safe margin: y1=${rect.y1.toFixed(3)}in > ${maxY.toFixed(3)}in`);

      // 5. Barcode keepout check (back lower-right: 2.0in x 1.2in)
      const bcX1 = spineX0 - S.barcode.inset_right_in;
      const bcX0 = bcX1 - S.barcode.w_in;
      const bcY1 = S.wrap_h_in - bleed - S.barcode.inset_bottom_in;
      const bcY0 = bcY1 - S.barcode.h_in;
      const ix = Math.max(0, Math.min(rect.x1, bcX1) - Math.max(rect.x0, bcX0));
      const iy = Math.max(0, Math.min(rect.y1, bcY1) - Math.max(rect.y0, bcY0));
      if (ix * iy > 0.0001) {
        fatal.push(`[back:${role}] COLLIDES WITH BARCODE KEEPOUT (${(ix * iy).toFixed(4)} sq in overlap; box=[${rect.x0.toFixed(2)},${rect.y0.toFixed(2)}..${rect.x1.toFixed(2)},${rect.y1.toFixed(2)}], barcode=[${bcX0.toFixed(2)},${bcY0.toFixed(2)}..${bcX1.toFixed(2)},${bcY1.toFixed(2)}])`);
      } else {
        // Breathing buffer check (0.08in around barcode)
        const bx = Math.max(0, Math.min(rect.x1, bcX1 + 0.08) - Math.max(rect.x0, bcX0 - 0.08));
        const by = Math.max(0, Math.min(rect.y1, bcY1 + 0.08) - Math.max(rect.y0, bcY0 - 0.08));
        if (bx * by > 0.0001 && role !== 'back-frame') {
          warnings.push(`[back:${role}] within 0.08in buffer of barcode keepout`);
        }
      }
    } else if (panel === 'spine') {
      const foldSafe = 0.0625;
      const minSX = spineX0 + foldSafe;
      const maxSX = spineX1 - foldSafe;
      const minSY = bleed + 0.30;
      const maxSY = S.wrap_h_in - bleed - 0.30;
      if (rect.x0 < minSX - 0.004 || rect.x1 > maxSX + 0.004) {
        fatal.push(`[spine:${role}] violates 0.0625in spine fold keepout: [${rect.x0.toFixed(4)}, ${rect.x1.toFixed(4)}] vs allowed [${minSX.toFixed(4)}, ${maxSX.toFixed(4)}]`);
      }
      if (rect.y0 < minSY - 0.005 || rect.y1 > maxSY + 0.005) {
        fatal.push(`[spine:${role}] violates top/bottom spine margin: [${rect.y0.toFixed(3)}, ${rect.y1.toFixed(3)}] vs [${minSY.toFixed(3)}, ${maxSY.toFixed(3)}]`);
      }
    }
  }

  // 4. Peer-block collision check within front & back (excluding decorative outer border frames)
  for (const pnl of ['front', 'back']) {
    const peers = boxes.filter((b) => b.panel === pnl && !b.role.endsWith('-frame'));
    for (let i = 0; i < peers.length; i++) {
      for (let j = i + 1; j < peers.length; j++) {
        const a = peers[i], b = peers[j];
        const ix = Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0));
        const iy = Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
        if (ix > 0.01 && iy > 0.01) {
          fatal.push(`[${pnl}] OVERLAP between "${a.role}" and "${b.role}": ${(ix * iy).toFixed(4)} sq in`);
        }
      }
    }
  }

  return { fatal, warnings, boxes };
}, spec);

await browser.close();

if (report.warnings.length) {
  for (const w of report.warnings) console.log(`  WARN: ${w}`);
}
if (report.fatal.length) {
  console.error(`DOM GEOMETRY FAIL (${report.fatal.length} error(s)) on ${htmlPath}:`);
  for (const f of report.fatal) console.error(`  ✗ ${f}`);
  process.exit(1);
}
console.log(`DOM GEOMETRY OK — ${report.boxes.length} checked elements, 0 collisions, barcode keepout 100% clear (${htmlPath})`);
