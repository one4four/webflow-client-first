#!/usr/bin/env node
/* Rendered comparison of a Webflow staging site (WS) against the code prototype (CP), page by page.
   For each page pair it reports sideways overflow on both and every section_* class whose rendered
   height differs by more than the tolerance, or that exists on one side only.
   Usage:
     node tools/staging/section_compare.js <wsBase> <cpBase> <pairs.txt> [width=1440] [tolerancePx=12]
   pairs.txt: one pair per line, "<ws path> <cp path>", e.g. "/about /about/index.html".
   Serve the prototype locally first (python3 -m http.server). Run at 1440, 991, 767 and 479.
   Run after the first page is built and after every staging publish (fidelity system, Dec 22 root causes). */
const fs = require('fs');
const [ws, cp, pairsFile, W = '1440', TOL = '12'] = process.argv.slice(2);
if (!ws || !cp || !pairsFile) { console.error('usage: section_compare.js <wsBase> <cpBase> <pairs.txt> [width] [tol]'); process.exit(2); }
const pairs = fs.readFileSync(pairsFile, 'utf8').split('\n').map(l => l.trim().split(/\s+/)).filter(x => x.length === 2);
(async () => {
  const { chromium } = require('playwright');
  const b = await chromium.launch();
  const measure = async url => {
    const c = await b.newContext({ viewport: { width: +W, height: 900 } });
    const p = await c.newPage();
    await require('./real_fonts').realFonts(p);
    for (let k = 0; k < 2; k++) { try { await p.goto(url, { waitUntil: 'load', timeout: 25000 }); break; } catch (e) {} }
    await p.waitForTimeout(700);
    const r = await p.evaluate(() => ({
      overflow: document.documentElement.scrollWidth - innerWidth,
      sections: Object.fromEntries([...document.querySelectorAll('[class*="section_"]')]
        .filter(e => /(^| )section_/.test(e.className))
        .map(e => [e.className.match(/section_[\w-]+/)[0], Math.round(e.getBoundingClientRect().height)]))
    }));
    await c.close(); return r;
  };
  const out = []; const q = [...pairs]; let issues = 0;
  await Promise.all([1, 2, 3].map(async () => {
    while (q.length) {
      const [a, z] = q.shift();
      const w = await measure(ws.replace(/\/$/, '') + a), d = await measure(cp.replace(/\/$/, '') + z);
      let line = `${a} overflow WS ${w.overflow} CP ${d.overflow}`;
      if (w.overflow > 0) issues++;
      for (const k of new Set([...Object.keys(d.sections), ...Object.keys(w.sections)])) {
        const x = (w.sections[k] ?? 0) - (d.sections[k] ?? 0);
        if (Math.abs(x) > +TOL) { issues++; line += ` | ${k} WS ${w.sections[k] ?? 'MISSING'} CP ${d.sections[k] ?? 'none'}`; }
      }
      out.push(line);
    }
  }));
  console.log('WIDTH', W); console.log(out.sort().join('\n')); console.log(issues, 'differences');
  await b.close(); process.exit(issues ? 1 : 0);
})();
