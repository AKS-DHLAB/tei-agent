"""Why are blocks re-requested? Runs TEI Agent with project rules (no step-6 acceptance, as in condition 3-) on the
given stories and records, for every block that fails the code-side check on the first answer, the problems the
check reported (source alteration vs attribute/well-formedness problems).  usage: rerequest_reasons.py ID[,ID...]"""
import sys, json, re
from pathlib import Path
from collections import Counter
sys.path.insert(0, '/home/user/tei-agent/scripts'); sys.path.insert(0, '/home/user/tei-agent')
import eval_gold as G  # noqa
from tei_agent.config import Settings  # noqa
from tei_agent.pipeline import Session  # noqa
K = Path(__file__).parent
LOG = []
orig = Session._accept


def logged(self, block, xml, mode):
    probs = orig(self, block, xml, mode)
    if probs:
        LOG.append({'block': block['i'], 'problems': [str(p)[:300] for p in probs]})
    return probs


Session._accept = logged
out = {}
for i in sys.argv[1].split(','):
    LOG.clear()
    xml_text = (K / 'data' / f'{i}.xml').read_text(encoding='utf-8')
    gb = [x for x in G.gold_blocks(xml_text) if G.raw_of_block(x)]
    raw = '\n\n'.join(G.raw_of_block(x) for x in gb)
    s = Session(raw, Settings.from_env())
    s.set_project_rules(G.load_presets(['knote_conventions']))
    s.analyze(); s.build_registry(); s.tag_all()
    status = Counter(b['status'] for b in s.blocks)
    kinds = Counter()
    for e in LOG:
        p = ' '.join(e['problems']).lower()
        kinds['source text changed' if ('text' in p and ('changed' in p or 'differ' in p or 'missing' in p or 'added' in p)) else
              'attribute not allowed' if 'attribute' in p else 'not well-formed' if ('well' in p or 'xml' in p or 'parse' in p) else 'other'] += 1
    out[i] = {'blocks': len(s.blocks), 'status': dict(status), 'first_answer_failures': len(LOG), 'kinds': dict(kinds), 'examples': LOG[:6]}
    print(i, out[i]['blocks'], dict(status), 'failures', len(LOG), dict(kinds), flush=True)
json.dump(out, open(K / 'res2/rerequest_reasons.json', 'w'), ensure_ascii=False, indent=1)
