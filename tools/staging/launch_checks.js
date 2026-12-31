#!/usr/bin/env node
/* Launch checks: faults that pass read-back, the link crawl and the parity checks, because they are wrong in
   the prototype too, sit inside a folded list, or only show to a keyboard user. All were found on Elevation
   Health, Dec 2026. Reads only; never submits a form.

   Per page, at desktop and phone:
     unnamed-div    a <div> with no class that wraps other elements, at any depth. One that holds only text is
                    a Text Block, which the Navigator already names. Rich text and embeds are skipped
     empty-link     a link with no href, "#" or "", folded and hidden lists included. Links with a button role,
                    or data-ok="button", are skipped: a script or interaction runs them
     missing-photo  an image with no source, or one that did not load
     label          a visible form field whose label does not select it
     focus          a link, button or field with no brand outline when reached by keyboard
     sideways-row   a row that scrolls sideways with no fade (mask-image) on it or its parent
     cut-list       a box with a fixed height that hides part of its list or text
     axe:<rule>     accessibility scan, with --axe

   Usage: node tools/staging/launch_checks.js <base> <pages.txt> [--axe path/to/axe.min.js] [--ignore regex]
            [--md out.md] [--external]
   pages.txt: one path per line (a pairs file works). --external: also ask every outside link for its status,
   which finds dead shop links. --ignore: regex on "check | class" for differences the user agreed to.
   axe: `npm pack axe-core`, then unpack it. Without --axe the scan is reported as NOT RUN.
   Exit 1 while anything is found. */
const fs = require('fs');
const { chromium } = require('playwright');
const { realFonts, fontsLoaded } = require('./real_fonts.js');
const args = process.argv.slice(2), opt = n => { const i = args.indexOf('--' + n); return i < 0 ? null : args[i + 1]; };
const [base, list] = args;
if (!base || !list) { console.error('Usage: launch_checks.js <base> <pages.txt> [--axe file] [--ignore regex] [--md file] [--external]'); process.exit(2); }
const pages = fs.readFileSync(list, 'utf8').split('\n').map(l => l.split('#')[0].trim().split(/\s+/)[0]).filter(Boolean);
const axeSrc = opt('axe') && fs.readFileSync(opt('axe'), 'utf8');
const ignore = opt('ignore') && new RegExp(opt('ignore'));

const scan = desktop => {
  const out = [], add = (k, e, d) => out.push([k, name(e), d || '']);
  const name = e => { for (let n = e; n && n !== document.body; n = n.parentElement) { const c = [...n.classList].find(x => !/^(w-|is-)/.test(x)); if (c) return (n === e ? '' : e.tagName.toLowerCase() + ' in ') + c; } return e.tagName.toLowerCase(); };
  const skip = e => e.closest('.w-richtext,.w-embed,.w-webflow-badge,svg');
  const shown = e => e.offsetWidth > 0 && e.offsetHeight > 0 && getComputedStyle(e).visibility !== 'hidden';
  if (desktop) {
    for (const e of document.querySelectorAll('.page-wrapper div, body > div')) if (!e.className && !e.id && e.children.length && !skip(e)) add('unnamed-div', e);
    for (const e of document.querySelectorAll('a')) {
      const h = e.getAttribute('href');
      if ((!h || h === '#') && !skip(e) && !/button|tab/.test(e.getAttribute('role') || e.getAttribute('type') || '') && e.dataset.ok !== 'button' && !e.matches('.w-tab-link,.w-slider-arrow-left,.w-slider-arrow-right,.w-lightbox')) add('empty-link', e, (e.textContent.trim() || 'no text').slice(0, 40));
    }
    for (const e of document.querySelectorAll('img')) {
      if (skip(e) || e.classList.contains('w-dyn-bind-empty') && !shown(e)) continue;
      if (!e.getAttribute('src')) add('missing-photo', e, 'no source'); else if (shown(e) && e.complete && !e.naturalWidth) add('missing-photo', e, e.src.slice(-60));
    }
    for (const e of document.querySelectorAll('input:not([type=hidden]):not([type=submit]):not([type=button]),select,textarea')) {
      if (!shown(e) && !(e.labels && e.labels.length) && e.offsetParent === null) continue;
      if (!(e.labels && e.labels.length) && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby')) add('label', e, e.name || e.type);
    }
    for (const e of document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary,[tabindex="0"]')) {
      if (!shown(e) || skip(e)) continue;
      const rest = getComputedStyle(e), b0 = rest.boxShadow, c0 = rest.borderColor;
      e.focus({ preventScroll: true, focusVisible: true });
      if (document.activeElement !== e) continue;
      const s = getComputedStyle(e);
      if ((s.outlineStyle === 'none' || s.outlineStyle === 'auto' || s.outlineWidth === '0px') && s.boxShadow === b0 && s.borderColor === c0) add('focus', e, s.outlineStyle === 'auto' ? 'browser default only' : 'none');
      e.blur();
    }
  }
  for (const e of document.querySelectorAll('body *')) {
    if (!shown(e) || skip(e)) continue;
    const s = getComputedStyle(e);
    if (/auto|scroll/.test(s.overflowX) && e.scrollWidth > e.clientWidth + 4) {
      const faded = [e, e.parentElement].some(n => n && [n, '::before', '::after'].some(q => { const t = typeof q === 'string' ? getComputedStyle(n, q) : getComputedStyle(n); return (t.maskImage || t.webkitMaskImage || 'none') !== 'none' || (typeof q === 'string' && /gradient/.test(t.backgroundImage)); }));
      if (!faded) add('sideways-row', e, `${e.scrollWidth} in ${e.clientWidth}`);
    }
    if (/hidden|clip/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 8 && e.clientHeight > 40 && e.querySelector('li,p,details,a') && !e.matches('.page-wrapper,[class*=slider],[class*=video]')) {
      const box = e.getBoundingClientRect();
      const cut = [...e.querySelectorAll('li,p,details,h2,h3,h4')].some(n => { const r = n.getBoundingClientRect(); return r.height && r.top < box.bottom - 2 && r.bottom > box.bottom + 2; });
      if (cut) add('cut-list', e, `${e.scrollHeight}px of content in ${e.clientHeight}px`);
    }
  }
  return out;
};

(async () => {
  const browser = await chromium.launch(), found = new Map(), outside = new Map(), noFonts = new Set(), errors = [];
  const put = (k, c, d, p) => { if (ignore && ignore.test(`${k} | ${c}`)) return; const key = `${k} | ${c}`; const f = found.get(key) || { d, n: 0, pages: new Set() }; f.n++; f.pages.add(p); found.set(key, f); };
  const jobs = pages.flatMap(p => [[p, 1440], [p, 390]]);
  await Promise.all(Array.from({ length: 4 }, async () => {
    for (let j; (j = jobs.shift());) {
      const [path, w] = j, page = await browser.newPage({ viewport: { width: w, height: 900 } });
      try {
        await realFonts(page);
        await page.goto(base.replace(/\/$/, '') + path, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 700) { scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); } scrollTo(0, 0); });
        await page.waitForTimeout(700);
        for (const f of await fontsLoaded(page)) noFonts.add(f);
        await page.keyboard.press('Tab');
        for (const [k, c, d] of await page.evaluate(scan, w > 991)) put(k, c, d, path);
        if (w > 991 && args.includes('--external')) for (const h of await page.evaluate(() => [...document.querySelectorAll('a[href^="http"]')].filter(a => a.host !== location.host).map(a => a.href))) outside.set(h, path);
        if (axeSrc) {
          await page.evaluate(axeSrc);
          const r = await page.evaluate(() => axe.run({ exclude: [['.w-webflow-badge']] }, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] }));
          for (const v of r.violations) for (const n of v.nodes) put('axe:' + v.id, n.target.join(' ').slice(-60), v.help, path);
        }
      } catch (e) { errors.push(`${path} at ${w}: ${e.message.split('\n')[0]}`); }
      await page.close();
    }
  }));
  const links = [...outside];
  let unchecked = 0;
  await Promise.all(Array.from({ length: 6 }, async () => {
    for (let l; (l = links.shift());) {
      try { const r = await fetch(l[0], { redirect: 'follow', signal: AbortSignal.timeout(15000) }); await r.body?.cancel(); if (r.status === 404 || r.status === 410) put('dead-link', l[0], String(r.status), l[1]); else if (!r.ok) unchecked++; }
      catch (e) { unchecked++; }
    }
  }));
  await browser.close();
  const rows = [...found].sort((a, b) => a[0].localeCompare(b[0])).map(([k, f]) => `${k} | ${f.n}x | ${f.d} | ${[...f.pages].slice(0, 4).join(' ')}${f.pages.size > 4 ? ` +${f.pages.size - 4}` : ''}`);
  const tail = [`${pages.length} pages at 1440 and 390, ${rows.length} finding(s)`, axeSrc ? 'Accessibility scan: run' : 'Accessibility scan: NOT RUN (pass --axe)',
    args.includes('--external') ? `Outside links: ${outside.size} asked, ${unchecked} gave no clear answer (blocked or not allowed here)` : 'Outside links: NOT RUN (pass --external)',
    ...(noFonts.size ? ['Fonts that did not load, so cut-list is not proven: ' + [...noFonts].join(', ')] : []), ...errors.map(e => 'NOT CHECKED ' + e)];
  console.log([...rows, '', ...tail].join('\n'));
  if (opt('md')) fs.writeFileSync(opt('md'), '| Check and class | Count | Detail | Pages |\n|---|---|---|---|\n' + rows.map(r => { const [k, c, ...x] = r.split(' | '); return `| ${k}: ${c} | ${x.join(' | ')} |`; }).join('\n') + '\n\n' + tail.join('\n') + '\n');
  process.exit(rows.length || errors.length ? 1 : 0);
})();
