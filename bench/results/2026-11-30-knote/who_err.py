import sys,json
from pathlib import Path
from collections import Counter
from lxml import etree
sys.path.insert(0,'/home/user/tei-agent/scripts'); sys.path.insert(0,'/home/user/tei-agent')
import eval_gold as G
T='{http://www.tei-c.org/ns/1.0}'; X='{http://www.w3.org/XML/1998/namespace}id'
def reg(root):
    d={}
    for p in root.iter(T+'person'):
        d[p.get(X)]=' / '.join(''.join(n.itertext()).strip() for n in p.iter(T+'persName'))[:30]
    return d
K=Path('.')
for cond in sys.argv[1:]:
    c=Counter()
    for i in ['ko-knote-03','ko-knote-15','ko-knote-28','ko-knote-13','ko-knote-18','ko-knote-22']:
        gx=(K/'data'/f'{i}.xml').read_text(); groot=etree.fromstring(gx.encode()); gr=reg(groot)
        gb=[x for x in G.gold_blocks(gx) if G.raw_of_block(x)]; gt=G.text_of(gb)
        px=(K/f'res/{cond}/{i}_pred.xml').read_text(); proot=etree.fromstring(px.encode()); pr=reg(proot)
        pb=[etree.tostring(proot.find(f'.//{T}body'),encoding='unicode')]; pt=G.text_of(pb)
        gm={(s,e):a.get('who','') for n,s,e,a in G.spans(gb) if n=='said'}
        for n,s,e,a in G.align(G.spans(pb),pt,gt):
            if n!='said' or (s,e) not in gm: continue
            gw=gm[(s,e)].split(' ')[0].lstrip('#'); pw=a.get('who','').split(' ')[0].lstrip('#')
            gn=gr.get(gw,gw); pn=pr.get(pw,pw)
            if gw and not (set(gn.split(' / '))&set(pn.split(' / '))): c[(i[-2:],gn,pn)]+=1
    print(cond, sum(c.values())); 
    for k,v in c.most_common(12): print('  ',v,k)
