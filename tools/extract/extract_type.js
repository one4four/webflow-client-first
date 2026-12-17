const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const b = await chromium.launch(); const out = {};
  const probes = ['h1','h2','h3','h4','h5','h6','p','.heading-style-h1','.heading-style-h2','.heading-style-h3','.heading-style-h4','.heading-style-h5','.heading-style-h6','.text-size-large','.text-size-medium','.text-size-regular','.text-size-small','.text-size-tiny','.tagline','.button','.container-large','.container-medium','.container-small','.padding-global','.padding-section-small','.padding-section-medium','.padding-section-large'];
  const props = ['font-family','font-size','font-weight','line-height','letter-spacing','text-transform','font-style','max-width','padding-top','padding-bottom','padding-left','padding-right'];
  for (const w of [1440, 991, 767, 479]) {
    const p = await b.newPage({ viewport: { width: w, height: 900 } });
    await p.goto(process.argv[2]);
    out[w] = await p.evaluate(([probes, props]) => { const r = {};
      const host = document.querySelector('main') || document.body;
      for (const s of probes) { const el = s[0]=='.' ? Object.assign(document.createElement(s=='.button'?'a':'div'), {className: s.slice(1)}) : document.createElement(s);
        el.textContent = 'x'; host.appendChild(el); const cs = getComputedStyle(el); r[s] = {}; for (const k of props) r[s][k] = cs.getPropertyValue(k); el.remove(); }
      return r; }, [probes, props]);
    await p.close();
  }
  fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 1)); await b.close();
})();
