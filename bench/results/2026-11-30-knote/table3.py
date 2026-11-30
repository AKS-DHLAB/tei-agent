import sys, json
from pathlib import Path
from collections import Counter
sys.argv = [sys.argv[0]] + sys.argv[1:]
exec(open(Path(__file__).parent / 'analyse.py').read().split("if __name__")[0])
run = Path(sys.argv[1])
PERSON = {'persName', 'rs'}
groups = {'held-out': ['ko-knote-22'], 'dev': ['ko-knote-03', 'ko-knote-15', 'ko-knote-28', 'ko-knote-13', 'ko-knote-18']}
res = {}
for grp, ids in groups.items():
    c = Counter()
    for i in ids:
        gx = (K / 'data' / f'{i}.xml').read_text(encoding='utf-8'); gb = [x for x in G.gold_blocks(gx) if G.raw_of_block(x)]; gt = G.text_of(gb)
        pb = pred_blocks((run / f'{i}_pred.xml').read_text(encoding='utf-8')); pt = G.text_of(pb)
        gold = [(n, s, e) for n, s, e, _ in G.spans(gb) if n in ENT and e > s]
        pred = [(n, s, e) for n, s, e, _ in G.align(G.spans(pb), pt, gt) if n in ENT and e > s]
        ps, used = set(pred), set()
        for g in gold:
            if g in ps:
                c['agree'] += 1; used.add(g); continue
            ss = [p for p in pred if p[1] == g[1] and p[2] == g[2]]
            ov = [p for p in pred if p[1] < g[2] and g[1] < p[2]]
            if ss:
                used.add(ss[0])
                c['label_person' if {g[0], ss[0][0]} <= PERSON else 'label_other'] += 1
            elif any(p[0] == g[0] for p in ov):
                used.add(next(p for p in ov if p[0] == g[0])); c['boundary'] += 1
            elif ov:
                used.add(ov[0]); c['both'] += 1
            else:
                c['missed_rs' if g[0] == 'rs' else 'missed_other'] += 1
        for p in pred:
            if p in used or any(g[1] < p[2] and p[1] < g[2] for g in gold):
                continue
            c['extra_rec' if p[0] in ('measure', 'time', 'date') else 'extra_other'] += 1
    res[grp] = dict(c)
print(json.dumps(res, indent=1))
