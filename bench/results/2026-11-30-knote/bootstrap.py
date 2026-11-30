"""Paired paragraph-level bootstrap of F1 differences, TEI Agent with project rules (3) minus baseline (1).
Spans are assigned to the gold paragraph in which they start; counts are summed over the available runs;
paragraphs are resampled with replacement (the same draw for both conditions). usage: bootstrap.py"""
import sys, json, random, re
from pathlib import Path
from lxml import etree
sys.path.insert(0, '/home/user/tei-agent/scripts'); sys.path.insert(0, '/home/user/tei-agent')
import eval_gold as G  # noqa
K = Path(__file__).parent
TEI = '{http://www.tei-c.org/ns/1.0}'
ENT = ['persName', 'placeName', 'orgName', 'rs', 'said', 'date', 'time', 'measure', 'foreign']
DEV = ['ko-knote-03', 'ko-knote-15', 'ko-knote-28', 'ko-knote-13', 'ko-knote-18']


def body_of(path):
    t = path.read_text(encoding='utf-8')
    m = re.search(r'<TEI[\s\S]*</TEI>', t); d = m.group(0) if m else t
    try:
        root = etree.fromstring(d.encode())
    except Exception:
        root = etree.fromstring(d.encode(), etree.XMLParser(recover=True))
    return root.find(f'.//{TEI}body')


def per_paragraph(i, path, merge):
    gx = (K / 'data' / f'{i}.xml').read_text(encoding='utf-8')
    gb = [x for x in G.gold_blocks(gx) if G.raw_of_block(x)]
    gt = G.text_of(gb)
    bounds, n = [], 0
    for x in gb:
        n += len(G.text_of([x])); bounds.append(n)
    assert n == len(gt), (i, n, len(gt))
    body = body_of(path); pb = [etree.tostring(body, encoding='unicode')]; pt = G.text_of(pb)
    m = (lambda s: 'PERSON' if s in ('persName', 'rs') else s) if merge else (lambda s: s)
    gs = [(m(a), s, e) for a, s, e, _ in G.spans(gb) if a in ENT and e > s]
    ps = [(m(a), s, e) for a, s, e, _ in G.align(G.spans(pb), pt, gt) if a in ENT and e > s]

    def para(s):
        for k, b in enumerate(bounds):
            if s < b:
                return k
        return len(bounds) - 1
    out = [[0, 0, 0] for _ in bounds]  # tp, gold, pred
    pset = {}
    for p in ps:
        pset.setdefault(p, 0); pset[p] += 1
    for g in gs:
        out[para(g[1])][1] += 1
        if pset.get(g, 0) > 0:
            pset[g] -= 1; out[para(g[1])][0] += 1
    for p in ps:
        out[para(p[1])][2] += 1
    return out


def f1(c):
    tp, g, p = c
    P = tp / p if p else 0; R = tp / g if g else 0
    return 2 * P * R / (P + R) if P + R else 0


def collect(ids, runs, merge):
    """returns list of paragraphs, each {cond: [tp,g,p]} summed over runs"""
    paras = []
    for i in ids:
        if i in ('ko-knote-24', 'ko-knote-08'):
            src = {'b': [K / f'res2/long/baseline_r1/{i}_raw.txt'], 'a': [K / f'res2/long/agent_preset_r1/{i}_pred.xml']}
        else:
            src = {'b': [K / f'res/baseline_r{r}/{i}_raw.txt' for r in runs], 'a': [K / f'res/agent_preset_r{r}/{i}_pred.xml' for r in runs]}
        per = {c: [per_paragraph(i, p, merge) for p in ps] for c, ps in src.items()}
        for k in range(len(per['b'][0])):
            paras.append({c: [sum(run[k][j] for run in per[c]) for j in range(3)] for c in per})
    return paras


def boot(paras, n=5000, seed=1):
    rnd = random.Random(seed)
    tot = lambda sel, c: [sum(p[c][j] for p in sel) for j in range(3)]
    obs = f1(tot(paras, 'a')) - f1(tot(paras, 'b'))
    ds = []
    for _ in range(n):
        sel = [paras[rnd.randrange(len(paras))] for _ in paras]
        ds.append(f1(tot(sel, 'a')) - f1(tot(sel, 'b')))
    ds.sort()
    return {'diff': round(obs, 3), 'ci95': [round(ds[int(0.025 * n)], 3), round(ds[int(0.975 * n) - 1], 3)],
            'share_le_0': round(sum(d <= 0 for d in ds) / n, 3), 'paragraphs': len(paras),
            'F1_agent': round(f1(tot(paras, 'a')), 3), 'F1_baseline': round(f1(tot(paras, 'b')), 3)}


out = {}
for name, ids in [('Water', ['ko-knote-22']), ('development', DEV), ('Salt', ['ko-knote-24']), ('Sorrows', ['ko-knote-08'])]:
    for merge in (False, True):
        out[f'{name}_{"person_merged" if merge else "entity"}'] = boot(collect(ids, (1, 2), merge))
json.dump(out, open(K / 'res2/bootstrap.json', 'w'), indent=1)
for k, v in out.items():
    print(k, v)
