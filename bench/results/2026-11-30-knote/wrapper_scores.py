"""Exact entity F1 and person-reference F1 (persName and rs merged) of the lightweight wrapper, per run, pooled as in Table 3."""
import sys, json, re
from pathlib import Path
from lxml import etree
sys.path.insert(0, '/home/user/tei-agent/scripts'); sys.path.insert(0, '/home/user/tei-agent')
import eval_gold as G  # noqa
from collections import defaultdict, Counter  # noqa
K = Path(__file__).parent
exec(open(K / 'v9stats.py').read().split('out = {}')[0].split('import eval_gold as G  # noqa')[1])
out = {}
for lbl, grp, ids in [('ko_short_r1', 'dev', DEV), ('ko_short_r2', 'dev', DEV), ('ko_short_r1', 'Water', HELD), ('ko_short_r2', 'Water', HELD),
                      ('ko_long_r1', 'Salt', ['ko-knote-24']), ('ko_long_r1', 'Sorrows', ['ko-knote-08'])]:
    a = [0] * 6
    for i in ids:
        gb = gold(i); gt = G.text_of(gb)
        body, _ = body_of(K / f'res2/wrapper/{lbl}_{i}_pred.xml'); pb = [etree.tostring(body, encoding='unicode')]; pt = G.text_of(pb)
        sp = G.align(G.spans(pb), pt, gt)
        gs = [(n, s, e) for n, s, e, _ in G.spans(gb) if n in ENT and e > s]; ps = [(n, s, e) for n, s, e, _ in sp if n in ENT and e > s]
        m = lambda L: [('P', s, e) for n, s, e in L if n in ('persName', 'rs')]
        a[0] += pair(gs, list(ps), False); a[1] += len(gs); a[2] += len(ps)
        a[3] += pair(m(gs), m(ps), False); a[4] += len(m(gs)); a[5] += len(m(ps))
    out[f'{lbl}_{grp}'] = {'entity_F1': round(f1(a[0], a[1], a[2]), 3), 'person_F1': round(f1(a[3], a[4], a[5]), 3)}
json.dump(out, open(K / 'res2/wrapper_scores.json', 'w'), indent=1)
for k, v in out.items(): print(k, v)
