// Reads the effective (post-cascade) token values per colour mode from the rendered prototype.
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const site = process.argv[2], out = process.argv[3];
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
  await p.goto(site);
  const data = await p.evaluate(() => {
    const names = new Set();
    for (const ss of document.styleSheets) { let rules; try { rules = ss.cssRules } catch (e) { continue }
      const walk = rs => { for (const r of rs) { if (r.cssRules) walk(r.cssRules); if (r.style) for (const n of r.style) if (n.startsWith('--')) names.add(n) } };
      walk(rules) }
    const raw = {};  // declared (unresolved) values at root
    const root = getComputedStyle(document.documentElement);
    const modes = ['cream', 'white', 'tint', 'forest', 'sage'];
    const res = { root: {}, modes: {} };
    for (const n of names) res.root[n] = root.getPropertyValue(n).trim();
    for (const m of modes) {
      const d = document.createElement('div'); d.className = 'color-mode-' + m; document.body.appendChild(d);
      const cs = getComputedStyle(d); res.modes[m] = {};
      for (const n of names) res.modes[m][n] = cs.getPropertyValue(n).trim();
      d.remove();
    }
    return res;
  });
  fs.writeFileSync(out, JSON.stringify(data, null, 1)); await b.close();
})();
