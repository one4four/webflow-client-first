// Pass 6: remove CSS rules that match no element on any page (JavaScript ON, after load), unless a class in the
// selector is named in any script (JS-toggled state). Usage: node pass06_dead_rules.js <baseUrl> <site> <pages.txt> <report.json>
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
(async () => {
  const [base, site, pagesFile, reportPath] = process.argv.slice(2);
  const cssPath = path.join(site, 'css/site.css'); const css = fs.readFileSync(cssPath, 'utf8');
  const blank = css.replace(/\/\*[\s\S]*?\*\//g, m => ' '.repeat(m.length));
  const pages = fs.readFileSync(pagesFile, 'utf8').split('\n').map(s => s.trim()).filter(Boolean);
  // script text: js files + inline scripts
  let js = ''; const walk = d => { for (const f of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, f.name);
    if (f.isDirectory()) walk(p); else if (/\.js$/.test(f.name)) js += fs.readFileSync(p, 'utf8'); else if (/\.html$/.test(f.name)) js += (fs.readFileSync(p, 'utf8').match(/<script[\s\S]*?<\/script>/g) || []).join('\n') } }; walk(site);
  const rules = []; const re = /([^{}]+)\{([^{}]*)\}/g; let m;
  while ((m = re.exec(blank))) { let sel = m[1]; let off = 0; if (sel.includes(';') && !sel.trim().startsWith('@')) { off = sel.lastIndexOf(';') + 1; sel = sel.slice(off) }
    const t = sel.trim(); if (!t || t.startsWith('@') || /^(from|to|\d+%)/.test(t)) continue;
    rules.push({ start: m.index + off, end: re.lastIndex, sel: t, parts: t.split(',').map(s => s.trim()).filter(Boolean) }) }
  const test = s => s.replace(/::?(before|after|placeholder|selection|marker|-webkit-[\w-]+)/g, '').replace(/:(hover|focus-visible|focus-within|focus|active|visited|disabled|checked|target)/g, '').trim() || '*';
  const all = [...new Set(rules.flatMap(r => r.parts.map(test)))];
  const hit = new Set(); const b = await chromium.launch();
  for (const pg of pages) { const p = await b.newPage(); await p.goto(base + pg, { waitUntil: 'load' }); await p.waitForTimeout(400);
    const h = await p.evaluate(sels => sels.filter(s => { try { return !!document.querySelector(s) } catch (e) { return true } }), all);
    h.forEach(s => hit.add(s)); await p.close() }
  await b.close();
  const jsNamed = s => (s.match(/\.([\w-]+)/g) || []).some(c => js.includes(c.slice(1)));
  // only custom component rules are removable: tags, colour modes, rich text and Client-First utilities (no underscore) belong to the Style Guide
  const custom = s => /\.[\w-]*_[\w-]+/.test(s) && !/text-rich-text/.test(s);
  const dead = rules.filter(r => r.parts.every(p => custom(p) && !hit.has(test(p)) && !jsNamed(p)));
  const keptJs = rules.filter(r => r.parts.every(p => !hit.has(test(p))) && r.parts.some(jsNamed));
  let out = ''; let pos = 0; for (const r of dead) { out += css.slice(pos, r.start); pos = r.end } out += css.slice(pos);
  fs.writeFileSync(cssPath, out);
  fs.writeFileSync(reportPath, JSON.stringify({ removed: dead.map(r => r.sel), kept_js_state: keptJs.map(r => r.sel) }, null, 1));
  console.log('rules', rules.length, 'removed', dead.length, 'unmatched but kept (named in scripts)', keptJs.length, 'bytes', css.length, '->', out.length);
})();
