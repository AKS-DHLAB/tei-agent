"""Identifier consistency of person references (@ref) across a document.
Mentions = persName/rs elements with @ref, matched to gold mentions by exact span (persName and rs treated alike).
For every pair of matched mentions we ask whether gold and prediction agree on 'same person' vs 'different person'
(pairwise coreference precision / recall / F1 on the identifiers). Pairs are split by distance in the text:
near (< 2,500 characters apart, usually within one block) and far (> 5,000 apart, always in different blocks).
usage: ref_consistency.py"""
import sys, json, re
from pathlib import Path
from itertools import combinations
from lxml import etree
sys.path.insert(0, '/home/user/tei-agent/scripts'); sys.path.insert(0, '/home/user/tei-agent')
import eval_gold as G  # noqa
K = Path(__file__).parent
TEI = '{http://www.tei-c.org/ns/1.0}'
DEV = ['ko-knote-03', 'ko-knote-15', 'ko-knote-28', 'ko-knote-13', 'ko-knote-18']; HELD = ['ko-knote-22']; LONG = ['ko-knote-24', 'ko-knote-08']


def body_of(path):
    t = path.read_text(encoding='utf-8')
    m = re.search(r'<TEI[\s\S]*</TEI>', t); d = m.group(0) if m else t
    try:
        root = etree.fromstring(d.encode())
    except Exception:
        root = etree.fromstring(d.encode(), etree.XMLParser(recover=True))
    return root.find(f'.//{TEI}body')


def ref1(a):
    r = (a.get('ref') or '').split()
    return r[0].lstrip('#') if r else ''


def mentions(spans):
    return {(s, e): ref1(a) for n, s, e, a in spans if n in ('persName', 'rs') and e > s and ref1(a)}


def pairs_for(i, path):
    gx = (K / 'data' / f'{i}.xml').read_text(encoding='utf-8')
    gb = [x for x in G.gold_blocks(gx) if G.raw_of_block(x)]; gt = G.text_of(gb)
    body = body_of(path); pb = [etree.tostring(body, encoding='unicode')]; pt = G.text_of(pb)
    gm = mentions(G.spans(gb)); pm = mentions(G.align(G.spans(pb), pt, gt))
    matched = sorted((s, gm[s], pm[s]) for s in gm if s in pm)
    c = {k: [0, 0, 0] for k in ('all', 'near', 'far')}  # both_same, gold_same, pred_same
    for (s1, g1, p1), (s2, g2, p2) in combinations(matched, 2):
        d = abs(s2[0] - s1[0]); keys = ['all'] + (['near'] if d < 2500 else ['far'] if d > 5000 else [])
        gs, ps = g1 == g2, p1 == p2
        for k in keys:
            c[k][0] += gs and ps; c[k][1] += gs; c[k][2] += ps
    return c, len(gm), len(matched)


def prf(v):
    b, g, p = v
    P = b / p if p else 0; R = b / g if g else 0
    return [round(P, 3), round(R, 3), round(2 * P * R / (P + R), 3) if P + R else 0.0]


SRC = {
    'baseline': lambda i, r: K / (f'res2/long/baseline_r1/{i}_raw.txt' if i in LONG else f'res/baseline_r{r}/{i}_raw.txt'),
    'agent_project_rules': lambda i, r: K / (f'res2/long/agent_preset_r1/{i}_pred.xml' if i in LONG else f'res/agent_preset_r{r}/{i}_pred.xml'),
    'wrapper': lambda i, r: K / f"res2/wrapper/{'ko_long_r1' if i in LONG else f'ko_short_r{r}'}_{i}_pred.xml",
}
out = {}
for cond, f in SRC.items():
    for grp, ids, runs in [('short (6 stories)', DEV + HELD, (1, 2)), ('long (2 stories)', LONG, (1,))]:
        tot = {k: [0, 0, 0] for k in ('all', 'near', 'far')}; ng = nm = 0
        for i in ids:
            for r in runs:
                p = f(i, r)
                if not p.exists():
                    continue
                c, g, m = pairs_for(i, p); ng += g; nm += m
                for k in tot:
                    tot[k] = [x + y for x, y in zip(tot[k], c[k])]
        out[f'{cond} | {grp}'] = {'gold_mentions': ng, 'matched_with_ref': nm, **{k: prf(v) for k, v in tot.items()},
                                  'gold_same_pairs': {k: v[1] for k, v in tot.items()}}
json.dump(out, open(K / 'res2/ref_consistency.json', 'w'), indent=1, ensure_ascii=False)
for k, v in out.items():
    print(k, v)
