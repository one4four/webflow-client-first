#!/usr/bin/env node
/* Element parity: the Webflow staging site (WS) against the code prototype (CP), element by element.

   For every page pair and width it walks both rendered pages, matches elements by section + class
   chain (Webflow's own w-* classes ignored) + position, and compares what a person would see:
   tag, text, a fixed list of computed style properties, and box size. It answers "which class,
   which property, which breakpoint", where section heights only say "something is off".

   It exists because the Elevation Health build (Dec 2026) passed every API read-back while pages
   rendered wrong: reset and tag styles never reached Webflow, values like none / auto / 0 were not
   emitted, breakpoints below desktop were never read back, and shared components lost page copy.
   All of those show up here as a class + property + width.

   Usage:
     node tools/staging/parity.js <wsBase> <cpBase> <pairs.txt> [--widths 1440,991,767,479]
                                  [--out report.json] [--md report.md] [--size-tol 4] [--max 400]
                                  [--ignore nav,footer] [--accept accepted.txt] [--strict 1]
   --ignore   sections (section_ class, nav, footer, header, page) built another way and checked elsewhere.
   --accept   a project file of differences that are deliberate. One per line:
                <kind> :: <regex on "section | class"> :: <property or *> :: <reason>
              A line with no reason is refused. Accepted findings are counted, not hidden.
   --strip-class  regex of classes left out of the match (default: color-mode-*, section-bg).
   --proto-class  regex of prototype-only helper classes whose elements are skipped (default: proto-*, stub-*, flag-*, review-*, *_proto).
   --strict   also report the differences Webflow's own element defaults always cause (see BENIGN).
   pairs.txt: one pair per line, "<ws path> <cp path>", e.g. "/about /about/index.html".
   Serve the prototype locally first (python3 -m http.server). Staging only, never a custom domain.
   Exit code 1 when anything differs. Needs playwright. */
const fs = require('fs');

const PROPS = [
  'display', 'position', 'float', 'box-sizing', 'visibility', 'opacity', 'z-index',
  'flex-direction', 'flex-wrap', 'justify-content', 'align-items', 'align-self', 'flex-grow', 'flex-shrink',
  'row-gap', 'column-gap', 'grid-template-columns', 'grid-column-start', 'grid-column-end',
  'padding-top', 'padding-right', 'padding-bottom', 'padding-left',
  'margin-top', 'margin-right', 'margin-bottom', 'margin-left',
  'max-width', 'min-height', 'aspect-ratio', 'overflow-x', 'overflow-y', 'object-fit', 'object-position',
  'font-family', 'font-size', 'font-weight', 'font-style', 'line-height', 'letter-spacing',
  'text-transform', 'text-align', 'text-decoration-line', 'white-space', 'color',
  'background-color', 'background-image',
  'border-top-width', 'border-right-width', 'border-bottom-width', 'border-left-width',
  'border-top-style', 'border-top-color', 'border-bottom-style', 'border-bottom-color',
  'border-top-left-radius', 'border-top-right-radius', 'border-bottom-left-radius', 'border-bottom-right-radius',
  'box-shadow', 'list-style-type', 'cursor', 'transition-property', 'transition-duration',
];

function args() {
  const a = process.argv.slice(2), pos = [], opt = {};
  for (let i = 0; i < a.length; i++) a[i].startsWith('--') ? (opt[a[i].slice(2)] = a[++i]) : pos.push(a[i]);
  return { pos, opt };
}

/* Runs in the page. Returns one record per element under <body>. */
function collect(PROPS, STRIP, PROTO) {
  const strip = new RegExp(STRIP), proto = new RegExp(PROTO);
  const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'LINK', 'META', 'BR', 'OPTION', 'SOURCE', 'TEMPLATE', 'TITLE']);
  const own = el => [...el.classList].filter(c => !/^w-/.test(c) && c !== 'w' && !strip.test(c)).join('.');
  const sectionOf = el => {
    for (let n = el; n && n !== document.body; n = n.parentElement) {
      const m = [...n.classList].find(c => /^section_/.test(c));
      if (m) return m;
      if (['NAV', 'FOOTER', 'HEADER'].includes(n.tagName)) return n.tagName.toLowerCase();
    }
    return 'page';
  };
  const sigOf = el => {
    const parts = [];
    let n = el;
    while (n && n !== document.body) {
      const c = own(n);
      if (c) { parts.unshift('.' + c); break; }
      // Webflow wraps Collection Lists, embeds and rich text in class-less or w-* elements: skip pure wrappers
      const wfWrapper = [...n.classList].some(x => /^w-(dyn-|embed|layout|richtext)/.test(x));
      if (!wfWrapper) parts.unshift(n.tagName.toLowerCase());
      n = n.parentElement;
    }
    return parts.join(' > ');
  };
  const out = [], seen = {};
  const walk = el => {
    if (SKIP.has(el.tagName) || [...el.classList].some(c => proto.test(c))) return;
    const isWfWrapper = !own(el) && [...el.classList].some(x => /^w-(dyn-|embed|layout)/.test(x));
    if (!isWfWrapper && el !== document.body) {
      const sec = sectionOf(el), sig = sigOf(el), key = sec + ' | ' + sig;
      const i = (seen[key] = (seen[key] || 0) + 1);
      const cs = getComputedStyle(el), r = el.getBoundingClientRect();
      const style = {};
      for (const p of PROPS) style[p] = cs.getPropertyValue(p);
      const text = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').replace(/[\s\u200b]+/g, ' ').trim();
      const rec = { key, i, tag: el.tagName.toLowerCase(), text, style, w: Math.round(r.width), h: Math.round(r.height), shown: cs.display !== 'none' && r.width > 0 && r.height > 0, leaf: el.children.length === 0 };
      // Webflow wraps a label in a child div or keeps it in an input's value: the whole text decides when the own text differs
      rec.full = (el.tagName === 'INPUT' ? (el.value || '') : el.textContent).replace(/[\s\u200b]+/g, ' ').trim();
      if (el.tagName === 'A') rec.href = el.getAttribute('href') || '';
      if (el.tagName === 'IMG') rec.alt = el.getAttribute('alt');
      out.push(rec);
    }
    if (el.tagName.toLowerCase() === 'svg') return; // compare the svg box, not its paths
    for (const c of el.children) walk(c);
  };
  walk(document.body);
  return out;
}

/* Differences Webflow's own element classes always cause and nobody can see: link blocks get max-width 100%,
   flex and grid children report min-height 0 for auto, start and left are the same in left-to-right text. */
const BENIGN = [
  ['max-width', 'none', '100%'], ['min-height', 'auto', '0px'], ['min-height', '0px', 'auto'],
  ['text-align', 'start', 'left'], ['text-align', 'left', 'start'],
];
const num = v => { const m = /^(-?\d*\.?\d+)px$/.exec(v); return m ? +m[1] : null; };
function same(prop, a, b) {
  if (a === b) return true;
  const x = num(a), y = num(b);
  if (x !== null && y !== null) return Math.abs(x - y) <= 0.6;
  if (prop === 'font-family') { const f = s => s.split(',')[0].replace(/["']/g, '').trim().toLowerCase(); return f(a) === f(b); }
  if (prop === 'grid-template-columns') {
    const t = s => s.trim().split(/\s+/).map(num);
    const p = t(a), q = t(b);
    return p.length === q.length && p.every((v, i) => v !== null && q[i] !== null && Math.abs(v - q[i]) <= 2);
  }
  if (prop === 'transition-property' || prop === 'transition-duration') return a.replace(/\s/g, '') === b.replace(/\s/g, '');
  if (prop === 'background-image') return a.replace(/url\([^)]*\)/g, 'url()') === b.replace(/url\([^)]*\)/g, 'url()');
  if (prop === 'z-index') return a === b;
  return false;
}

(async () => {
  const { pos, opt } = args();
  const [ws, cp, pairsFile] = pos;
  if (!ws || !cp || !pairsFile) { console.error('usage: parity.js <wsBase> <cpBase> <pairs.txt> [--widths ..] [--out ..] [--md ..]'); process.exit(2); }
  const ignore = new Set((opt.ignore || '').split(',').filter(Boolean));
  const strict = !!opt.strict;
  // classes that exist on one side by design: colour modes are variable modes in Webflow, section-bg is a Webflow-side combo
  const stripRx = opt['strip-class'] || '^(color-mode-.*|section-bg)$';
  // prototype-only helpers (review notes, stub flags): never built, so never compared
  const protoRx = opt['proto-class'] || '^(proto-.*|stub-.*|flag-.*|review-.*|.*_proto)$';
  const accept = [];
  if (opt.accept) for (const [n, line] of fs.readFileSync(opt.accept, 'utf8').split('\n').entries()) {
    if (!line.trim() || line.trim().startsWith('#')) continue;
    const [kind, rx, prop, reason] = line.split(' :: ').map(x => x.trim());
    if (!reason) { console.error(`${opt.accept}:${n + 1}: an accepted difference needs a reason`); process.exit(2); }
    accept.push({ kind, rx: new RegExp(rx), prop, reason });
  }
  const widths = (opt.widths || '1440,991,767,479').split(',').map(Number);
  const sizeTol = +(opt['size-tol'] || 4), maxRows = +(opt.max || 400);
  const pairs = fs.readFileSync(pairsFile, 'utf8').split('\n').map(l => l.trim().split(/\s+/)).filter(x => x.length === 2);
  const { chromium } = require('playwright');
  const browser = await chromium.launch();
  const grab = async (url, width) => {
    const ctx = await browser.newContext({ viewport: { width, height: 900 } });
    const page = await ctx.newPage();
    await require('./real_fonts').realFonts(page);
    let ok = false;
    for (let k = 0; k < 2 && !ok; k++) { try { const r = await page.goto(url, { waitUntil: 'load', timeout: 30000 }); ok = !!r && r.status() < 400; } catch (e) {} }
    if (!ok) { await ctx.close(); return null; }
    await page.addStyleTag({ content: '*,*::before,*::after{animation:none!important;transition-delay:0s!important}' });
    // lazy images with no width and height are 0px tall until they load: walk the page so both sides have loaded them
    await page.evaluate(`(async () => { for (let y = 0; y < document.body.scrollHeight; y += 700) { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } scrollTo(0, 0);
      await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; setTimeout(r, 4000); }))); })()`);
    await page.waitForTimeout(300);
    const recs = await page.evaluate(`(${collect})(${JSON.stringify(PROPS)}, ${JSON.stringify(stripRx)}, ${JSON.stringify(protoRx)})`);
    await ctx.close();
    return recs;
  };

  // findings keyed by kind|key|prop so one class fault is one row, however many pages and widths show it
  const F = new Map();
  const add = (kind, key, prop, cpV, wsV, page, width) => {
    if (ignore.has(key.split(' | ')[0])) return;
    if (!strict && kind === 'style' && BENIGN.some(b => b[0] === prop && b[1] === cpV && b[2] === wsV)) return;
    const id = [kind, key, prop].join('\u0001');
    let f = F.get(id);
    if (!f) F.set(id, f = { kind, key, prop, n: 0, pages: new Set(), byWidth: {} });
    f.n++; f.pages.add(page);
    (f.byWidth[width] = f.byWidth[width] || new Set()).add(`${cpV} -> ${wsV}`);
  };
  const pageNotes = [];
  let compared = 0;
  for (const [a, z] of pairs) {
    for (const width of widths) {
      const [W, C] = await Promise.all([grab(ws.replace(/\/$/, '') + a, width), grab(cp.replace(/\/$/, '') + z, width)]);
      if (!W || !C) { pageNotes.push(`${a} @${width}: ${!W ? 'staging page did not load' : 'prototype page did not load'}`); add('page', a, 'load', C ? 'loads' : 'fails', W ? 'loads' : 'fails', a, width); continue; }
      const index = recs => { const m = new Map(); for (const r of recs) m.set(r.key + '#' + r.i, r); return m; };
      const wm = index(W), cm = index(C);
      const count = recs => { const m = {}; for (const r of recs) m[r.key] = (m[r.key] || 0) + 1; return m; };
      const wc = count(W), cc = count(C);
      for (const k of new Set([...Object.keys(wc), ...Object.keys(cc)])) {
        if ((wc[k] || 0) !== (cc[k] || 0)) add(!wc[k] ? 'missing in WS' : !cc[k] ? 'extra in WS' : 'count', k, 'elements', cc[k] || 0, wc[k] || 0, a, width);
      }
      const texts = recs => { const m = {}; for (const r of recs) if (r.text) (m[r.key] = m[r.key] || new Set()).add(r.text); return m; };
      const wt = texts(W), ct = texts(C);
      for (const k of Object.keys(ct)) {
        if ((cc[k] || 0) < 2 || !wc[k]) continue;
        for (const t of ct[k]) if (!(wt[k] && wt[k].has(t))) add('text', k, 'text', t.slice(0, 80), '(not found in any item)', a, width);
      }
      for (const [id, c] of cm) {
        const w = wm.get(id);
        if (!w) continue;
        compared++;
        if (c.tag !== w.tag) add('tag', c.key, 'tag', c.tag, w.tag, a, width);
        // repeated items (cards, CMS lists) may come in another order: compare their text as a set, below
        if (c.text !== w.text && c.full !== w.full && cc[c.key] === 1) add('text', c.key, 'text', c.text.slice(0, 80), w.text.slice(0, 80), a, width);
        // a real destination in the prototype that became '#' or nothing on staging (never compare the URLs themselves)
        if (c.href !== undefined && c.href && c.href !== '#' && (!w.href || w.href === '#')) add('link', c.key, 'href', c.href.slice(0, 60), w.href || '(none)', a, width);
        if (c.tag === 'img' && c.alt && !w.alt) add('link', c.key, 'alt', c.alt.slice(0, 60), w.alt === null ? '(no alt)' : '(empty)', a, width);
        if (c.shown !== w.shown) { add('style', c.key, 'shown', c.shown ? 'visible' : 'hidden', w.shown ? 'visible' : 'hidden', a, width); continue; }
        if (!c.shown) continue;
        let styleDiff = false;
        for (const p of PROPS) if (!same(p, c.style[p], w.style[p])) { styleDiff = true; add('style', c.key, p, c.style[p], w.style[p], a, width); }
        if (!styleDiff && c.leaf && w.leaf && (Math.abs(c.w - w.w) > sizeTol || Math.abs(c.h - w.h) > sizeTol)) add('size', c.key, 'box', `${c.w}x${c.h}`, `${w.w}x${w.h}`, a, width);
      }
    }
    process.stderr.write(`compared ${a}\n`);
  }
  await browser.close();

  const order = { page: 0, 'missing in WS': 1, 'extra in WS': 2, count: 3, tag: 4, text: 5, link: 6, style: 7, size: 8 };
  const rows = [...F.values()].map(f => ({ kind: f.kind, key: f.key, prop: f.prop, n: f.n, pages: [...f.pages], byWidth: Object.fromEntries(Object.entries(f.byWidth).map(([w, s]) => [w, [...s].slice(0, 3)])) }))
    .sort((x, y) => order[x.kind] - order[y.kind] || y.n - x.n);
  // the same class fault in many sections is one fault: collapse rows that agree on kind, class, property and values
  const merged = new Map();
  for (const r of rows) {
    const [sec, sig] = r.key.split(' | ');
    const id = [r.kind, sig, r.prop, JSON.stringify(r.byWidth)].join('\u0001');
    const m = merged.get(id);
    if (m) { m.sections.push(sec); m.n += r.n; m.pages = [...new Set([...m.pages, ...r.pages])]; }
    else merged.set(id, { ...r, sig, sections: [sec] });
  }
  rows.length = 0;
  for (const m of merged.values()) { m.key = (m.sections.length > 2 ? `${m.sections.length} sections` : m.sections.join(', ')) + ' | ' + m.sig; rows.push(m); }
  rows.sort((x, y) => order[x.kind] - order[y.kind] || y.n - x.n);
  const accepted = [];
  for (let i = rows.length - 1; i >= 0; i--) {
    const r = rows[i], hit = accept.find(a => a.kind === r.kind && (a.prop === '*' || a.prop === r.prop) && r.sections.every(sec => a.rx.test(sec + ' | ' + r.sig)));
    if (hit) { accepted.push({ ...r, reason: hit.reason }); rows.splice(i, 1); }
  }
  const totals = {};
  for (const r of rows) totals[r.kind] = (totals[r.kind] || 0) + 1;
  if (accepted.length) totals['accepted (with a reason)'] = accepted.length;
  const report = { ws, cp, widths, pages: pairs.length, elementsCompared: compared, ignored: [...ignore], totals, findings: rows, accepted };
  if (opt.out) fs.writeFileSync(opt.out, JSON.stringify(report, null, 1));
  const cell = bw => {
    const e = Object.entries(bw).map(([w, v]) => [w, v.join(' ; ')]);
    const all = e.length === widths.length && e.every(x => x[1] === e[0][1]);
    return (all ? 'all widths: ' + e[0][1] : e.map(([w, v]) => `${w}: ${v}`).join('<br>')).replace(/\|/g, '\\|');
  };
  const md = [`# Element parity: staging vs prototype`, '', `${pairs.length} pages x ${widths.length} widths, ${compared} element comparisons.`, '',
    '| Kind | Findings |', '|---|---|', ...Object.entries(totals).map(([k, v]) => `| ${k} | ${v} |`), '',
    '| Kind | Section and class | Property | Prototype -> staging (by width) | Elements | Pages |', '|---|---|---|---|---|---|',
    ...rows.slice(0, maxRows).map(r => `| ${r.kind} | \`${r.key}\` | ${r.prop} | ${cell(r.byWidth)} | ${r.n} | ${r.pages.slice(0, 4).join(' ')}${r.pages.length > 4 ? ' +' + (r.pages.length - 4) : ''} |`),
    rows.length > maxRows ? `\n${rows.length - maxRows} more rows in the JSON report.` : ''].join('\n');
  if (opt.md) fs.writeFileSync(opt.md, md);
  console.log(md.split('\n').slice(0, 12).join('\n'));
  console.log(`${rows.length} findings`);
  process.exit(rows.length ? 1 : 0);
})();
