"""Regenerates a stylesheet from styles.json in the order Webflow would emit it: at-rules and variables, tag styles,
base classes, combos (fewest classes first), then each breakpoint block; non-native rules last (they are the embed debt).
!important is dropped for native styles on purpose: Webflow has none, so the visual diff shows where the cascade relied on it.
Usage: python3 -I gen_css.py <styles.json> <out.css> [--keep-important]"""
import sys, json
src, out = sys.argv[1:3]; keep = '--keep-important' in sys.argv
d = json.load(open(src)); MEDIA = {v: k for k, v in d['breakpoints'].items()}
ORDER = ['main', 'xl', 'xxl', 'xxxl', 'medium', 'small', 'tiny']
o = [a['text'] for a in d['preamble'] if a['text'].startswith(('@import', '@font-face', '@keyframes', '@charset'))]
for v in d['variables']:
    r = v['selector'] + '{' + ';'.join(f'{k}:{x}' for k, x in v['custom'].items()) + '}'
    o.append(f"@media {v['media']}{{{r}}}" if v['media'] else r)
styles = sorted(d['styles'], key=lambda s: (0 if s['type'] == 'tag' else len(s['classes']), s['order']))
def sel(s, state):
    base = s['name'] if s['type'] == 'tag' else '.' + '.'.join(s['classes'])
    for st in (state.split(':') if state else []): base += ('::' if st == 'placeholder' else ':') + st
    return base
for bp in ORDER:
    block = []
    for s in styles:
        for vk, decl in s['variants'].items():
            b, _, state = vk.partition(':')
            if b != bp: continue
            block.append(sel(s, state) + '{' + ';'.join(f"{k}:{v['value']}{' !important' if keep and v.get('important') else ''}" for k, v in decl.items()) + '}')
    if not block: continue
    o.append('\n'.join(block) if bp == 'main' else f"@media {MEDIA[bp]}{{\n" + '\n'.join(block) + '\n}')
for n in sorted(d['nonNative'], key=lambda n: n['order']):
    body = ';'.join(f'{k}:{v}' for k, v in {**n['decl'], **n.get('custom', {})}.items())
    r = n['selector'] + '{' + body + '}'; o.append(f"@media {n['media']}{{{r}}}" if n['media'] else r)
open(out, 'w', encoding='utf-8').write('\n'.join(o) + '\n'); print('wrote', out, len(styles), 'styles', len(d['nonNative']), 'non-native rules')
