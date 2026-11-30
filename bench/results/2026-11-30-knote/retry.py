"""Baseline + post-hoc check + one whole-document retry.
Reuses each existing baseline output as the first attempt; if the source text changed or the file is invalid,
sends the problems back and asks once for the corrected complete document. usage: retry.py OUT_DIR"""
import json, re, sys, time, difflib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
REPO = Path('/home/user/tei-agent'); K = Path(__file__).parent
sys.path.insert(0, str(REPO / 'scripts')); sys.path.insert(0, str(REPO))
import eval_gold as G  # noqa
from tei_agent.schema import validate_document  # noqa
from lxml import etree
from openai import OpenAI

src = open(K / 'baseline_gen.py').read()
exec(src[src.index('preset = '):src.index('client = ')].replace('exid', 'EXID'), globals())  # cut(), system_for()
client = OpenAI(base_url='https://api.deepseek.com', api_key='proxy-injected', timeout=3000)
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)

JOBS = []  # (label, item, data_dir, exemplar, first-attempt raw file)
km = {i['id']: i for i in json.load(open(K / 'manifest.json'))['items']}
for r in (1, 2):
    for iid in km:
        JOBS.append((f'ko_short_r{r}', km[iid], K / 'data', 'knote-dongbaek', K / f'res/baseline_r{r}/{iid}_raw.txt'))
for it in json.load(open(K / 'manifest_long.json'))['items']:
    JOBS.append(('ko_long_r1', it, K / 'data', 'knote-dongbaek', K / f'res2/long/baseline_r1/{it["id"]}_raw.txt'))
oth = {i['id']: i for i in json.load(open(K / 'manifest_other.json'))['items']}
for r in (1, 2):
    JOBS.append((f'en_r{r}', oth['en-eltec-tupper'], REPO / 'bench/data', 'eltec-eng-trollope', K / f'res2/en/baseline_r{r}/en-eltec-tupper_raw.txt'))
    JOBS.append((f'de_r{r}', oth['de-drama-kleist'], REPO / 'bench/data', 'gerdracor-emilia', K / f'res2/de/baseline_r{r}/de-drama-kleist_raw.txt'))


def gold_of(item, data):
    xml_text = (Path(data) / f"{item['id']}.xml").read_text(encoding='utf-8')
    blocks = G.gold_blocks(xml_text, item.get('container', ''))
    limit = item.get('max_chars') or 10 ** 9
    gb, raws, n = [], [], 0
    for x in blocks:
        r = G.raw_of_block(x)
        if not r:
            continue
        gb.append(x); raws.append(r); n += len(r)
        if n >= limit:
            break
    return gb, '\n\n'.join(raws)


def assess(txt, gb):
    m = re.search(r'<TEI[\s\S]*</TEI>', txt or '')
    doc = m.group(0) if m else (txt or '')
    rep = {}
    try:
        root = etree.fromstring(doc.encode('utf-8')); rep['well_formed'] = True
    except (etree.XMLSyntaxError, ValueError) as e:
        rep['well_formed'] = False; root = None; rep['parse_error'] = str(e)[:200]
    v = validate_document(doc) if rep['well_formed'] else {'valid': False, 'errors': [{'message': rep.get('parse_error', 'not well-formed')}]}
    rep['valid'] = bool(v.get('valid')); rep['errors'] = [e.get('message', '') for e in v.get('errors', [])[:20]]
    body = root.find('.//{http://www.tei-c.org/ns/1.0}body') if root is not None else None
    bp = [etree.tostring(body, encoding='unicode')] if body is not None else []
    gt = G.text_of(gb); pt = G.text_of(bp) if bp else ''
    rep['text_identical'] = pt == gt
    diffs = []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, pt, gt, autojunk=False).get_opcodes():
        if op != 'equal':
            diffs.append(f"your text '{pt[max(0, a1 - 12):a2 + 12]}' should read '{gt[max(0, b1 - 12):b2 + 12]}' (whitespace ignored)")
    rep['diffs'] = diffs[:20]
    gold = G.spans(gb); pred = G.align(G.spans(bp), pt, gt) if bp else []
    tags = [t for t in G.ENTITY + G.STRUCTURE if any(x[0] == t for x in gold + pred)]
    sc = G.score(gold, pred, tags)
    rep['ent_f1'] = G.micro(sc, G.ENTITY)['exact_PRF'][2]; rep['str_f1'] = G.micro(sc, G.STRUCTURE)['exact_PRF'][2]
    return rep


def one(job):
    label, item, data, exid, rawf = job
    global EXID
    gb, raw = gold_of(item, data)
    first = rawf.read_text(encoding='utf-8')
    a = assess(first, gb)
    res = {'label': label, 'id': item['id'], 'first': {k: a[k] for k in ('well_formed', 'valid', 'text_identical', 'ent_f1', 'str_f1')}}
    if a['valid'] and a['text_identical']:
        res['retried'] = False; res['final'] = res['first']; return res
    EXID = exid
    ex_local = json.load(open(REPO / f'tei_agent/data/exemplars/{exid}.json'))
    globals()['ex'] = ex_local
    problems = (['The source text was changed:'] + a['diffs'] if not a['text_identical'] else []) + \
               (['The document is not valid against tei_all 4.12.0:'] + a['errors'] if not a['valid'] else [])
    msgs = [{'role': 'system', 'content': system_for(item)}, {'role': 'user', 'content': raw},
            {'role': 'assistant', 'content': first},
            {'role': 'user', 'content': 'Your document has these problems:\n- ' + '\n- '.join(problems) +
             '\nReturn the corrected complete TEI document. Do not change any character of the source text.'}]
    t0 = time.time()
    try:
        r = client.chat.completions.create(model='deepseek-flash', temperature=0.1, max_tokens=300000,
                                           extra_body={'thinking': {'type': 'disabled'}}, messages=msgs)
        txt = r.choices[0].message.content or ''; usage = r.usage.model_dump() if r.usage else {}
    except Exception as e:
        txt = ''; usage = {'error': str(e)[:200]}
    b = assess(txt, gb)
    (out / f"{label}_{item['id']}_retry.txt").write_text(txt, encoding='utf-8')
    res.update(retried=True, seconds=round(time.time() - t0, 1), usage=usage, problems=problems[:8],
               final={k: b[k] for k in ('well_formed', 'valid', 'text_identical', 'ent_f1', 'str_f1')}, final_errors=b['errors'][:5], final_diffs=b['diffs'][:5])
    return res


with ThreadPoolExecutor(1) as pool:
    results = list(pool.map(one, JOBS))
json.dump(results, open(out / 'retry_summary.json', 'w'), ensure_ascii=False, indent=1)
for r in results:
    print(r['label'], r['id'], 'first', r['first']['text_identical'], r['first']['valid'], '-> retried' if r['retried'] else '', 'final', r['final']['text_identical'], r['final']['valid'], r['final']['ent_f1'], r['final']['str_f1'], (r.get('usage') or {}).get('completion_tokens'))
