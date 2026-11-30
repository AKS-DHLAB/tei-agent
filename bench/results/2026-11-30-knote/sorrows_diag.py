"""Per-element exact P/R/F1 on ko-knote-08 (Sorrows of the Weak): baseline, wrapper, TEI Agent (project rules)."""
import sys, re
from pathlib import Path
from collections import Counter
from lxml import etree
sys.path.insert(0, '/home/user/tei-agent/scripts'); sys.path.insert(0, '/home/user/tei-agent')
import eval_gold as G
K = Path(__file__).parent; TEI = '{http://www.tei-c.org/ns/1.0}'
ENT = ['persName', 'placeName', 'orgName', 'rs', 'said', 'date', 'time', 'measure', 'foreign']
def body(p):
    t = p.read_text(encoding='utf-8'); m = re.search(r'<TEI[\s\S]*</TEI>', t); d = m.group(0) if m else t
    return etree.fromstring(d.encode()).find(f'.//{TEI}body')
i = sys.argv[1] if len(sys.argv) > 1 else 'ko-knote-08'
gb = [x for x in G.gold_blocks((K / 'data' / f'{i}.xml').read_text()) if G.raw_of_block(x)]; gt = G.text_of(gb)
gs = Counter((n, s, e) for n, s, e, _ in G.spans(gb) if n in ENT and e > s)
for name, p in [('baseline', K / f'res2/long/baseline_r1/{i}_raw.txt'), ('wrapper', K / f'res2/wrapper/ko_long_r1_{i}_pred.xml'), ('agent', K / f'res2/long/agent_preset_r1/{i}_pred.xml')]:
    b = body(p); pb = [etree.tostring(b, encoding='unicode')]; pt = G.text_of(pb)
    ps = Counter((n, s, e) for n, s, e, _ in G.align(G.spans(pb), pt, gt) if n in ENT and e > s)
    row = []
    for t in ENT:
        g = sum(v for k, v in gs.items() if k[0] == t); pr = sum(v for k, v in ps.items() if k[0] == t)
        tp = sum(min(v, ps.get(k, 0)) for k, v in gs.items() if k[0] == t)
        if g or pr:
            P = tp / pr if pr else 0; R = tp / g if g else 0; F = 2 * P * R / (P + R) if P + R else 0
            row.append(f'{t}: g{g} p{pr} tp{tp} F{F:.2f}')
    print(name, ' | '.join(row))
