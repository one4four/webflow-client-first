// Applies a flatten plan to every page with JavaScript disabled (so the DOM is the source), then writes the HTML back.
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
(async () => {
  const [base, site, planPath, pagesFile] = process.argv.slice(2);
  const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));
  const pages = fs.readFileSync(pagesFile, 'utf8').split('\n').map(s => s.trim()).filter(Boolean);
  const b = await chromium.launch(); const ctx = await b.newContext({ javaScriptEnabled: false });
  const totals = {};
  for (const pg of pages) {
    const p = await ctx.newPage(); await p.goto(base + pg, { waitUntil: 'load' });
    const res = await p.evaluate((plan) => { const counts = {};
      for (const [sel, pl] of Object.entries(plan)) { if (pl.kind === 'dynamic' || pl.kind === 'pseudo-nth') continue; let els = [];
        try { els = [...document.querySelectorAll(pl.subject)] } catch (e) { continue }
        els = els.filter(e => !e.closest('.legacy-glp1,.text-rich-text,.review-bar'));
        // only pseudo-elements that actually render
        if (pl.kind === 'pseudo') els = els.filter(e => { const c = getComputedStyle(e, '::' + pl.pos).content; return c && c !== 'none' && c !== 'normal' });
        counts[sel] = els.length;
        for (const e of els) {
          if (pl.kind === 'pseudo') { const c = getComputedStyle(e, '::' + pl.pos).content;
            let s = [...e.children].find(x => x.classList.contains(pl.insert) && x.dataset.pe === pl.pos);
            if (!s) { s = document.createElement('span'); s.className = pl.insert; s.dataset.pe = pl.pos; s.setAttribute('aria-hidden', 'true');
              if (c !== '""' && c !== "''") { const t = c.replace(/^["']|["']$/g, ''); if (/^counter\(/.test(c)) s.textContent = String([...e.parentElement.children].filter(x => x.matches(pl.subject)).indexOf(e) + 1); else if (/^attr\(/.test(c)) s.dataset.peContent = c; else s.textContent = t }
              pl.pos === 'before' ? e.prepend(s) : e.append(s) }
            for (const k of pl.combos) s.classList.add(k);
          } else for (const k of pl.add) e.classList.add(k);
        } }
      for (const [sel, pl] of Object.entries(plan)) { if (pl.kind !== 'pseudo-nth') continue; let n = 0;
        for (const e of document.querySelectorAll(pl.subject)) { const sp = [...e.children].find(x => x.classList.contains(pl.insert) && x.dataset.pe === pl.pos); if (sp) { sp.classList.add(pl.combo); n++ } }
        counts[sel] = n }
      return { counts, html: '<!DOCTYPE html>\n' + document.documentElement.outerHTML + '\n' }; }, plan);
    for (const [k, v] of Object.entries(res.counts)) totals[k] = (totals[k] || 0) + v;
    fs.writeFileSync(path.join(site, pg, 'index.html'), res.html); await p.close();
  }
  for (const [k, v] of Object.entries(totals)) plan[k].matches = v;
  fs.writeFileSync(planPath, JSON.stringify(plan, null, 1));
  const used = Object.values(plan).filter(p => p.matches > 0).length; console.log('pages', pages.length, 'selectors with matches', used); await b.close();
})();
