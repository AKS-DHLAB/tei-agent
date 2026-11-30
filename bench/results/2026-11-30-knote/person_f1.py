"""Entity F1 with persName and rs merged into one 'person reference' label (exact spans), per condition and run.
usage: person_f1.py"""
import sys, json, re
from pathlib import Path
from lxml import etree
sys.path.insert(0, '/home/user/tei-agent/scripts'); sys.path.insert(0, '/home/user/tei-agent')
import eval_gold as G
from collections import defaultdict, Counter
exec(open(Path(__file__).parent / 'v9stats.py').read().split('out = {}')[0].split('import eval_gold as G  # noqa')[1])
K = Path(__file__).parent
MERGE = {'persName': 'PERSON', 'rs': 'PERSON'}


def score(gb, body, merge):
    gt = G.text_of(gb); pb = [etree.tostring(body, encoding='unicode')]; pt = G.text_of(pb)
    m = (lambda n: MERGE.get(n, n)) if merge else (lambda n: n)
    gs = [(m(n), s, e) for n, s, e, _ in G.spans(gb) if n in ENT and e > s]
    ps = [(m(n), s, e) for n, s, e, _ in G.align(G.spans(pb), pt, gt) if n in ENT and e > s]
    pers = lambda L: [x for x in L if x[0] in ('PERSON', 'persName', 'rs')]
    return pair(gs, list(ps), False), len(gs), len(ps), pair(pers(gs), pers(ps), False), len(pers(gs)), len(pers(ps))


res = {}
jobs = [(c, r, K / (f'res/baseline_r{r}' if c == 'baseline' else f'res/{c}_r{r}'), '_raw.txt' if c == 'baseline' else '_pred.xml', DEV + HELD)
        for c in ('baseline', 'agent_neutral', 'agent_preset') for r in (1, 2)]
jobs += [(c, 1, K / f'res2/long/{c}_r1', s, LONG) for c, s in (('baseline', '_raw.txt'), ('agent_preset', '_pred.xml'))]
for c, r, d, suf, ids in jobs:
    for i in ids:
        gb = gold(i); body, _ = body_of(d / f'{i}{suf}')
        grp = 'dev' if i in DEV else i
        for merge in (False, True):
            tp, ng, np_, ptp, png, pnp = score(gb, body, merge)
            k = (c, r, grp, merge); a = res.setdefault(k, [0] * 6)
            for j, v in enumerate((tp, ng, np_, ptp, png, pnp)): a[j] += v
out = {}
for (c, r, grp, merge), a in res.items():
    out[f'{c}_r{r}_{grp}_{"merged" if merge else "separate"}'] = {'entity_F1': round(f1(a[0], a[1], a[2]), 3), 'person_F1': round(f1(a[3], a[4], a[5]), 3)}
json.dump(out, open(K / 'res2/person_f1.json', 'w'), indent=1)
for k, v in out.items(): print(k, v)
