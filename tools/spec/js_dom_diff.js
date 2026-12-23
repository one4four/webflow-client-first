#!/usr/bin/env node
/* Script-made parts: what exists on a prototype page only because a script ran.

   The spec is read with JavaScript off (gen_pages.js), so anything a script builds or changes never reaches
   the spec, and so never reaches Webflow. On Elevation Health (Dec 2026) that lost the "Show all questions"
   control, image zoom wrappers and the product media, and nobody was told. This lists them before the build,
   so each one gets a decision: native element, Webflow Interaction, approved snippet, or dropped with a yes.

   Usage: node tools/spec/js_dom_diff.js <cpBase> <pages.txt> [--md out.md] [--proto-class regex]
   pages.txt: one prototype path per line. Exit 1 when any page has script-made parts. */
const fs = require('fs');
function snapshot(PROTO) {
  const proto = new RegExp(PROTO);
  const sig = el => { const c = [...el.classList].join('.'); return el.tagName.toLowerCase() + (c ? '.' + c : ''); };
  const path = el => { const p = []; for (let n = el; n && n !== document.body && p.length < 3; n = n.parentElement) p.unshift(sig(n)); return p.join(' > '); };
  const els = {}, handlers = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(el.tagName) || el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue;
    if ([...el.classList].some(c => proto.test(c)) || el.closest('[class]') && [...el.closest('[class]').classList].some(c => proto.test(c))) continue;
    let skip = false; for (let n = el; n && n !== document.body; n = n.parentElement) if ([...n.classList].some(c => proto.test(c))) skip = true;
    if (skip) continue;
    const k = path(el); els[k] = (els[k] || 0) + 1;
    for (const a of el.attributes) if (/^on/.test(a.name)) handlers.push(`${sig(el)} ${a.name}`);
  }
  const text = document.body.innerText.replace(/\s+/g, ' ').trim().length;
  return { els, handlers, text };
}
(async () => {
  const a = process.argv.slice(2), pos = [], opt = {};
  for (let i = 0; i < a.length; i++) a[i].startsWith('--') ? (opt[a[i].slice(2)] = a[++i]) : pos.push(a[i]);
  const [base, pagesFile] = pos;
  if (!base || !pagesFile) { console.error('usage: js_dom_diff.js <cpBase> <pages.txt> [--md out.md]'); process.exit(2); }
  const protoRx = opt['proto-class'] || '^(proto-.*|stub-.*|flag-.*|review-.*|.*_proto)$';
  const pages = fs.readFileSync(pagesFile, 'utf8').split('\n').map(s => s.trim().split(/\s+/).pop()).filter(Boolean);
  const { chromium } = require('playwright');
  const b = await chromium.launch();
  const snap = async (url, js) => {
    const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, javaScriptEnabled: js });
    const p = await ctx.newPage();
    await p.goto(url, { waitUntil: 'load', timeout: 30000 });
    if (js) await p.waitForTimeout(600);
    const scripts = await p.$$eval('script', s => s.map(x => x.getAttribute('src') || (x.type === 'application/ld+json' ? null : 'inline')).filter(Boolean)).catch(() => []);
    const r = js ? await p.evaluate(`(${snapshot})(${JSON.stringify(protoRx)})`) : await p.evaluate(`(${snapshot})(${JSON.stringify(protoRx)})`).catch(() => null);
    await ctx.close(); return { ...r, scripts };
  };
  // with JavaScript off page.evaluate still runs (it is the page's own scripts that are off)
  const rows = []; const agg = new Map();
  for (const pg of pages) {
    const url = base.replace(/\/$/, '') + pg;
    const off = await snap(url, false), on = await snap(url, true);
    for (const k of new Set([...Object.keys(on.els), ...Object.keys(off.els)])) {
      const d = (on.els[k] || 0) - (off.els[k] || 0);
      if (d) { const kind = d > 0 ? 'added by script' : 'removed by script'; const id = kind + '\u0001' + k; const g = agg.get(id) || { kind, k, n: 0, pages: [] }; g.n += Math.abs(d); g.pages.push(pg); agg.set(id, g); }
    }
    for (const h of new Set(on.handlers)) { const id = 'inline handler\u0001' + h; const g = agg.get(id) || { kind: 'inline handler', k: h, n: 0, pages: [] }; g.n++; g.pages.push(pg); agg.set(id, g); }
    rows.push({ pg, scripts: [...new Set(on.scripts)], textOff: off.text, textOn: on.text });
  }
  await b.close();
  // a class a script only switches on or off (is-at-start, ia-ready) shows as one pattern removed and one added: fold the pair
  const tags = k => k.replace(/\.[^ >]+/g, ''), cls = k => new Set(k.match(/\.[^ .>]+/g) || []);
  for (const [ida, A] of [...agg]) {
    if (A.kind !== 'added by script' || !agg.has(ida)) continue;
    for (const [idr, R] of [...agg]) {
      if (R.kind !== 'removed by script' || R.n !== A.n || tags(R.k) !== tags(A.k) || R.pages.join() !== A.pages.join()) continue;
      const ca = cls(A.k), cr = cls(R.k);
      if (![...cr].every(c => ca.has(c)) && ![...ca].every(c => cr.has(c))) continue;
      const diff = [...ca].filter(c => !cr.has(c)).concat([...cr].filter(c => !ca.has(c)).map(c => 'minus ' + c));
      const id = 'state\u0001' + diff.join(' ');
      const g = agg.get(id) || { kind: 'class switched by script', k: diff.join(' '), n: 0, pages: A.pages, where: new Set() };
      g.n += A.n; g.where.add(R.k.split(' > ').pop()); agg.set(id, g); agg.delete(ida); agg.delete(idr); break;
    }
  }
  for (const g of agg.values()) if (g.where) g.k += ' on ' + [...g.where].slice(0, 3).join(', ');
  const list = [...agg.values()].sort((x, y) => y.pages.length - x.pages.length || y.n - x.n);
  const md = ['# Script-made parts of the prototype', '', `${pages.length} pages. ${list.length} element patterns exist or change only when scripts run.`,
    'Each row needs a decision before the build: native element, Webflow Interaction, approved snippet, or dropped with a yes.', '',
    '| What | Element (parent > child) | Count | Pages |', '|---|---|---|---|',
    ...list.map(g => `| ${g.kind} | \`${g.k}\` | ${g.n} | ${g.pages.length}: ${g.pages.slice(0, 3).join(' ')}${g.pages.length > 3 ? ' ...' : ''} |`), '',
    '| Page | Scripts | Visible text, scripts off / on |', '|---|---|---|',
    ...rows.map(r => `| ${r.pg} | ${r.scripts.join(', ') || 'none'} | ${r.textOff} / ${r.textOn} |`)].join('\n');
  if (opt.md) fs.writeFileSync(opt.md, md);
  console.log(md.split('\n').slice(0, 45).join('\n'));
  process.exit(list.length ? 1 : 0);
})();
