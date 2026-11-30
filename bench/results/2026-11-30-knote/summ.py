import json
from pathlib import Path
from collections import defaultdict
K = Path(__file__).parent / 'res'
DEV = ['ko-knote-03', 'ko-knote-15', 'ko-knote-28', 'ko-knote-13', 'ko-knote-18']; HELD = ['ko-knote-22']
ENT = ['persName', 'placeName', 'orgName', 'rs', 'said', 'date', 'time', 'measure', 'foreign']


def micro(reps, ids, tags):
    tp = g = p = 0
    for r in reps:
        if r['id'] not in ids: continue
        for t in tags:
            s = r['scores'].get(t)
            if not s: continue
            P = s['exact_PRF'][0]; tp += round(P * s['pred']); g += s['gold']; p += s['pred']
    P = tp / p if p else 0; R = tp / g if g else 0
    return round(2 * P * R / (P + R), 2) if P + R else 0.0


def load(cond, run):
    d = K / f'{cond}_r{run}'
    return [json.load(open(f)) for f in sorted(d.glob('*_report.json'))]

out = {}
for cond in ['baseline', 'agent_neutral', 'agent_preset']:
    for run in (1, 2):
        reps = load(cond, run)
        row = {'n': len(reps), 'kept': sum(bool(r.get('text_identical')) for r in reps), 'valid': sum(bool(r.get('valid')) for r in reps)}
        if cond == 'baseline':
            row['wellformed'] = sum(bool(r.get('well_formed')) for r in reps)
            row['char_ops'] = [r.get('char_ops') for r in reps]
        else:
            bs = defaultdict(int)
            for r in reps:
                for k, v in r['block_status'].items(): bs[k] += v
            row['blocks'] = dict(bs)
            w = [r['who'] for r in reps if r.get('who') and r['who'].get('said_with_gold_who')]
            row['who'] = round(sum(x['speaker_name_match'] for x in w) / sum(x['said_with_gold_who'] for x in w), 2) if w else None
            row['cost'] = round(sum(r['usage'].get('est_cost_usd_peak') or 0 for r in reps), 3)
            row['secs'] = [r['seconds'] for r in reps]
        row['F1_dev'] = micro(reps, DEV, ENT); row['F1_held'] = micro(reps, HELD, ENT)
        for t in ['persName', 'rs', 'said', 'placeName', 'foreign', 'date']:
            row[t] = micro(reps, DEV + HELD, [t])
        out[f'{cond}_r{run}'] = row
print(json.dumps(out, indent=1, ensure_ascii=False))
