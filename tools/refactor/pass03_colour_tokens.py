"""Pass 3: replace primitive colour variables and raw colours on classes with Colour Mode tokens,
only where a semantic token has exactly that value in EVERY colour mode the class is used in (so nothing
changes visually). Everything else is listed in pass03-unresolved.json for a decision.
Usage: python3 -I pass03_colour_tokens.py <site-dir> <tokens-raw.json> <out-unresolved.json>"""
import sys, re, glob, os, json, collections
from html.parser import HTMLParser
site, rawp, outp = sys.argv[1:4]
raw = json.load(open(rawp)); root, modes = raw['root'], raw['modes']
norm = lambda v: {'#FFF': '#FFFFFF'}.get(v.strip().upper(), v.strip().upper())
PRIM = {n: norm(root[n]) for n in root if re.match(r'--(sage|cream|stone|clay|white|error)', n)}
HEX2PRIM = {}
for n, h in PRIM.items(): HEX2PRIM.setdefault(h, n)
FAMILY = [
 (re.compile(r'^color$'), ['--text-primary', '--text-secondary', '--text-accent', '--link', '--btn-text', '--accent']),
 (re.compile(r'^background'), ['--bg-primary', '--bg-secondary', '--btn-bg', '--btn-soft-bg', '--frame-block', '--accent', '--border', '--text-primary', '--text-accent']),
 (re.compile(r'^(border|outline)'), ['--border', '--accent', '--text-accent', '--focus', '--text-primary', '--frame-line']),
 (re.compile(r'^(fill|stroke)$'), ['--text-accent', '--text-primary', '--accent', '--text-secondary']),
]
_xp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'extra-tokens.json')
if os.path.exists(_xp):
    _fam = json.load(open(_xp))['family']; _seen = set()
    for i, (rx, lst) in enumerate(FAMILY):
        if rx.pattern in _fam: FAMILY[i] = (rx, lst + [t for t in _fam[rx.pattern] if t in modes['cream']]); _seen.add(rx.pattern)
    for pat, lst in _fam.items():
        if pat not in _seen: FAMILY.append((re.compile(pat), [t for t in lst if t in modes['cream']]))
VOID = {'img','br','hr','input','meta','link','source','path','circle','rect','line','polyline','use','col','area','wbr','track','embed','base'}
class Scan(HTMLParser):
    def __init__(s): super().__init__(); s.stack = []; s.use = collections.defaultdict(set)
    def handle_starttag(s, tag, attrs):
        cls = (dict(attrs).get('class') or '').split()
        m = next((c[11:] for c in cls if c.startswith('color-mode-')), None)
        cur = m or (s.stack[-1][1] if s.stack else 'cream')
        for c in cls: s.use[c].add(cur)
        if tag not in VOID: s.stack.append((tag, cur))
    def handle_startendtag(s, tag, attrs): s.handle_starttag(tag, attrs); 
    def handle_endtag(s, tag):
        for i in range(len(s.stack) - 1, -1, -1):
            if s.stack[i][0] == tag: del s.stack[i:]; break
sc = Scan()
for p in glob.glob(site + '/**/*.html', recursive=True):
    if 'glp-1-explained' in p: continue
    sc.stack = []; sc.feed(open(p, encoding='utf-8').read())
css_path = os.path.join(site, 'css/site.css'); css = open(css_path, encoding='utf-8').read()
unresolved = []; done = collections.Counter()
def subject_modes(selector):
    ms = set(); ok = False
    for sel in selector.split(','):
        sel = re.sub(r'::?[\w-]+(\([^)]*\))?', '', sel).strip()
        if not sel: continue
        forced = re.search(r'\.color-mode-(\w+)', sel)
        last = re.split(r'[\s>+~]+', sel)[-1]
        classes = [c for c in re.findall(r'\.([\w-]+)', last) if not c.startswith('color-mode-')]
        if forced and not classes: return None
        if not classes: return None
        used = None
        for c in classes:
            u = sc.use.get(c, set()); used = u if used is None else (used & u)
        if forced: used = {forced.group(1)}
        if not used: return None
        ms |= used; ok = True
    return ms if ok else None
def repl_rule(m):
    selector, body = m.group(1), m.group(2)
    if selector.strip().startswith(('@', ':root')) or re.fullmatch(r'\s*(\.color-mode-[\w-]+(\[class\])?|body|html)(\s*,\s*(\.color-mode-[\w-]+(\[class\])?|body|html))*\s*', selector): return m.group(0)
    if 'legacy' in selector or 'meganav' in selector: return m.group(0)
    ms = subject_modes(selector)
    def repl_decl(d):
        prop, val = d.group(1).strip(), d.group(2)
        if prop.startswith('--'): return d.group(0)
        fam = next((c for rx, c in FAMILY if rx.match(prop)), None)
        def one(tok):
            t = tok.group(0)
            h = PRIM.get(tok.group(1)) if tok.group(1) else norm(t)
            if tok.group(1) is None and h not in HEX2PRIM: unresolved.append({'selector': selector.strip()[:90], 'prop': prop, 'value': t, 'why': 'raw colour with no primitive'}); return t
            if fam and ms:
                for cand in fam:
                    if all(norm(modes[mm][cand]) == h for mm in ms): done[cand] += 1; return f'var({cand})'
            unresolved.append({'selector': selector.strip()[:90], 'prop': prop, 'value': t, 'modes': sorted(ms) if ms else None, 'why': 'no semantic token equals this in every mode used' if ms else 'class usage/mode unknown'})
            return t
        if 'gradient' in val or 'url(' in val or prop in ('box-shadow', 'text-shadow', 'filter', 'content'): 
            if re.search(r'var\(--(sage|cream|stone|clay|white|error)|#[0-9a-fA-F]{3,8}\b|rgba?\(', val): unresolved.append({'selector': selector.strip()[:90], 'prop': prop, 'value': val[:80], 'why': 'gradient/shadow/image: Designer or decision'})
            return d.group(0)
        new = re.sub(r'var\((--(?:sage|cream|stone|clay|white|error)[\w-]*)\)|#[0-9a-fA-F]{3,8}\b(?![\w-])', lambda t: one(t) if (t.group(1) or True) else t.group(0), val)
        return f'{d.group(1)}:{new}'
    return selector + '{' + re.sub(r'([\w-]+)\s*:\s*([^;{}]+)', repl_decl, body) + '}'
new = re.sub(r'([^{}]+)\{([^{}]*)\}', repl_rule, css)
open(css_path, 'w', encoding='utf-8').write(new)
json.dump(unresolved, open(outp, 'w'), indent=1)
print('replaced', sum(done.values()), dict(done.most_common(8))); print('unresolved', len(unresolved), collections.Counter(u['why'] for u in unresolved))
