// Generates styles.json (the Webflow style model) from a lint-clean prototype stylesheet, using the browser to
// expand every shorthand to longhands. Each style is a class chain (base + combos) or a tag, with longhand values
// per breakpoint and state. Rules Webflow cannot hold as a style are kept verbatim under nonNative.
// Usage: node gen_styles.js <pageUrl> <styles.json>
const { chromium } = require('playwright'); const fs = require('fs');
const BP = { '': 'main', '(max-width: 991px)': 'medium', '(max-width: 767px)': 'small', '(max-width: 479px)': 'tiny', '(min-width: 1280px)': 'xl', '(min-width: 1440px)': 'xxl', '(min-width: 1920px)': 'xxxl' };
const CHAIN = ['main', 'medium', 'small', 'tiny'];
const STATES = 'hover|focus|focus-visible|active|visited|focus-within|first-child|last-child|placeholder';
(async () => {
  const [url, outPath] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage(); await p.goto(url, { waitUntil: 'load' });
  const raw = await p.evaluate(() => {
    const out = { rules: [], at: [] }; const root = getComputedStyle(document.body); const kinds = {};
    const kindOf = n => { if (n in kinds) return kinds[n]; const v = root.getPropertyValue(n).trim(); let k = null;
      if (/^#|^rgb|^hsl|^color-mix|^transparent$/.test(v)) k = 'color'; else if (/^-?[\d.]+(rem|px|em|%)$/.test(v)) k = 'length'; else if (/^--font/.test(n)) k = 'font'; return kinds[n] = k };
    const probe = document.createElement('div'); const vars = [];
    const expand = (style) => { // style: CSSStyleDeclaration of the rule
      let text = style.cssText; const custom = {};
      for (const n of style) if (n.startsWith('--')) custom[n] = style.getPropertyValue(n).trim();
      text = text.replace(/var\(\s*(--[\w-]+)\s*(?:,[^()]*(?:\([^()]*\)[^()]*)*)?\)/g, (m, n) => { const k = kindOf(n); if (!k) return m; let i = vars.indexOf(n); if (i < 0) i = vars.push(n) - 1;
        return k === 'color' ? `rgb(${i % 256}, ${Math.floor(i / 256)}, 254)` : k === 'length' ? `${10000 + i}px` : `"__v${i}__"` });
      probe.style.cssText = text; const d = {}; const lost = [];
      for (const n of probe.style) { if (n.startsWith('--')) continue; let v = probe.style.getPropertyValue(n); if (v === '') { lost.push(n); continue }
        v = v.replace(/rgb\((\d+), (\d+), 254\)/g, (m, a, c) => vars[+a + 256 * +c] ? `var(${vars[+a + 256 * +c]})` : m).replace(/\b1(\d{4})px/g, (m, i) => vars[+i] ? `var(${vars[+i]})` : m).replace(/"?__v(\d+)__"?/g, (m, i) => `var(${vars[+i]})`);
        d[n] = v + (probe.style.getPropertyPriority(n) ? ' !important' : '') }
      // shorthands that still hold a non-colour, non-length variable (mask, transition, component-local values) stay as written, flagged raw
      const rawDecl = {}; if (lost.length) for (const dec of style.cssText.split(/;(?![^()]*\))/)) { const i = dec.indexOf(':'); if (i < 0) continue; const pn = dec.slice(0, i).trim(), pv = dec.slice(i + 1).trim();
        if (pn && !pn.startsWith('--') && !(pn in d)) rawDecl[pn] = pv }
      return { d, custom, lost, rawDecl } };
    let order = 0;
    const walk = (rs, media) => { for (const r of rs) {
      if (r.type === 4) walk(r.cssRules, media ? media + ' and ' + r.conditionText : r.conditionText);
      else if (r.type === 1) out.rules.push({ selector: r.selectorText, media: media || '', order: order++, ...expand(r.style) });
      else out.at.push({ order: order++, text: r.cssText }) } };
    for (const ss of document.styleSheets) { try { walk(ss.cssRules, null) } catch (e) {} }
    return out; });
  await b.close();
  const styles = {}; const nonNative = []; const variables = []; const stat = { native: 0, nonNative: 0, variables: 0 };
  const classRe = new RegExp(`^((?:\\.[\\w-]+)+)((?:::?(?:${STATES}))*)$`), tagRe = new RegExp(`^([a-z][a-z0-9]*|\\*)((?:::?(?:${STATES}))*)$`);
  for (const r of raw.rules) {
    const onlyCustom = !Object.keys(r.d).length && Object.keys(r.custom).length;
    if (onlyCustom && /^(:root|body|html|\.color-mode-[\w-]+(\[class\])?)(\s*,\s*(:root|body|html|\.color-mode-[\w-]+(\[class\])?))*$/.test(r.selector)) { variables.push({ selector: r.selector, media: r.media, order: r.order, custom: r.custom }); stat.variables++; continue }
    const bp = BP[r.media];
    for (const part of r.selector.split(',').map(s => s.trim())) {
      let m = classRe.exec(part), type = 'class', key, state;
      if (m) { const cs = m[1].slice(1).split('.'); const base = cs.filter(c => !c.startsWith('is-')), combos = cs.filter(c => c.startsWith('is-')); key = [...base, ...combos].join(' '); state = m[2].replace(/^::?/, '').replace(/::?/g, ':') }
      else if ((m = tagRe.exec(part))) { type = 'tag'; key = m[1]; state = m[2].replace(/^::?/, '').replace(/::?/g, ':') }
      if (!m || !bp) { nonNative.push({ selector: part, media: r.media, order: r.order, decl: { ...r.d, ...r.rawDecl }, custom: r.custom, why: !m ? 'selector' : 'media' }); stat.nonNative++; continue }
      const s = styles[type + ':' + key] = styles[type + ':' + key] || { type, name: key, classes: type === 'class' ? key.split(' ') : undefined, order: r.order, variants: {} };
      const vk = bp + (state ? ':' + state : ''); const v = s.variants[vk] = s.variants[vk] || {};
      for (const [k, val] of Object.entries({ ...r.d, ...r.rawDecl, ...r.custom })) { const imp = / !important$/.test(val), cur = v[k];
        if (cur && cur.important && !imp) continue; v[k] = { value: val.replace(/ !important$/, ''), important: imp || undefined, raw: (k in r.rawDecl) || undefined, custom: k.startsWith('--') || undefined };
        // Webflow breakpoints always beat the base style. In the source, a LATER wider rule beat an earlier narrower one, so drop the narrower value.
        const ci = CHAIN.indexOf(bp); if (ci >= 0) for (const nb of CHAIN.slice(ci + 1)) { const nv = s.variants[nb + (state ? ':' + state : '')]; if (nv && nv[k] && !(nv[k].important && !imp)) { delete nv[k]; stat.dropped = (stat.dropped || 0) + 1 } } }
      stat.native++; } }
  const list = Object.values(styles).sort((a, c) => a.order - c.order);
  let importantLeft = 0; for (const s of list) for (const v of Object.values(s.variants)) for (const k of Object.keys(v)) { if (v[k].important) importantLeft++; }
  fs.writeFileSync(outPath, JSON.stringify({ generated: new Date().toISOString().slice(0, 10), breakpoints: BP, preamble: raw.at, variables, styles: list, nonNative }, null, 1));
  console.log('styles', list.length, JSON.stringify(stat), 'important declarations', importantLeft);
})();
