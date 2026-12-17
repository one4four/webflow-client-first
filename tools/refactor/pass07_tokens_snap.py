"""Pass 7: (a) add the extra semantic Colour Mode tokens from extra-tokens.json to site.css (idempotent, between markers);
(b) snap raw colours that are not brand primitives to the nearest primitive (CIE76 in Lab), outside gradients/shadows.
Then re-extract tokens-raw.json and rerun pass03 (which reads the same extra-tokens.json for its candidate lists).
Usage: python3 -I pass07_tokens_snap.py <site> <extra-tokens.json> <snap-report.json>"""
import sys, re, json, os
site, extrap, outp = sys.argv[1:4]
cssp = os.path.join(site, 'css/site.css'); css = open(cssp, encoding='utf-8').read()
extra = json.load(open(extrap))['tokens']
A, B = '/* pass07-tokens:start */', '/* pass07-tokens:end */'
sels = ['body,.color-mode-cream', '.color-mode-white', '.color-mode-tint', '.color-mode-forest', '.color-mode-sage']
block = A + '\n' + '\n'.join(s + '{' + ';'.join(f'{n}:var({v[i]})' for n, v in extra.items()) + '}' for i, s in enumerate(sels)) + '\n' + B
css = re.sub(re.escape(A) + r'.*?' + re.escape(B) + r'\n?', '', css, flags=re.S)
# primitives from :root
prim = {}
for m in re.finditer(r'(--(?:sage|cream|stone|clay|white|error)[\w-]*)\s*:\s*(#[0-9a-fA-F]{3,6})\b', css): prim.setdefault(m.group(1), m.group(2))
def rgb(h):
    h = h.lstrip('#'); h = ''.join(c * 2 for c in h) if len(h) == 3 else h
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
def lab(h):
    r, g, b = [(c / 255) for c in rgb(h)]; f = lambda c: ((c + .055) / 1.055) ** 2.4 if c > .04045 else c / 12.92
    r, g, b = f(r), f(g), f(b); x = (r * .4124 + g * .3576 + b * .1805) / .95047; y = r * .2126 + g * .7152 + b * .0722; z = (r * .0193 + g * .1192 + b * .9505) / 1.08883
    f2 = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
    return (116 * f2(y) - 16, 500 * (f2(x) - f2(y)), 200 * (f2(y) - f2(z)))
PL = {n: lab(h) for n, h in prim.items()}; PH = {'#' + ''.join('%02X' % c for c in rgb(h)): n for n, h in prim.items()}
snaps = []
def rule(m):
    sel, body = m.group(1), m.group(2)
    if sel.strip().startswith(('@', ':root')) or 'legacy' in sel or 'meganav' in sel or 'review-' in sel: return m.group(0)
    def decl(d):
        if ':' not in d: return d
        p, v = d.split(':', 1); pn = p.strip()
        if pn.startswith('--') or re.search(r'gradient|url\(|shadow|mask', pn + v): return d
        def hx(h):
            raw = h.group(0)
            if len(raw) not in (4, 7): return raw
            key = '#' + ''.join('%02X' % c for c in rgb(raw))
            if key in PH: return raw
            L = lab(raw); n, dist = min(((n, sum((a - b) ** 2 for a, b in zip(L, pl)) ** .5) for n, pl in PL.items()), key=lambda t: t[1])
            snaps.append({'selector': ' '.join(sel.split())[:90], 'prop': pn, 'from': raw, 'to': n, 'to_hex': prim[n], 'deltaE': round(dist, 1)})
            return f'var({n})'
        return p + ':' + re.sub(r'#[0-9a-fA-F]{3,8}\b', hx, v)
    return sel + '{' + ';'.join(decl(d) for d in body.split(';')) + '}'
css = re.sub(r'([^{}]+)\{([^{}]*)\}', rule, css)
open(cssp, 'w', encoding='utf-8').write(css.rstrip('\n') + '\n' + block + '\n')
json.dump(snaps, open(outp, 'w'), indent=1); print('tokens added', len(extra), 'snapped', len(snaps))
for s in sorted(snaps, key=lambda s: -s['deltaE']): print(' ', s['from'], '->', s['to'], s['to_hex'], 'dE', s['deltaE'], '|', s['prop'], '|', s['selector'][:50])
