import sys, re, json, glob, os, collections
from html.parser import HTMLParser
VOID={'img','br','hr','input','meta','link','source','path','circle','rect','line','polyline','use'}
class T(HTMLParser):
    def __init__(s): super().__init__(); s.root={'tag':'root','cls':[],'kids':[]}; s.stack=[s.root]
    def handle_starttag(s,tag,attrs):
        a=dict(attrs); n={'tag':tag,'cls':(a.get('class') or '').split(),'kids':[],'style':bool(a.get('style'))}
        s.stack[-1]['kids'].append(n)
        if tag not in VOID: s.stack.append(n)
    def handle_endtag(s,tag):
        for i in range(len(s.stack)-1,0,-1):
            if s.stack[i]['tag']==tag: del s.stack[i:]; break
def find(n,pred,out):
    if pred(n): out.append(n); return
    for k in n['kids']: find(k,pred,out)
def sig(n,depth=0,maxd=6):
    if n['tag'] in ('svg','script','style'): return n['tag']
    s=n['tag']+('.'+'.'.join(n['cls']) if n['cls'] else '')
    if depth>=maxd or not n['kids']: return s
    kids=[sig(k,depth+1,maxd) for k in n['kids']]
    # collapse repeats
    out=[];
    for k in kids:
        if out and out[-1][0]==k: out[-1][1]+=1
        else: out.append([k,1])
    return s+'{'+' '.join(k+(f'*{c}' if c>1 else '') for k,c in out)+'}'
site=sys.argv[1]; res={}
for p in sorted(glob.glob(site+'/**/index.html',recursive=True)):
    rel=os.path.relpath(p,site)
    if re.match(r'(start-here|review|notes)',rel): continue
    t=T(); t.feed(open(p).read()); secs=[]
    find(t.root,lambda n:any(c.startswith('section_') for c in n['cls']) or n['tag'] in('nav','footer'),secs)
    res[rel]=[(next((c for c in n['cls'] if c.startswith('section_')),n['tag']),[c for c in n['cls'] if c.startswith('color-mode')],sig(n)) for n in secs]
json.dump(res,open(sys.argv[2],'w'),indent=1)
allsig=collections.Counter(s for v in res.values() for _,_,s in v)
print(len(res),'pages', sum(len(v) for v in res.values()),'sections', len(allsig),'unique structures')
for name,mode,s in res['index.html']: print('\n##',name,mode,len(s)); print(s[:700])
