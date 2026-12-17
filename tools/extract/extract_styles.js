// Per-rule longhand declarations from the browser's CSSOM (the browser expands shorthands).
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage(); await p.goto(process.argv[2]);
  const rules = await p.evaluate(() => { const out = [];
    const walk = (rs, media) => { for (const r of rs) {
      if (r.type === 4) walk(r.cssRules, r.conditionText); else if (r.type === 12) walk(r.cssRules, media);
      else if (r.type === 1) { const d = {}; const unresolved = [];
        for (const n of r.style) { if (n.startsWith('--')) { d[n] = r.style.getPropertyValue(n).trim(); continue }
          const v = r.style.getPropertyValue(n); if (v === '') unresolved.push(n); else d[n] = v + (r.style.getPropertyPriority(n) ? ' !important' : '') }
        out.push({ selector: r.selectorText, media: media || null, decl: d, unresolved, text: unresolved.length ? r.style.cssText : undefined }) }
      else if (r.type === 7) out.push({ keyframes: r.name, text: r.cssText }) } };
    for (const ss of document.styleSheets) { try { walk(ss.cssRules, null) } catch (e) {} }
    return out; });
  fs.writeFileSync(process.argv[3], JSON.stringify(rules)); console.log(rules.length, 'rules'); await b.close();
})();
