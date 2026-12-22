"""Compile spec/styles.json into Webflow data_style_tool action batches.
Usage: python3 -I compile_styles.py <styles.json> <variable-map.json> <wf_styles_names.txt> <outdir> [--site <spec/site dir>]

--site: scan the spec pages for colour-mode classes (color-mode-<mode>) and carry each one
onto the element's own base class: variable mode + color + background-color bound to the
Colour Mode tokens. The prototype paints modes with an attribute rule
([class*="color-mode-"]{background-color;color}) that Webflow cannot hold; without this pass
the mode switches but nothing repaints (EH Dec 18: 45 sections shipped with dark text on dark).
"""
import json, re, sys, os, glob
SITE = None
if '--site' in sys.argv:
    _i = sys.argv.index('--site'); SITE = sys.argv[_i+1]; del sys.argv[_i:_i+2]
SP, VM, WFN, OUT = sys.argv[1:5]
S = json.load(open(SP)); vm = json.load(open(VM))
t = open(WFN).read(); wf = {x['selector'] for x in json.loads(t[t.index('{'):])['result']} | set(sys.argv[5:])

# spec var -> (webflow id, webflow cssName)
PRIM_GROUP = {'sage':'sage','cream':'cream','stone':'stone','clay':'clay'}
V = {}
for k, pid in vm['primitives'].items():
    g = k.split('-')[0]
    if g in PRIM_GROUP: css = f'--_primitives---{g}--{k}'
    elif k.startswith('error'): css = f'--_primitives---status--{k}'
    elif k == 'white': css = '--_primitives---base--white'
    else: continue
    V['--'+k] = (pid, css)
for grp in vm['plan'].values():
    for css, v in grp.items():
        V[css] = (v['id'], '--'+v['name'])
V.update({
 '--font-heading': ('relume-variable--font-style-heading','--_typography---font-styles--heading'),
 '--font-body': ('relume-variable--font-style-body','--_typography---font-styles--body'),
 '--font-mono': ('variable-28e3e0f7-e0df-1ac9-5fe0-d1ab6db9479e','--_typography---font-styles--mono'),
 '--radius-small': ('relume-variable--radius-small','--_ui-styles---radius--small'),
 '--radius-medium': ('relume-variable--radius-medium','--_ui-styles---radius--medium'),
 '--radius-large': ('relume-variable--radius-large','--_ui-styles---radius--large'),
 '--radius-chip': ('variable-052b6ddb-401e-bdea-18f2-423c2c8381eb','--_ui-styles---radius--chip'),
 '--radius-round': ('variable-ba68d84e-7615-0b02-e0df-112d18a67ceb','--_ui-styles---radius--round'),
})
V['--white'] = V.get('--white', ('variable-44b79f31-ab9b-2544-7506-02f9268325b8','--_primitives---base--white'))
ROOT = {}
for blk in S['variables']:
    if blk['selector'] == ':root': ROOT.update(blk['custom'])
LITERAL = {k: ROOT[k] for k in ('--shadow-small','--shadow-large','--nav-height') if k in ROOT}
LITERAL['--border-primary'] = None  # alias of --border (fallback form)
unknown = set()

# ---- local custom properties: static cascade (Webflow API rejects custom property declarations) ----
FOREST = 'mode-95eff867-4c2f-39ce-a393-a563180214dc'
CS = 'collection-139f4ef2-8521-8181-4a7f-fc90894e2d6f'
MODE_CLASSES = {}   # selector -> mode id (token overrides become a Colour Mode)
LOCAL_DECL = {}     # var -> {bp: value} from base classes
COMBO_DECL = {}
GAPS = []
ORDER = ['main','medium','small','tiny']
for x in S['styles']:
    if x['type']!='class': continue
    sel='.'+'.'.join(x['classes'])
    for vk,props in x['variants'].items():
        for p,e in list(props.items()):
            if not e.get('custom'): continue
            if p in V:   # token override
                MODE_CLASSES[sel]=FOREST; del props[p]; continue
            if len(x['classes'])==1:
                LOCAL_DECL.setdefault(p,{})[vk]=str(e['value'])
            else:
                COMBO_DECL.setdefault(sel,{}).setdefault(vk,{})[p]=str(e['value'])
                GAPS.append(f'{sel} @{vk} sets {p}={e["value"]} (combo-level local variable: becomes a component variant style)')
            del props[p]
def local_at(var,bp):
    d=LOCAL_DECL.get(var,{}); val=None
    for b in ORDER:
        if b in d: val=d[b]
        if b==bp: break
    return val
def resolve_local(val,bp):
    for _ in range(4):
        new=re.sub(r'var\((--[\w-]+)(?:,\s*([^()]*))?\)', lambda m: (local_at(m.group(1),bp) or m.group(2) or m.group(0)) if m.group(1) in LOCAL_DECL else m.group(0), val)
        if new==val: break
        val=new
    return val
BYSEL={'.'+'.'.join(x['classes']):x for x in S['styles'] if x['type']=='class'}
LOCALRE0 = re.compile(r'var\((--[\w-]+)')
for sel,decl in COMBO_DECL.items():
    base=BYSEL.get('.'+sel[1:].split('.')[0]); combo=BYSEL[sel]
    if not base: continue
    for p,e in base['variants'].get('main',{}).items():
        raw=str(e['value']); used=set(LOCALRE0.findall(raw))
        for bp in ORDER:
            if any(u in decl.get(b,{}) for b in ORDER[:ORDER.index(bp)+1] for u in used):
                def lv(var,bp=bp):
                    val=None
                    for b in ORDER:
                        if var in decl.get(b,{}): val=decl[b][var]
                        elif var in LOCAL_DECL.get(var and var,{}) : pass
                        if b==bp: break
                    return val if val is not None else local_at(var,bp)
                v=raw
                for _ in range(4): v=re.sub(r'var\((--[\w-]+)(?:,\s*([^()]*))?\)', lambda m: (lv(m.group(1)) or m.group(0)) if (m.group(1) in LOCAL_DECL) else m.group(0), v)
                combo['variants'].setdefault(bp,{}).setdefault(p,{'value':v})
LOCALRE = re.compile(r'var\((--[\w-]+)')
for x in S['styles']:
    if x['type']!='class': continue
    main=x['variants'].get('main',{})
    for p,e in list(main.items()):
        raw=str(e['value']); used=[v for v in LOCALRE.findall(raw) if v in LOCAL_DECL]
        if not used: continue
        for bp in ['medium','small','tiny']:
            if any(bp in LOCAL_DECL[u] for u in used) and p not in x['variants'].get(bp,{}):
                x['variants'].setdefault(bp,{})[p]={'value':raw}
for x in S['styles']:
    if x['type']!='class': continue
    for vk,props in x['variants'].items():
        for p,e in props.items():
            v=str(e['value'])
            if any(f'var({k}' in v for k in LOCAL_DECL): e['value']=resolve_local(v, vk.split(':')[0])


def tr_inner(val):
    """Rewrite var(--x[,fb]) inside a composite value to Webflow css names or literals."""
    def rep(m):
        name, fb = m.group(1), m.group(2)
        if name == '--border-primary': name = '--border'
        if name in V: return f'var({V[name][1]})'
        if name in LITERAL and LITERAL[name]: return LITERAL[name]
        # component-local custom property: keep as is (declared on the class)
        return m.group(0)
    return re.sub(r'var\((--[\w-]+)\s*(,[^()]*(?:\([^()]*\))?[^()]*)?\)', rep, val)

def prop(p, ent):
    val = str(ent['value']).strip()
    if ent.get('custom'):
        name = p
        if p in V: name = V[p][1]          # local override of a token
        m = re.fullmatch(r'var\((--[\w-]+)\)', val)
        if m and m.group(1) in V: return {'property_name': name, 'variable_as_value': V[m.group(1)][0]}
        return {'property_name': name, 'property_value': tr_inner(val)}
    m = re.fullmatch(r'var\((--[\w-]+)\)', val)
    if m:
        n = m.group(1)
        if n in V: return {'property_name': p, 'variable_as_value': V[n][0]}
        if n in LITERAL and LITERAL[n]: return {'property_name': p, 'property_value': LITERAL[n]}
        unknown.add(n)
    return {'property_name': p, 'property_value': tr_inner(val)}


def split_top(v):
    out=[];depth=0;cur=''
    for ch in v:
        if ch=='(': depth+=1
        if ch==')': depth-=1
        if ch==' ' and depth==0:
            if cur: out.append(cur); cur=''
        else: cur+=ch
    if cur: out.append(cur)
    return out
def four(vals):
    t=vals+[None]*(4-len(vals))
    a,b,c,d=t
    if b is None: b=a
    if c is None: c=a
    if d is None: d=b
    return [a,b,c,d]
SIDES={'margin':['margin-top','margin-right','margin-bottom','margin-left'],
 'padding':['padding-top','padding-right','padding-bottom','padding-left'],
 'inset':['top','right','bottom','left'],
 'border-radius':['border-top-left-radius','border-top-right-radius','border-bottom-right-radius','border-bottom-left-radius']}
NOISE={k:('normal','auto','none') for k in ['font-variant-caps','font-variant-ligatures','font-variant-numeric','font-variant-east-asian','font-variant-alternates','font-size-adjust','font-language-override','font-kerning','font-optical-sizing','font-feature-settings','font-variation-settings','font-variant-position','font-variant-emoji','font-stretch','mask-composite','mask-mode']}
NOISE['font-style']=('normal',); NOISE['mask-origin']=('border-box',); NOISE['mask-clip']=('border-box',)
def clean(plist):
    names={p['property_name'] for p in plist}
    out=[]
    for p in plist:
        n=p['property_name']; v=p.get('property_value')
        if v=='initial': continue
        if n in NOISE and v in NOISE[n]: continue
        if n in ('-webkit-mask-position-x','-webkit-mask-position-y'):
            if 'mask-position' not in names:
                mx=next((q.get('property_value') for q in plist if q['property_name']=='-webkit-mask-position-x'),'center')
                my=next((q.get('property_value') for q in plist if q['property_name']=='-webkit-mask-position-y'),'center')
                out.append({'property_name':'mask-position','property_value':f'{mx} {my}'}); names.add('mask-position')
            continue
        if n.startswith('border-image-') or (n=='transition-behavior' and v=='normal'): continue
        if n in ('border','border-top','border-right','border-bottom','border-left'):
            side='' if n=='border' else n[6:]+'-'
            if f'border-{side or "top-"}width' in names: continue
            if v:   # API takes longhands only
                w=st=c=None
                for part in split_top(v):
                    if part in ('none','solid','dashed','dotted','double','groove','ridge','inset','outset','hidden'): st=part
                    elif re.match(r'^(-?[\d.]+(px|rem|em)?|thin|medium|thick)$',part): w=part
                    else: c=part
                for sd in (['top','right','bottom','left'] if n=='border' else [n[7:]]):
                    for kk,vv in (('width',w),('style',st),('color',c)):
                        ln=f'border-{sd}-{kk}'
                        if vv and ln not in names: out.append({'property_name':ln,'property_value':vv}); names.add(ln)
                continue
        if n=='gap' and v:
            vv=split_top(v); vv=vv+vv[:1]
            for ln,lv in zip(['row-gap','column-gap'],vv):
                if ln not in names: out.append({'property_name':ln,'property_value':lv}); names.add(ln)
            continue
        if n in ('list-style','transition-behavior'): continue
        if n=='mask' and v:
            m=re.match(r'^(url\([^)]*\)|[\w-]+-gradient\(.*\))\s*(.*)$',v)
            if m and 'mask-image' not in names:
                out.append({'property_name':'mask-image','property_value':m.group(1)}); names.add('mask-image')
                rest=m.group(2)
                for kw,ln in (('no-repeat','mask-repeat'),('contain','mask-size'),('cover','mask-size'),('center','mask-position')):
                    if kw in rest.split() and ln not in names: out.append({'property_name':ln,'property_value':kw}); names.add(ln)
            continue
        if n in SIDES and v is not None and '/' not in v:
            for ln,lv in zip(SIDES[n],four(split_top(v))):
                if ln not in names: out.append({'property_name':ln,'property_value':lv}); names.add(ln)
            continue
        if n in SIDES and 'variable_as_value' in p:
            for ln in SIDES[n]:
                if ln not in names: out.append({'property_name':ln,'variable_as_value':p['variable_as_value']}); names.add(ln)
            continue
        if n=='overflow' and v:
            vv=split_top(v); vv=vv+vv[:1]
            for ln,lv in zip(['overflow-x','overflow-y'],vv):
                if ln not in names: out.append({'property_name':ln,'property_value':lv}); names.add(ln)
            continue
        if n=='background' and 'variable_as_value' in p:
            if 'background-color' not in names: out.append({'property_name':'background-color','variable_as_value':p['variable_as_value']})
            continue
        if n=='flex' and v and len(split_top(v))==3:
            for ln,lv in zip(['flex-grow','flex-shrink','flex-basis'],split_top(v)):
                if ln not in names: out.append({'property_name':ln,'property_value':lv}); names.add(ln)
            continue
        out.append(p)
    return out

BPMAP = {'main':'main','medium':'medium','small':'small','tiny':'tiny'}
classes = [x for x in S['styles'] if x['type'] == 'class']
classes.sort(key=lambda x: (len(x['classes']), x['order']))
actions = []; created = 0; updated = 0; skipped = []
for x in classes:
    sel = '.' + '.'.join(x['classes']); name = x['classes'][-1]; parents = x['classes'][:-1]
    for vk, props in sorted(x['variants'].items(), key=lambda kv: (kv[0] != 'main', kv[0])):
        bp, _, ps = vk.partition(':')
        if bp not in BPMAP: skipped.append((sel, vk)); continue
        plist = clean([prop(p, e) for p, e in props.items()])
        lab = f'{sel}@{vk}'
        if vk == 'main' and sel not in wf:
            a = {'create_style': {'name': name, 'properties': plist}}
            if parents: a['create_style']['parent_style_names'] = parents
            created += 1; wf.add(sel)
        else:
            u = {'style_name': name, 'properties': plist}
            if parents: u['parent_style_names'] = parents
            if bp != 'main': u['breakpoint_id'] = bp
            if ps: u['pseudo'] = ps
            a = {'update_style': u}; updated += 1
            if sel not in wf:  # breakpoint before base exists: create empty base first
                actions.append({'label': sel+'@create', 'create_style': {'name': name, 'properties': [], **({'parent_style_names': parents} if parents else {})}}); wf.add(sel)
        if 'update_style' in a and not plist: continue
        a['label'] = lab; actions.append(a)
for sel,mode in MODE_CLASSES.items():
    cl=sel[1:].split('.')
    a={'label':sel+'@mode','set_style_variable_mode':{'style_name':cl[-1],'variable_collection_id':CS,'mode_id':mode}}
    if cl[:-1]: a['set_style_variable_mode']['parent_style_names']=cl[:-1]
    actions.append(a)
# ---- colour-mode carry (see --site in the docstring) ----
MODE_IDS = dict(vm.get('modes', {}))   # name -> mode id, 'base' = collection default
MODE_REPORT = []
if SITE:
    seen = {}
    for f in glob.glob(os.path.join(SITE, '**', '*.html'), recursive=True):
        for m in re.finditer(r'class="([^"]*\bcolor-mode-[a-z]+[^"]*)"', open(f, encoding='utf-8').read()):
            cl = m.group(1).split()
            mode = next(c for c in cl if c.startswith('color-mode-'))[len('color-mode-'):]
            base = next((c for c in cl if not c.startswith(('color-mode-', 'is-', 'section-bg'))), None)
            if not base: continue
            if seen.setdefault(base, mode) != mode:
                MODE_REPORT.append(f'.{base} used with two modes ({seen[base]}, {mode}): needs a variant, not built'); continue
    for base, mode in sorted(seen.items()):
        mid = MODE_IDS.get(mode)
        if mid is None: MODE_REPORT.append(f'.{base}: unknown mode {mode}'); continue
        if mid != 'base':
            actions.append({'label': f'.{base}@mode-{mode}', 'set_style_variable_mode': {'style_name': base, 'variable_collection_id': CS, 'mode_id': mid}})
        actions.append({'label': f'.{base}@mode-paint', 'update_style': {'style_name': base, 'properties': [
            {'property_name': 'color', 'variable_as_value': V['--text-primary'][0]},
            {'property_name': 'background-color', 'variable_as_value': V['--bg-primary'][0]}]}})
# ---- finalize: rules learned from the first EH push (Dec 17 2026) ----
PROTO_ONLY = re.compile(r'^\.(proto-notes_|status-live|status-stub|review-flag|shop-tile_proto)')
COLOR_VAR_STRING = {'fill','stroke','accent-color','caret-color'}   # API rejects variable_as_value here; var() string binds
ID2CSS = {v[0]: v[1] for v in V.values()}
DESIGNER = []
def finalize(actions):
    out=[]; have=set(wf)
    for a in actions:
        k=next(k for k in a if k!='label'); b=a[k]
        if k not in ('create_style','update_style'): out.append(a); continue
        name=b.get('name') or b.get('style_name'); chain=(b.get('parent_style_names') or [])+[name]
        sel='.'+'.'.join(chain)
        if PROTO_ONLY.match(sel): DESIGNER.append(f'{a["label"]}: prototype-only class, not built'); continue
        if any(c.startswith('w--') for c in chain):
            DESIGNER.append(f'{a["label"]}: Webflow state class, set it on the element state in the Designer'); continue
        for i in range(1,len(chain)):   # every parent chain must exist before a combo
            ps='.'+'.'.join(chain[:i])
            if ps not in have:
                c={'name':chain[i-1],'properties':[]}
                if i>1: c['parent_style_names']=chain[:i-1]
                out.append({'label':ps+'@create','create_style':c}); have.add(ps)
        props=[]
        for p in b.get('properties',[]):
            n=p['property_name']; v=p.get('property_value') or ''
            if n=='transition-behavior': continue
            if n in COLOR_VAR_STRING and 'variable_as_value' in p and p['variable_as_value'] in ID2CSS:
                p={'property_name':n,'property_value':f'var({ID2CSS[p["variable_as_value"]]})'}
            if re.search(r'url\((?![\'"]?data:)',v):
                DESIGNER.append(f'{a["label"]} {n}: {v} (upload the asset, set it in the Designer)'); continue
            props.append(p)
            if n in ('row-gap','column-gap'):   # the Designer stores both; grid-* drives its native gap control
                props.append({**p,'property_name':'grid-'+n})
        # Grid tracks (Dec 22, EH): the Designer canvas gives a grid with no explicit tracks 2 columns x 2 rows,
        # published CSS does not. Always write both; one column = minmax(0px, 1fr), rows = auto.
        names={p['property_name'] for p in props}
        disp=next((str(p.get('property_value','')) for p in props if p['property_name']=='display'),'')
        if 'grid' in disp and 'grid-template-columns' not in names:
            props.append({'property_name':'grid-template-columns','property_value':'minmax(0px, 1fr)'})
            names.add('grid-template-columns')
        if 'grid-template-columns' in names and 'grid-template-rows' not in names:
            props.append({'property_name':'grid-template-rows','property_value':'auto'})
        for p in props:
            if p['property_name'] in ('grid-column','grid-column-end') and re.search(r'1\s*/\s*-1|^-1$',str(p.get('property_value',''))):
                DESIGNER.append(f'{a["label"]} {p["property_name"]}: {p.get("property_value")} (use span N at each breakpoint)')
        if k=='update_style' and not props and not b.get('remove_properties'): continue
        b['properties']=props; have.add(sel); out.append(a)
    return out
actions=finalize(actions)
os.makedirs(OUT, exist_ok=True)
json.dump(DESIGNER, open(os.path.join(OUT,'designer-pass.json'),'w'), indent=1)
json.dump(GAPS+MODE_REPORT, open(os.path.join(OUT,'gaps.json'),'w'), indent=1)
json.dump(actions, open(os.path.join(OUT,'all.json'),'w'))
# batches of ~25 actions, capped by size
b=[]; cur=[]; size=0
for a in actions:
    s=len(json.dumps(a))
    if cur and (len(cur)>=25 or size+s>24000): b.append(cur); cur=[]; size=0
    cur.append(a); size+=s
if cur: b.append(cur)
for i,c in enumerate(b): json.dump(c, open(os.path.join(OUT,f'b{i:03d}.json'),'w'), separators=(',',':'))
print('actions',len(actions),'create',created,'update',updated,'batches',len(b),'skipped',skipped,'unknown vars',sorted(unknown))
