"""Pass 4+5: flatten static non-native selectors (descendant, child, class->tag, ::before/::after) into
real classes and real elements. Dynamic ones (hover/focus on an ancestor, JS-toggled state, attributes) are
left alone and listed for an interaction or variant. Usage:
  python3 -I pass05_flatten.py plan <site> <plan.json>      then  node pass05_apply.js <baseUrl> <site> <plan.json> <pages.txt>
  python3 -I pass05_flatten.py css <site> <plan.json>       (after the node step filled in match counts)"""
import sys, re, json, os
cmd, site, planp = sys.argv[1:4]
cssp = os.path.join(site, 'css/site.css')
SIMPLE = re.compile(r'^((\.[\w-]+)+|[a-z][a-z0-9]*|\*|:root)(:(hover|focus|focus-visible|active|focus-within|visited|first-child|last-child))?(::placeholder)?$')
TAGNAME = {'li':'item','em':'accent','svg':'icon','img':'image','a':'link','p':'text','span':'span','strong':'strong','ul':'list','ol':'list','h1':'heading','h2':'heading','h3':'heading','h4':'heading','summary':'summary','input':'input','label':'label','button':'button','path':'path','video':'video','iframe':'frame','figure':'figure','blockquote':'quote','div':'block','small':'small','sup':'sup','details':'details','td':'cell','th':'head-cell','tr':'row','table':'table','select':'select','textarea':'textarea'}
DYNAMIC = re.compile(r':(hover|focus|focus-visible|focus-within|active|checked|has|not|nth-child|nth-of-type|first-of-type|last-of-type|target|disabled|open)\b.*[\s>+~]|\[|\.w--|\.is-(open|scrolled|end|active|visible|current|expanded|playing|loaded|stuck|hidden|shown|selected|filtered)\b|:has\(|:not\(|:nth|:checked|::-webkit|:-webkit|\+|~')
SKIP = re.compile(r'legacy|meganav|text-rich-text|review-bar|\.w-|^\*|^html|^body\b|^\[|^::|^:focus')
def norm(s): return re.sub(r'\s+', ' ', re.sub(r'\s*([>+~])\s*', r' \1 ', s)).strip()
def parts_of(css):
    css2 = re.sub(r'/\*.*?\*/', lambda m: ' ' * len(m.group(0)), css, flags=re.S)
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', css2):
        sel = m.group(1).strip()
        if sel.startswith('@') or ';' in sel: sel = sel.split(';')[-1].strip()
        if not sel or sel.startswith('@') or re.match(r'^(from|to|\d+%)', sel): continue
        yield m, [norm(p) for p in sel.split(',') if p.strip()]
def plan_one(part):
    if SIMPLE.match(part) or SKIP.search(part): return None
    nm = re.match(r'^((?:\.[\w-]+)+):nth-child\((\d*)n ?\+ ?(\d+)\)::?(before|after)$', part)
    if nm:
        o = re.findall(r'\.([\w-]+)', nm.group(1))[0]; name = f"{o}{'-' if '_' in o else '_'}{'marker' if nm.group(4) == 'before' else 'tail'}"
        return {'kind': 'pseudo-nth', 'pos': nm.group(4), 'subject': part[:part.rfind('::') if '::' in part else part.rfind(':')], 'insert': name, 'combo': 'is-alt-' + nm.group(3), 'new': f'.{name}.is-alt-{nm.group(3)}'}
    pseudo = None; base = part
    pm = re.search(r'::?(before|after)$', base)
    if pm: pseudo = pm.group(1); base = base[:pm.start()]
    if DYNAMIC.search(part) or re.search(r'::?(before|after)', base): return {'kind': 'dynamic'}
    state = ''
    sm = re.search(r':(hover|focus|focus-visible|active)$', base)
    if sm and not pseudo: state = sm.group(0); base = base[:sm.start()]
    elif re.search(r':[\w-]+', base): return {'kind': 'dynamic'}
    comps = [c for c in re.split(r' (?:> )?', base) if c and c != '>']
    last = comps[-1]; anc = comps[:-1]
    cls = lambda comp: re.findall(r'\.([\w-]+)', comp)
    def combo_of(comp):
        cs = cls(comp)
        if not cs: return None
        return 'is-' + '-'.join(c.replace('color-mode-', 'on-').replace('is-', '').replace('_', '-') for c in cs)
    lc = cls(last); ltag = re.match(r'^[a-z][a-z0-9]*', last)
    combos = []
    if lc:
        owner_classes = lc; rest = anc
    else:
        if not (ltag and anc and cls(anc[-1])): return {'kind': 'dynamic'}
        oc = cls(anc[-1]); basec = next((c for c in oc if not c.startswith('is-') and not c.startswith('color-mode-')), None)
        if not basec: return {'kind': 'dynamic'}
        owner_classes = [f"{basec}{'-' if '_' in basec else '_'}{TAGNAME.get(ltag.group(0), ltag.group(0))}"]
        combos += [c for c in oc if c.startswith('is-')] + ['is-' + c.replace('color-mode-', 'on-') for c in oc if c.startswith('color-mode-')]
        rest = anc[:-1]
    for a in rest:
        if not cls(a): return {'kind': 'dynamic'}
        combos.append(combo_of(a))
    combos = list(dict.fromkeys(combos))
    if pseudo:
        o = owner_classes[0]; name = f"{o}{'-' if '_' in o else '_'}{'marker' if pseudo == 'before' else 'tail'}"
        pc = [c for c in owner_classes[1:]] + combos
        pc = list(dict.fromkeys(c if c.startswith('is-') else 'is-' + c.replace('_', '-') for c in pc))
        return {'kind': 'pseudo', 'pos': pseudo, 'subject': base, 'insert': name, 'combos': pc, 'new': '.' + name + ''.join('.' + c for c in pc)}
    if lc:
        if not combos: return None
        return {'kind': 'combo', 'subject': base, 'add': combos, 'new': '.' + '.'.join(lc) + ''.join('.' + c for c in combos) + state}
    return {'kind': 'class', 'subject': base, 'add': owner_classes + combos, 'new': '.' + owner_classes[0] + ''.join('.' + c for c in combos) + state}
css = open(cssp, encoding='utf-8').read()
if cmd == 'plan':
    plan = {}
    for m, parts in parts_of(css):
        for p in parts:
            if p not in plan:
                r = plan_one(p)
                if r: plan[p] = r
    json.dump(plan, open(planp, 'w'), indent=1)
    import collections; print(collections.Counter(v['kind'] for v in plan.values()))
else:
    plan = json.load(open(planp)); out = []; pos = 0; n = 0
    inserts = {v['insert'] for v in plan.values() if v.get('kind') == 'pseudo' and v.get('matches', 0) > 0}
    css2 = re.sub(r'/\*.*?\*/', lambda m: ' ' * len(m.group(0)), css, flags=re.S)
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', css2):
        raw = css[m.start(1):m.end(1)]; lead = ''
        cm = ''.join(re.findall(r'/\*.*?\*/', raw, flags=re.S)); raw = re.sub(r'/\*.*?\*/', '', raw, flags=re.S); sel = raw
        if ';' in raw and not raw.strip().startswith('@'): lead, sel = raw.rsplit(';', 1); lead += ';'
        if sel.strip().startswith('@') or re.match(r'^\s*(from|to|\d+%)', sel): continue
        new_parts = []; changed = False; has_pseudo = False
        for p in sel.split(','):
            k = norm(p); pl = plan.get(k)
            if pl and pl['kind'] != 'dynamic' and pl.get('matches', 0) > 0: new_parts.append(pl['new']); changed = True; has_pseudo |= pl['kind'] == 'pseudo'
            elif re.search(r'::?(before|after)$', k) and k not in ('::before', '::after', '*::before', '*::after'):
                # dynamic rule on a pseudo-element that became a real span: point it at the span
                pm = re.search(r'::?(before|after)$', k); basek = k[:pm.start()]
                lastc = re.split(r' (?:> )?', basek)[-1]; lcs = re.findall(r'\.([\w-]+)', lastc)
                nm = None
                if lcs:
                    o = lcs[0]; cand = f"{o}{'-' if '_' in o else '_'}{'marker' if pm.group(1) == 'before' else 'tail'}"
                    if cand in inserts: nm = cand
                if nm: new_parts.append(basek + ' > .' + nm); changed = True
                else: new_parts.append(p.strip())
            else: new_parts.append(p.strip())
        if changed:
            body = css[m.start(2):m.end(2)]
            if has_pseudo and all((plan.get(norm(p)) or {}).get('kind') == 'pseudo' for p in sel.split(',')):
                body = re.sub(r'(^|;)\s*content\s*:\s*("[^"]*"|\'[^\']*\'|[^;]+)\s*(;|$)', r'\1', body)
            out.append(css[pos:m.start(1)] + (cm + ' ' if cm else '') + lead + ('\n' if lead else '') + ','.join(new_parts) + '{' + body + '}'); pos = m.end(0); n += 1
    out.append(css[pos:]); open(cssp, 'w', encoding='utf-8').write(''.join(out)); print('rules rewritten', n)
