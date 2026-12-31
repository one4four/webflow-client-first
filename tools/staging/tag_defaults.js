#!/usr/bin/env node
/* Tag defaults: what a bare tag looks like on the Webflow site against the prototype.

   The prototype has its own reset; Webflow has its base stylesheet plus the site's tag styles. Where the two
   disagree, every element of that tag drifts and no class is to blame, so a class read-back never sees it
   (Elevation Health, Dec 2026: list padding and margins, paragraph margins, form control fonts).
   Run this as soon as the Style Guide page is on staging, before any page is built.

   Usage: node tools/staging/tag_defaults.js <wsPageUrl> <cpPageUrl> [--width 1440] [--md out.md]
   It drops one bare element per tag into <body> on each page and compares computed styles.
   Fix each row in the Webflow tag style (README section 5) or in the prototype reset, never per class. */
const TAGS = ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'a', 'ul', 'ol', 'li', 'blockquote', 'figure', 'figcaption', 'img',
  'label', 'input', 'textarea', 'select', 'button', 'fieldset', 'legend', 'form', 'details', 'summary', 'table', 'th', 'td',
  'strong', 'em', 'small', 'sub', 'sup', 'hr', 'code', 'pre', 'svg', 'video', 'address'];
const PROPS = ['display', 'box-sizing', 'margin-top', 'margin-right', 'margin-bottom', 'margin-left',
  'padding-top', 'padding-right', 'padding-bottom', 'padding-left', 'font-family', 'font-size', 'font-weight', 'font-style',
  'line-height', 'letter-spacing', 'text-transform', 'text-decoration-line', 'color', 'background-color',
  'border-top-width', 'border-top-style', 'border-left-width', 'border-left-style', 'border-top-left-radius',
  'list-style-type', 'max-width', 'vertical-align', 'cursor', 'min-width', 'overflow-x', 'appearance'];
function probe(TAGS, PROPS) {
  const host = document.createElement('div');
  host.style.cssText = 'position:absolute;left:0;top:0;width:600px';
  document.body.appendChild(host);
  const out = {};
  for (const t of TAGS) {
    let el;
    if (t === 'li') { const ul = document.createElement('ul'); host.appendChild(ul); el = ul.appendChild(document.createElement('li')); }
    else if (t === 'legend') { const f = document.createElement('fieldset'); host.appendChild(f); el = f.appendChild(document.createElement('legend')); }
    else if (t === 'summary') { const d = document.createElement('details'); host.appendChild(d); el = d.appendChild(document.createElement('summary')); }
    else if (t === 'th' || t === 'td') { const tb = document.createElement('table'); host.appendChild(tb); el = tb.appendChild(document.createElement('tr')).appendChild(document.createElement(t)); }
    else if (t === 'svg') el = host.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'svg'));
    else el = host.appendChild(document.createElement(t));
    if (t === 'a') el.setAttribute('href', '#x');
    if (t === 'input') el.setAttribute('type', 'text');
    el.textContent = ['img', 'input', 'hr', 'svg', 'video', 'select', 'textarea'].includes(t) ? '' : 'Sample';
    const cs = getComputedStyle(el); out[t] = {};
    for (const p of PROPS) out[t][p] = cs.getPropertyValue(p);
  }
  host.remove();
  return out;
}
(async () => {
  const a = process.argv.slice(2), pos = [], opt = {};
  for (let i = 0; i < a.length; i++) a[i].startsWith('--') ? (opt[a[i].slice(2)] = a[++i]) : pos.push(a[i]);
  const [ws, cp] = pos;
  if (!ws || !cp) { console.error('usage: tag_defaults.js <wsPageUrl> <cpPageUrl> [--width 1440] [--md out.md]'); process.exit(2); }
  const { chromium } = require('playwright');
  const b = await chromium.launch();
  const read = async url => {
    const p = await (await b.newContext({ viewport: { width: +(opt.width || 1440), height: 900 } })).newPage();
    await require('./real_fonts').realFonts(p);
    await p.goto(url, { waitUntil: 'load', timeout: 30000 });
    return p.evaluate(`(${probe})(${JSON.stringify(TAGS)}, ${JSON.stringify(PROPS)})`);
  };
  const [W, C] = [await read(ws), await read(cp)];
  await b.close();
  const fam = s => s.split(',')[0].replace(/["']/g, '').trim().toLowerCase();
  const px = v => { const m = /^(-?\d*\.?\d+)px$/.exec(v); return m ? +m[1] : null; };
  const rows = [];
  for (const t of TAGS) for (const p of PROPS) {
    const c = C[t][p], w = W[t][p];
    if (c === w) continue;
    if (p === 'font-family' && fam(c) === fam(w)) continue;
    if (px(c) !== null && px(w) !== null && Math.abs(px(c) - px(w)) <= 0.6) continue;
    rows.push([t, p, c, w]);
  }
  const md = ['# Tag defaults: prototype vs Webflow', '', `${rows.length} differences across ${new Set(rows.map(r => r[0])).size} tags.`, '',
    '| Tag | Property | Prototype | Webflow |', '|---|---|---|---|', ...rows.map(r => `| ${r[0]} | ${r[1]} | ${r[2]} | ${r[3]} |`)].join('\n');
  if (opt.md) require('fs').writeFileSync(opt.md, md);
  console.log(md);
  process.exit(rows.length ? 1 : 0);
})();
