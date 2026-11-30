"""Extra statistics from existing runs: lenient (overlap) entity F1, 3-decimal exact F1, editorial content added,
seconds per story, speaker mismatches. usage: v9stats.py"""
import json, re, sys
from pathlib import Path
from collections import Counter, defaultdict
from lxml import etree
REPO = Path('/home/user/tei-agent'); K = Path(__file__).parent
sys.path.insert(0, str(REPO / 'scripts')); sys.path.insert(0, str(REPO))
import eval_gold as G  # noqa
TEI = '{http://www.tei-c.org/ns/1.0}'
ENT = ['persName', 'placeName', 'orgName', 'rs', 'said', 'date', 'time', 'measure', 'foreign']
EDIT = ['note', 'supplied', 'reg', 'corr', 'ex', 'expan', 'gloss', 'rt']
DEV = ['ko-knote-03', 'ko-knote-15', 'ko-knote-28', 'ko-knote-13', 'ko-knote-18']; HELD = ['ko-knote-22']; LONG = ['ko-knote-24', 'ko-knote-08']


def body_of(path):
    t = path.read_text(encoding='utf-8')
    m = re.search(r'<TEI[\s\S]*</TEI>', t); d = m.group(0) if m else t
    try:
        root = etree.fromstring(d.encode())
    except Exception:
        root = etree.fromstring(d.encode(), etree.XMLParser(recover=True))
    return root.find(f'.//{TEI}body'), root


def gold(i):
    gx = (K / 'data' / f'{i}.xml').read_text(encoding='utf-8')
    gb = [x for x in G.gold_blocks(gx) if G.raw_of_block(x)]
    return gb


def pair(gs, ps, lenient):
    """greedy one-to-one matching per element name; returns tp"""
    tp = 0
    by = defaultdict(list)
    for p in ps:
        by[p[0]].append(p)
    for g in gs:
        cand = by[g[0]]
        hit = None
        for p in cand:
            if (p[1] == g[1] and p[2] == g[2]) if not lenient else (p[1] < g[2] and g[1] < p[2]):
                hit = p; break
        if hit:
            cand.remove(hit); tp += 1
    return tp


def f1(tp, ng, np_):
    P = tp / np_ if np_ else 0; R = tp / ng if ng else 0
    return 2 * P * R / (P + R) if P + R else 0


def run_dir(cond, r):
    if cond == 'baseline':
        return K / f'res/baseline_r{r}', '_raw.txt'
    return K / f'res/{cond}_r{r}', '_pred.xml'


out = {}
for cond in ['baseline', 'agent_neutral', 'agent_preset']:
    for r in (1, 2):
        d, suf = run_dir(cond, r)
        acc = {'dev': [0, 0, 0, 0], 'held': [0, 0, 0, 0]}; edit = Counter(); secs = []
        for i in DEV + HELD:
            gb = gold(i); gt = G.text_of(gb)
            body, root = body_of(d / f'{i}{suf}')
            pb = [etree.tostring(body, encoding='unicode')]; pt = G.text_of(pb)
            gs = [(n, s, e) for n, s, e, _ in G.spans(gb) if n in ENT and e > s]
            ps = [(n, s, e) for n, s, e, _ in G.align(G.spans(pb), pt, gt) if n in ENT and e > s]
            k = 'held' if i in HELD else 'dev'
            a = acc[k]; a[0] += pair(gs, list(ps), False); a[1] += pair(gs, list(ps), True); a[2] += len(gs); a[3] += len(ps)
            for el in body.iter():
                if isinstance(el.tag, str) and el.tag.replace(TEI, '') in EDIT:
                    edit[el.tag.replace(TEI, '')] += 1
                    edit['chars'] += len(''.join(el.itertext()))
            rep = json.load(open(d / f'{i}_report.json'))
            if i in DEV + HELD:
                secs.append(rep.get('seconds'))
        out[f'{cond}_r{r}'] = {k: {'exact': round(f1(v[0], v[2], v[3]), 3), 'lenient': round(f1(v[1], v[2], v[3]), 3)} for k, v in acc.items()}
        out[f'{cond}_r{r}']['edit'] = dict(edit); out[f'{cond}_r{r}']['sec_mean'] = round(sum(secs) / len(secs), 1)
# long
for cond, suf in [('baseline', '_raw.txt'), ('agent_preset', '_pred.xml')]:
    for i in LONG:
        d = K / f'res2/long/{cond}_r1'
        gb = gold(i); gt = G.text_of(gb)
        body, _ = body_of(d / f'{i}{suf}'); pb = [etree.tostring(body, encoding='unicode')]; pt = G.text_of(pb)
        gs = [(n, s, e) for n, s, e, _ in G.spans(gb) if n in ENT and e > s]
        ps = [(n, s, e) for n, s, e, _ in G.align(G.spans(pb), pt, gt) if n in ENT and e > s]
        rep = json.load(open(d / f'{i}_report.json'))
        edit = sum(1 for el in body.iter() if isinstance(el.tag, str) and el.tag.replace(TEI, '') in EDIT)
        out[f'long_{cond}_{i}'] = {'exact': round(f1(pair(gs, list(ps), False), len(gs), len(ps)), 3),
                                   'lenient': round(f1(pair(gs, list(ps), True), len(gs), len(ps)), 3), 'edit_elements': edit, 'sec': rep.get('seconds')}
# speaker: who per condition
for cond in ['agent_neutral', 'agent_preset', 'baseline']:
    for r in (1, 2):
        c = m = 0
        for i in DEV + HELD:
            w = json.load(open(K / f'res/{cond}_r{r}/{i}_report.json')).get('who') or {}
            c += w.get('compared') or 0; m += w.get('match') or 0
        out[f'who_{cond}_r{r}'] = {'compared': c, 'match': m}
json.dump(out, open(K / 'res2/v9stats.json', 'w'), ensure_ascii=False, indent=1)
for k, v in out.items():
    print(k, v)
