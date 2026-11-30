"""Speaker agreement (Table 3) for all conditions with the same eval_gold.who_accuracy.
Baseline: registry read from the baseline's own teiHeader (listPerson); TEI Agent: value stored in each run report.
usage: speaker_agreement.py"""
import sys, json, re
from pathlib import Path
from lxml import etree
sys.path.insert(0, '/home/user/tei-agent/scripts'); sys.path.insert(0, '/home/user/tei-agent')
import eval_gold as G  # noqa
from tei_agent.config import Settings  # noqa
from tei_agent.pipeline import Session  # noqa
K = Path(__file__).parent; S = Settings.from_env()
IDS = ['ko-knote-03', 'ko-knote-15', 'ko-knote-28', 'ko-knote-13', 'ko-knote-18', 'ko-knote-22']


def who_for(cond, run):
    ok = tot = 0
    for i in IDS:
        if cond != 'baseline':
            w = json.load(open(K / f'res/{cond}_r{run}/{i}_report.json'))['who']; ok += w['match']; tot += w['compared']; continue
        gx = (K / 'data' / f'{i}.xml').read_text(encoding='utf-8'); gb = [x for x in G.gold_blocks(gx) if G.raw_of_block(x)]; gt = G.text_of(gb)
        greg = Session.from_tei(gx, S).registry
        doc = re.search(r'<TEI[\s\S]*</TEI>', (K / f'res/baseline_r{run}/{i}_raw.txt').read_text(encoding='utf-8')).group(0)
        try:
            preg = Session.from_tei(doc, S).registry
        except Exception:
            preg = {}
        body = etree.fromstring(doc.encode()).find('.//{http://www.tei-c.org/ns/1.0}body'); pb = [etree.tostring(body, encoding='unicode')]
        pt = G.text_of(pb); pred = G.align(G.spans(pb), pt, gt)
        w = G.who_accuracy(G.spans(gb), pred, greg, preg); ok += w['match']; tot += w['compared']
    return {'match': ok, 'compared': tot, 'agreement': round(ok / tot, 3) if tot else None}


out = {f'{c}_r{r}': who_for(c, r) for c in ('baseline', 'agent_neutral', 'agent_preset') for r in (1, 2)}
json.dump(out, open(K / 'res2/speaker_agreement.json', 'w'), indent=1)
for k, v in out.items(): print(k, v)
