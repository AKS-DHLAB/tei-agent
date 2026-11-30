"""Classify gold/prediction disagreements for the KNoTE runs (entity elements only)."""
import json, re, sys
from pathlib import Path
from collections import Counter, defaultdict
REPO = Path('/home/user/tei-agent')
sys.path.insert(0, str(REPO / 'scripts')); sys.path.insert(0, str(REPO))
import eval_gold as G  # noqa
from lxml import etree

K = Path(__file__).parent
ENT = ['persName', 'placeName', 'orgName', 'rs', 'said', 'date', 'time', 'measure', 'foreign']
PRON = re.compile(r'^(나|내|난|날|저|제|우리)$')
HON = re.compile(r'(군|씨|님|양|선생|영감)$')


def pred_blocks(xml):
    root = etree.fromstring(xml.encode('utf-8'))
    body = root.find('.//{http://www.tei-c.org/ns/1.0}body')
    return [etree.tostring(body, encoding='unicode')]


def classify(item_id, run_dir):
    gx = (K / 'data' / f'{item_id}.xml').read_text(encoding='utf-8')
    gb = [x for x in G.gold_blocks(gx) if G.raw_of_block(x)]
    gtext = G.text_of(gb)
    pb = pred_blocks((run_dir / f'{item_id}_pred.xml').read_text(encoding='utf-8'))
    ptext = G.text_of(pb)
    gold = [(n, s, e) for n, s, e, _ in G.spans(gb) if n in ENT and e > s]
    pred = [(n, s, e) for n, s, e, _ in G.align(G.spans(pb), ptext, gtext) if n in ENT and e > s]
    c = Counter(); conv = Counter()
    pset = set(pred); gset = set(gold)
    used_p = set()
    for g in gold:
        n, s, e = g
        surf = gtext[s:e]
        if g in pset:
            c['agree'] += 1; used_p.add(g); continue
        same_span = [p for p in pred if p[1] == s and p[2] == e]
        over = [p for p in pred if p[1] < e and s < p[2]]
        if same_span:
            c['same span, other element'] += 1; used_p.add(same_span[0])
            if n == 'persName' and same_span[0][0] == 'rs' and PRON.match(surf):
                conv['narrator/pronoun as persName in gold'] += 1
        elif any(p[0] == n for p in over):
            p = next(p for p in over if p[0] == n); used_p.add(p)
            c['same element, other boundary'] += 1
            ps = gtext[p[1]:p[2]] if p[2] <= len(gtext) else ''
            if HON.search(surf) and not HON.search(ps) or HON.search(ps) and not HON.search(surf):
                conv['honorific suffix inside/outside name'] += 1
        elif over:
            c['other element and boundary'] += 1; used_p.add(over[0])
        else:
            c['missed (no overlapping prediction)'] += 1
            if n == 'persName' and PRON.match(surf):
                conv['narrator/pronoun as persName in gold'] += 1
    for p in pred:
        if p in used_p or p in gset:
            continue
        if not any(g[1] < p[2] and p[1] < g[2] for g in gold):
            c['extra (no overlapping gold)'] += 1
            if p[0] == 'placeName':
                conv['placeName not in gold'] += 1
    return c, conv


if __name__ == '__main__':
    run_dir = Path(sys.argv[1])
    groups = {'held-out (Water)': ['ko-knote-22'], 'development (5)': ['ko-knote-03', 'ko-knote-15', 'ko-knote-28', 'ko-knote-13', 'ko-knote-18']}
    out = {}
    for g, ids in groups.items():
        C, V = Counter(), Counter()
        for i in ids:
            c, v = classify(i, run_dir); C.update(c); V.update(v)
        out[g] = {'types': dict(C), 'known_conventions': dict(V)}
    print(json.dumps(out, ensure_ascii=False, indent=1))
