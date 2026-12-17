// Reads every page of the lint-clean prototype (JavaScript off, so the DOM is the source) and writes:
//   <out>/pages/<slug>.json  page meta (title, description, canonical, og, JSON-LD) + ordered section instances with their element tree and content
//   <out>/components.json    one entry per section class: pages using it, colour modes, structure signature(s), inferred props, repeated item groups
// Usage: node gen_pages.js <baseUrl> <pages.txt> <outDir>
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
(async () => {
  const [base, pagesFile, out] = process.argv.slice(2);
  const pages = fs.readFileSync(pagesFile, 'utf8').split('\n').map(s => s.trim()).filter(Boolean);
  fs.mkdirSync(path.join(out, 'pages'), { recursive: true });
  const b = await chromium.launch(); const ctx = await b.newContext({ javaScriptEnabled: false }); const comps = {};
  for (const pg of pages) {
    const p = await ctx.newPage(); await p.goto(base + pg, { waitUntil: 'load' });
    const data = await p.evaluate(() => {
      const INLINE = new Set(['EM', 'STRONG', 'B', 'I', 'BR', 'SUP', 'SUB', 'SMALL', 'ABBR', 'CITE', 'MARK', 'U']);
      const KEEP = ['href', 'src', 'alt', 'id', 'type', 'name', 'placeholder', 'for', 'value', 'target', 'rel', 'role', 'loading', 'width', 'height', 'poster', 'autoplay', 'loop', 'muted', 'playsinline', 'action', 'method', 'required', 'hidden', 'open', 'datetime', 'srcset', 'sizes', 'title'];
      const isLeaf = e => [...e.childNodes].every(n => n.nodeType === 3 || (n.nodeType === 1 && ((INLINE.has(n.tagName) && !n.className) || (n.tagName === 'A' && !n.className) || (n.tagName === 'SPAN' && !n.className && !n.children.length))));
      const node = e => { const n = { tag: e.tagName.toLowerCase() }; const cls = [...e.classList]; if (cls.length) n.classes = cls;
        const at = {}; for (const a of e.attributes) if (KEEP.includes(a.name) || a.name.startsWith('aria-') || a.name.startsWith('data-')) at[a.name] = a.value; if (Object.keys(at).length) n.attrs = at;
        if (n.tag === 'svg') { n.svg = e.outerHTML; return n }
        if (n.tag === 'script' || n.tag === 'style' || n.tag === 'noscript') { n.code = e.textContent.length; return n }
        if (!e.children.length || isLeaf(e)) { const h = e.innerHTML.trim(); if (h) { if (e.children.length) n.html = h; else n.text = e.textContent.trim() } return n }
        n.children = [...e.childNodes].filter(c => c.nodeType === 1 || (c.nodeType === 3 && c.textContent.trim())).map(c => c.nodeType === 3 ? { tag: '#text', text: c.textContent.trim() } : node(c)); return n };
      const meta = n => document.querySelector(`meta[name="${n}"],meta[property="${n}"]`)?.content;
      const main = document.querySelector('main') || document.body; const sections = [];
      const tops = [...document.body.querySelectorAll('nav.meganav_component, main > *, footer, body > header, body > section, body > div')].filter(e => !e.closest('.review-bar,.notes-overlay') && !e.matches('main, .page-wrapper, .main-wrapper, script') && ![...document.body.querySelectorAll('nav.meganav_component, main > *, footer')].some(o => o !== e && o.contains(e)) );
      for (const e of [...new Set(tops)]) { if (e.querySelector('main')) continue; const cls = [...e.classList]; const sc = cls.find(c => c.startsWith('section_')) || (e.tagName === 'NAV' ? 'meganav_component' : e.tagName === 'FOOTER' ? (cls[0] || 'footer') : cls[0] || e.tagName.toLowerCase());
        sections.push({ component: sc, mode: cls.filter(c => c.startsWith('color-mode-')).map(c => c.slice(11))[0] || null, tree: sc === 'meganav_component' ? { tag: 'nav', classes: cls, note: 'Mega Nav component (synced from Webflow)' } : node(e) }) }
      return { title: document.title, description: meta('description'), canonical: document.querySelector('link[rel=canonical]')?.href || null, robots: meta('robots') || null,
        og: Object.fromEntries([...document.querySelectorAll('meta[property^="og:"],meta[name^="twitter:"]')].map(m => [m.getAttribute('property') || m.name, m.content])),
        jsonld: [...document.querySelectorAll('script[type="application/ld+json"]')].map(s => { try { return JSON.parse(s.textContent) } catch (e) { return { invalid: s.textContent.slice(0, 200) } } }),
        lang: document.documentElement.lang, bodyClasses: [...document.body.classList], sections }; });
    const sig = n => n.tag + (n.classes ? '.' + n.classes.join('.') : '') + (n.children ? '{' + n.children.map(sig).join(' ') + '}' : '');
    const collapse = s => s; const slug = pg === '/' ? 'home' : pg.replace(/^\/|\/$/g, '').replace(/\//g, '__');
    for (const s of data.sections) { // props + repeated groups
      const props = []; const groups = [];
      const walk = (n, pth) => { const name = (n.classes && n.classes.find(c => c.includes('_')) || (n.classes && n.classes[0]) || n.tag);
        if (n.tag === 'img') props.push({ kind: 'image', at: pth, name }); else if (n.tag === 'a' || (n.tag === 'button')) props.push({ kind: n.tag === 'a' ? 'link' : 'button', at: pth, name });
        if (n.text !== undefined) props.push({ kind: 'text', at: pth, name }); else if (n.html !== undefined) props.push({ kind: 'richtext', at: pth, name });
        if (n.children) { const sigs = n.children.map(sig); let i = 0; while (i < sigs.length) { let j = i; while (j + 1 < sigs.length && sigs[j + 1] === sigs[i]) j++; if (j > i && n.children[i].tag !== '#text') groups.push({ at: pth, item: (n.children[i].classes || [n.children[i].tag]).join('.'), count: j - i + 1 }); i = j + 1 }
          n.children.forEach((c, k) => walk(c, pth + '/' + k)) } };
      walk(s.tree, ''); const sg = sig(s.tree).replace(/(\S+)( \1)+/g, '$1*');
      const c = comps[s.component] = comps[s.component] || { component: s.component, name: 'Section — ' + s.component.replace(/^section_/, '').replace(/[-_]/g, ' ').replace(/\b\w/g, m => m.toUpperCase()), uses: [], modes: [], structures: {} };
      c.uses.push(slug); if (s.mode && !c.modes.includes(s.mode)) c.modes.push(s.mode);
      const st = c.structures[sg] = c.structures[sg] || { pages: [], props: props.length, kinds: props.reduce((a, x) => (a[x.kind] = (a[x.kind] || 0) + 1, a), {}), repeats: groups };
      st.pages.push(slug); }
    fs.writeFileSync(path.join(out, 'pages', slug + '.json'), JSON.stringify({ path: pg, ...data }, null, 1)); await p.close();
  }
  await b.close();
  const list = Object.values(comps).map(c => ({ ...c, structures: Object.entries(c.structures).map(([signature, v]) => ({ ...v, signature })) }));
  fs.writeFileSync(path.join(out, 'components.json'), JSON.stringify(list, null, 1));
  console.log('pages', pages.length, 'section components', list.length, 'with more than one structure', list.filter(c => c.structures.length > 1).length);
})();
