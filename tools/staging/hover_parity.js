#!/usr/bin/env node
/* Hover parity: hover every link, button and card on staging and on the prototype, and compare what changes.

   parity.js compares pages at rest, so a hover that was never built, or that only plays the first time, passes
   it. On Elevation Health (Dec 2026) the image zooms were missing on the whole site, and the first rebuild
   played once per page load. Here every element is hovered TWICE and both hovers are measured.

   Which elements: links, buttons, summaries, labels, and every class with a :hover rule in EITHER site's CSS.
   The class list is shared between the two sides, because a Webflow interaction leaves no :hover rule behind.

   Usage: node tools/staging/hover_parity.js <wsBase> <cpBase> <pairs.txt> [--md out.md] [--out out.json]
            [--accept accepted.txt] [--also ".card_component,.tile"] [--ignore regex] [--width 1440]
            [--jquery path/to/jquery.min.js]
   --also: elements whose prototype hover is done by a script (no :hover rule to find).
   --jquery: serve jQuery from this file when the CDN is blocked; without jQuery no interaction runs.
   Accepted lines: <kind> :: <regex on "section | class"> :: * :: <reason>
   Exit 1 while a finding is not accepted. */
const fs = require('fs');
const init = ignore => {
  const PROPS = ['transform', 'translate', 'scale', 'rotate', 'opacity', 'color', 'background-color', 'background-size', 'box-shadow',
    'border-top-color', 'text-decoration-line', 'clip-path', 'width', 'height', 'filter', 'visibility'];
  const IGN = new RegExp(ignore), SKIP = /^(w-|is-|color-mode|section-bg)/;
  const base = e => [...e.classList].find(c => !SKIP.test(c)) || e.tagName.toLowerCase();
  const section = e => {
    for (let n = e; n && n !== document.body; n = n.parentElement) {
      const m = [...n.classList].find(c => /^section_/.test(c)); if (m) return m;
      if (n.tagName === 'FOOTER') return 'footer';
      if (n.tagName === 'NAV' || n.tagName === 'HEADER' || n.classList.contains('w-nav')) return 'nav';
    } return 'page';
  };
  const hoverSelectors = () => {
    const out = new Set();
    const walk = rs => { for (const r of rs) {
      if (r.selectorText && r.selectorText.includes(':hover')) for (const s of r.selectorText.split(',')) {
        if (!s.includes(':hover')) continue; const t = s.split(':hover')[0].trim(); if (t && !t.startsWith('.w-')) out.add(t); }
      else if (r.cssRules && !r.selectorText) walk(r.cssRules);
    } };
    for (const sh of document.styleSheets) { try { walk(sh.cssRules); } catch (e) { /* cross-origin sheet */ } }
    return [...out];
  };
  const all = s => { try { return [...document.querySelectorAll(s)]; } catch (e) { return []; } };
  // the classes that react to a hover on this side, to be looked for on the other side too
  window.__hoverClasses = also => [...new Set(hoverSelectors().concat(also).flatMap(all).map(base).filter(c => !/^[a-z]+\d?$/.test(c) || all('.' + c).length))];
  window.__mark = classes => {
    const els = new Set(['a', 'button', '[role=button]', 'summary', 'label', ...classes.map(c => '.' + CSS.escape(c))].flatMap(all));
    const seen = new Set(), res = []; let n = 0;
    for (const e of els) {
      const b = e.getBoundingClientRect();
      if (b.width < 4 || b.height < 4 || getComputedStyle(e).visibility === 'hidden') continue;
      let skip = false; for (let x = e; x && x !== document.body; x = x.parentElement) if ([...x.classList].some(c => IGN.test(c))) { skip = true; break; }
      if (skip) continue;
      const combos = [...e.classList].filter(c => /^is-/.test(c)).sort().join('.');
      const k = section(e) + ' | ' + base(e) + (base(e) === 'button' && combos ? '.' + combos : '');
      if (seen.has(k)) continue; seen.add(k);   // one element per section and class: they share the hover
      e.dataset.hoverId = ++n; res.push([n, k]);
    } return res;
  };
  window.__snap = e => {
    const r = {};
    [e, ...e.querySelectorAll('*')].slice(0, 60).forEach((x, i) => { for (const ps of ['', '::before', '::after']) {
      const s = getComputedStyle(x, ps || undefined); if (ps && (s.content === 'none' || s.content === 'normal')) continue;
      const o = {}; for (const p of PROPS) o[p] = s.getPropertyValue(p); r[(i ? base(x) : 'self') + ps + '#' + i] = o;
    } }); return r;
  };
};
const MOVE = new Set(['transform', 'translate', 'scale', 'rotate']);
function changes(a, z) {
  const ch = {};
  for (const i in z) if (a[i]) for (const p in z[i]) if (z[i][p] !== a[i][p])
    (ch[i.split('#')[0]] = ch[i.split('#')[0]] || {})[MOVE.has(p) ? 'transform' : p] = `${a[i][p]} => ${z[i][p]}`;
  return ch;
}
const names = ch => Object.entries(ch).map(([k, v]) => `${k}{${Object.keys(v).sort().join(',')}}`).sort().join(' ');
const show = ch => Object.entries(ch || {}).map(([k, v]) => `${k}{${Object.entries(v).map(([p, x]) => `${p}: ${x.slice(0, 90)}`).join('; ')}}`).join(' ') || 'nothing changes';
// end values of colour and opacity: a hover that exists but goes to the wrong colour
function endDiff(w, c) {
  const nums = s => (s.split(' => ')[1].match(/-?[\d.]+/g) || []).map(Number);
  for (const k in c) for (const p of ['color', 'background-color', 'opacity']) if (c[k][p] && w[k] && w[k][p]) {
    const x = nums(w[k][p]), y = nums(c[k][p]); if (y.some((v, i) => Math.abs(v - (x[i] ?? 1)) > (p === 'opacity' || i === 3 ? 0.05 : 3))) return true;
  } return false;
}
async function openPage(b, url, o) {
  const pg = await b.newPage({ viewport: { width: o.width, height: 900 } });
  await require('./real_fonts').realFonts(pg);
  if (o.jq) await pg.route(/jquery[^/]*\.js/, r => r.fulfill({ body: o.jq, contentType: 'text/javascript', headers: { 'access-control-allow-origin': '*' } }));
  const res = await pg.goto(url, { waitUntil: 'load', timeout: 60000 });
  if (!res || !res.ok()) throw new Error(`${url} answered ${res ? res.status() : 'nothing'}`);
  await pg.evaluate(init, o.ignore);
  await pg.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 700) { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } scrollTo(0, 0); });
  await pg.waitForTimeout(900);
  return pg;
}
async function hoverAll(pg, classes) {
  const R = {};
  for (const [n, k] of await pg.evaluate(c => __mark(c), classes)) {
    try {
      const h = pg.locator(`[data-hover-id="${n}"]`);
      await pg.mouse.move(2, 2); await h.evaluate(e => e.scrollIntoView({ block: 'center', behavior: 'instant' })); await pg.waitForTimeout(400);
      const once = async () => {
        const rest = await h.evaluate(e => __snap(e)), bx = await h.boundingBox(); if (!bx) throw new Error('no box');
        const x = bx.x + bx.width / 2, y = bx.y + bx.height / 2;
        const hit = await h.evaluate((t, [x, y]) => { const e = document.elementFromPoint(x, y); return !!e && (t.contains(e) || e.contains(t)); }, [x, y]);
        await pg.mouse.move(x - 1, y); await pg.mouse.move(x, y); // jump straight there: a path across other elements would use up a play-once hover
        await pg.waitForTimeout(750);
        const ch = changes(rest, await h.evaluate(e => __snap(e)));
        await pg.mouse.move(2, 2); await pg.waitForTimeout(750);
        return { hit, ch };
      };
      const first = await once(), second = await once();
      R[k] = { hit: second.hit, first: first.ch, ch: second.ch };
    } catch (e) { R[k] = { err: e.message.split('\n')[0].slice(0, 120) }; }
  } return R;
}
function compare(page, ws, cp) {
  const out = [], add = (kind, k, detail) => out.push({ page, kind, k, detail });
  for (const k of new Set([...Object.keys(cp), ...Object.keys(ws)])) {
    const w = ws[k], c = cp[k];
    if ((w && w.err) || (c && c.err)) { add('not-measured', k, (w && w.err) || c.err); continue; }
    if ((w && !w.hit) || (c && !c.hit)) { add('not-measured', k, 'something covers its centre on ' + (w && !w.hit ? 'staging' : 'the prototype')); continue; }
    if (w && names(w.first) && !names(w.ch)) { add('plays-once', k, show(w.first)); continue; }
    if (!w || !c) { if (names((w || c).ch)) add(w ? 'only-on-staging' : 'only-on-prototype', k, show((w || c).ch)); continue; }
    if (names(w.ch) === names(c.ch)) { if (endDiff(w.ch, c.ch)) add('value', k, `prototype: ${show(c.ch)} / staging: ${show(w.ch)}`); continue; }
    add(!names(w.ch) ? 'missing' : !names(c.ch) ? 'extra' : 'differs', k, `prototype: ${show(c.ch)} / staging: ${show(w.ch)}`);
  } return out;
}
(async () => {
  const a = process.argv.slice(2), pos = [], opt = {};
  for (let i = 0; i < a.length; i++) a[i].startsWith('--') ? (opt[a[i].slice(2)] = a[++i]) : pos.push(a[i]);
  const [ws, cp, pairsFile] = pos;
  if (!ws || !cp || !pairsFile) { console.error('usage: hover_parity.js <wsBase> <cpBase> <pairs.txt> [--md f] [--out f] [--accept f] [--also sel,sel] [--jquery f]'); process.exit(2); }
  const o = { width: +(opt.width || 1440), jq: opt.jquery && fs.readFileSync(opt.jquery), ignore: opt.ignore || '^(proto-.*|stub-.*|flag-.*|review-.*|.*_proto|w-webflow-badge|skip-link.*)$' };
  const also = (opt.also || '').split(',').map(s => s.trim()).filter(Boolean);
  const pairs = fs.readFileSync(pairsFile, 'utf8').split('\n').map(l => l.trim()).filter(l => l && !l.startsWith('#')).map(l => l.split(/\s+/));
  const accept = !opt.accept ? [] : fs.readFileSync(opt.accept, 'utf8').split('\n').filter(l => l.trim() && !l.startsWith('#')).map(l => l.split(' :: ').map(s => s.trim())).filter(p => p.length >= 4 && p[3]);
  const { chromium } = require('playwright');
  const b = await chromium.launch(), found = [], raw = {}, queue = [...pairs]; let measured = 0;
  const work = async () => { while (queue.length) {
    const [w, c] = queue.shift(); let pw, pc;
    try {
      [pw, pc] = await Promise.all([openPage(b, ws.replace(/\/$/, '') + w, o), openPage(b, cp.replace(/\/$/, '') + (c || w), o)]);
      const classes = [...new Set((await Promise.all([pw, pc].map(p => p.evaluate(s => __hoverClasses(s), also)))).flat())];
      const [rw, rc] = await Promise.all([hoverAll(pw, classes), hoverAll(pc, classes)]);
      raw[w] = { ws: rw, cp: rc }; measured += Object.keys(rw).length; found.push(...compare(w, rw, rc));
      if (await pw.evaluate(() => !!document.querySelector('html[data-wf-site]') && !window.jQuery)) found.push({ page: w, kind: 'not-measured', k: 'page | interactions', detail: 'jQuery did not load, so no interaction ran: pass --jquery' });
    } catch (e) { found.push({ page: w, kind: 'not-measured', k: 'page | all', detail: e.message.split('\n')[0] }); }
    for (const p of [pw, pc]) if (p) await p.close();
  } };
  await Promise.all([1, 2, 3].map(work)); await b.close();
  const groups = new Map();
  for (const f of found) { const id = [f.kind, f.k, f.detail].join('\u0001'), g = groups.get(id) || { ...f, pages: [] }; g.pages.push(f.page); groups.set(id, g); }
  for (const g of groups.values()) { const m = accept.find(p => p[0] === g.kind && new RegExp(p[1]).test(g.k)); if (m) g.accepted = m[3]; }
  const list = [...groups.values()].sort((x, y) => x.kind.localeCompare(y.kind)), open = list.filter(g => !g.accepted);
  const md = ['# Hover parity', '', `${pairs.length} pages, ${measured} staging elements hovered twice. ${open.length} differences open, ${list.length - open.length} accepted.`, '',
    '| Kind | Section and class | What changes on hover | Pages |', '|---|---|---|---|',
    ...open.map(g => `| ${g.kind} | \`${g.k.replace('|', '\\|')}\` | ${g.detail.replace(/\|/g, '\\|')} | ${g.pages.length}: ${g.pages.slice(0, 3).join(' ')}${g.pages.length > 3 ? ' ...' : ''} |`),
    ...(list.length > open.length ? ['', '## Accepted', ...list.filter(g => g.accepted).map(g => `- ${g.kind} \`${g.k}\`: ${g.accepted}`)] : [])].join('\n');
  if (opt.md) fs.writeFileSync(opt.md, md);
  if (opt.out) fs.writeFileSync(opt.out, JSON.stringify(raw, null, 1));
  console.log(md);
  process.exit(open.length || !measured ? 1 : 0);
})();
