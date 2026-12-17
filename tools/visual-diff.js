#!/usr/bin/env node
/* Visual diff: screenshots two builds of the same pages at the four Webflow widths and reports
   how many pixels differ per page and width. Usage:
     node tools/visual-diff.js shoot <baseUrl> <outDir> [pages.txt]
     node tools/visual-diff.js compare <dirA> <dirB> <reportDir> [threshold=0.1]
   pages.txt: one path per line ("/" , "/about/"). Needs playwright; compare also needs pixelmatch + pngjs
   (npm i pixelmatch@5 pngjs in a scratch dir, then NODE_PATH=<that>/node_modules). */
const fs = require('fs'), path = require('path');
const WIDTHS = [1440, 991, 767, 479];
const slug = p => (p.replace(/^\/|\/$/g, '').replace(/\//g, '__') || 'home');
async function shoot(base, out, pagesFile) {
  const { chromium } = require('playwright');
  const pages = pagesFile ? fs.readFileSync(pagesFile, 'utf8').split('\n').map(s => s.trim()).filter(Boolean) : ['/'];
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  for (const w of WIDTHS) {
    const ctx = await b.newContext({ viewport: { width: w, height: 900 }, deviceScaleFactor: 1, reducedMotion: 'reduce' });
    for (const pg of pages) {
      const p = await ctx.newPage();
      await p.goto(base.replace(/\/$/, '') + pg, { waitUntil: 'load' });
      await p.addStyleTag({ content: '*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important} video{visibility:hidden!important}' });
      await p.evaluate(async () => { await document.fonts.ready; document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager');
        await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r }))) });
      await p.screenshot({ path: path.join(out, `${slug(pg)}@${w}.png`), fullPage: true });
      await p.close();
    }
    await ctx.close();
  }
  await b.close(); console.log('shot', pages.length, 'pages x', WIDTHS.length, 'widths ->', out);
}
function compare(a, b, rep, threshold) {
  const { PNG } = require('pngjs'); const pixelmatch = require('pixelmatch');
  fs.mkdirSync(rep, { recursive: true }); const rows = [];
  for (const f of fs.readdirSync(a).filter(f => f.endsWith('.png')).sort()) {
    if (!fs.existsSync(path.join(b, f))) { rows.push({ file: f, status: 'missing in B' }); continue }
    const A = PNG.sync.read(fs.readFileSync(path.join(a, f))), B = PNG.sync.read(fs.readFileSync(path.join(b, f)));
    const w = Math.min(A.width, B.width), h = Math.min(A.height, B.height);
    const crop = im => { if (im.width === w && im.height === h) return im.data; const o = Buffer.alloc(w * h * 4); for (let y = 0; y < h; y++) im.data.copy(o, y * w * 4, y * im.width * 4, y * im.width * 4 + w * 4); return o };
    const diff = new PNG({ width: w, height: h });
    const n = pixelmatch(crop(A), crop(B), diff.data, w, h, { threshold });
    const row = { file: f, diffPixels: n, pct: +(100 * n / (w * h)).toFixed(3), heightA: A.height, heightB: B.height };
    if (n || A.height !== B.height) { fs.writeFileSync(path.join(rep, f.replace('.png', '.diff.png')), PNG.sync.write(diff));
      // first differing row helps find the section
      let y0 = -1; for (let y = 0; y < h && y0 < 0; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 4; if (diff.data[i] === 255 && diff.data[i + 1] === 0) { y0 = y; break } } row.firstDiffY = y0 }
    rows.push(row);
  }
  fs.writeFileSync(path.join(rep, 'report.json'), JSON.stringify(rows, null, 1));
  const bad = rows.filter(r => r.status || r.diffPixels || r.heightA !== r.heightB);
  console.log(`${rows.length} shots, ${rows.length - bad.length} identical, ${bad.length} differ`);
  for (const r of bad) console.log(' ', r.file, r.status || `${r.pct}% (${r.diffPixels}px) height ${r.heightA}->${r.heightB} firstY ${r.firstDiffY}`);
  process.exit(bad.length ? 1 : 0);
}
const [cmd, x, y, z, t] = process.argv.slice(2);
if (cmd === 'shoot') shoot(x, y, z); else if (cmd === 'compare') compare(x, y, z, t ? +t : 0.1); else { console.log('usage: shoot|compare'); process.exit(2) }
