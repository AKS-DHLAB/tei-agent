"""Agent case study: first pass on a KNoTE story, then one plain-language instruction to the agent; score before/after."""
import json, sys, time
from pathlib import Path
REPO = Path('/home/user/tei-agent')
sys.path.insert(0, str(REPO / 'scripts')); sys.path.insert(0, str(REPO))
import eval_gold as G  # noqa
from tei_agent.config import Settings  # noqa
from tei_agent.pipeline import Session  # noqa
from tei_agent import tools  # noqa

K = Path(__file__).parent
item_id, run = sys.argv[1], sys.argv[2]
INSTR = sys.argv[3]
out = K / 'res2' / 'case'; out.mkdir(parents=True, exist_ok=True)
xml_text = (K / 'data' / f'{item_id}.xml').read_text(encoding='utf-8')
gb = [x for x in G.gold_blocks(xml_text) if G.raw_of_block(x)]
raw = '\n\n'.join(G.raw_of_block(x) for x in gb)
gtext = G.text_of(gb); gold = G.spans(gb)
s = Session(raw, Settings.from_env())
s.set_project_rules(G.load_presets(['knote_conventions']))
s.analyze(); s.build_registry(); s.tag_all(); s.recommend_tags(); s.accept_tags(['rs', 'measure', 'time'])


def score():
    pb = [b['xml'] for b in s.blocks]; pt = G.text_of(pb)
    pred = G.align(G.spans(pb), pt, gtext)
    tags = [t for t in G.ENTITY if any(x[0] == t for x in gold + pred)]
    sc = G.score(gold, pred, tags)
    return {'kept': pt == gtext, 'entities': G.micro(sc, G.ENTITY)['exact_PRF'], 'persName': sc.get('persName', {}).get('exact_PRF'),
            'rs': sc.get('rs', {}).get('exact_PRF'), 'counts': {t: sc[t]['pred'] for t in ('persName', 'rs') if t in sc}}

before = score(); u0 = dict(s.llm.usage.as_dict())
t0 = time.time()
res = tools.chat(s, INSTR)
secs = round(time.time() - t0, 1)
after = score(); u1 = s.llm.usage.as_dict()
v = s.validate()
rep = {'id': item_id, 'run': run, 'instruction': INSTR, 'before': before, 'after': after, 'seconds': secs,
       'calls': u1.get('calls', 0) - u0.get('calls', 0), 'actions': [a.get('tool') for a in res.get('actions', [])],
       'reply': res.get('reply', '')[:1500], 'valid_after': v.get('valid'), 'project_rules': s.project_rules[-600:] if hasattr(s, 'project_rules') else None}
(out / f'{item_id}_r{run}.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps({k: rep[k] for k in ('id', 'run', 'before', 'after', 'seconds', 'calls', 'actions', 'valid_after')}, ensure_ascii=False))
