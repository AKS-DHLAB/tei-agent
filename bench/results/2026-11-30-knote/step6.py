"""Effect of the step-6 recommendations: TEI Agent with project rules, with (agent_preset) and without
(agent_preset_noaccept) automatic acceptance of rs/measure/time recommendations. Exact entity F1, person-reference F1
(persName and rs merged), rs predictions and kept/valid per run.  usage: step6.py"""
import sys, json, re
from pathlib import Path
sys.path.insert(0, '/home/user/tei-agent/scripts'); sys.path.insert(0, '/home/user/tei-agent')
import eval_gold as G  # noqa
from collections import defaultdict, Counter  # noqa
from lxml import etree  # noqa
K = Path(__file__).parent
exec(open(K / 'v9stats.py').read().split('out = {}')[0].split('import eval_gold as G  # noqa')[1])
out = {}
for cond in ('agent_preset', 'agent_preset_noaccept'):
    for r in (1, 2):
        for grp, ids in (('dev', DEV), ('Water', HELD)):
            a = [0] * 6; rs = 0; kept = valid = 0
            for i in ids:
                gb = gold(i); gt = G.text_of(gb)
                body, _ = body_of(K / f'res/{cond}_r{r}/{i}_pred.xml'); pb = [etree.tostring(body, encoding='unicode')]; pt = G.text_of(pb)
                sp = G.align(G.spans(pb), pt, gt)
                gs = [(n, s, e) for n, s, e, _ in G.spans(gb) if n in ENT and e > s]; ps = [(n, s, e) for n, s, e, _ in sp if n in ENT and e > s]
                m = lambda L: [('P', s, e) for n, s, e in L if n in ('persName', 'rs')]
                a[0] += pair(gs, list(ps), False); a[1] += len(gs); a[2] += len(ps)
                a[3] += pair(m(gs), m(ps), False); a[4] += len(m(gs)); a[5] += len(m(ps))
                rs += sum(1 for x in ps if x[0] == 'rs')
                rep = json.load(open(K / f'res/{cond}_r{r}/{i}_report.json')); kept += bool(rep.get('text_identical')); valid += bool(rep.get('valid'))
            out[f'{cond}_r{r}_{grp}'] = {'entity_F1': round(f1(a[0], a[1], a[2]), 3), 'person_F1': round(f1(a[3], a[4], a[5]), 3),
                                         'rs_pred': rs, 'kept': kept, 'valid': valid, 'n': len(ids)}
json.dump(out, open(K / 'res2/step6.json', 'w'), indent=1)
for k, v in out.items(): print(k, v)
