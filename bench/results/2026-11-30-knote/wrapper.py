"""Lightweight wrapper baseline (ablation): the prompt-only baseline's instructions and single exemplar, applied to
blocks of about 2,500 characters; after each answer a source-text diff check and, on failure, one re-request with the
exact difference; a block that still fails keeps unmarked text and is flagged. No registry, no rule layers, no
allow-lists, no recommendations. The header is built by code (as in TEI Agent) so that validity concerns the body.
Records first-attempt fidelity per block, which separates the effect of the smaller unit from that of the check.
usage: wrapper.py OUT_DIR"""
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
exec(src[src.index('preset = '):src.index('client = ')], globals())  # cut(), system_for() using global `ex`
client = OpenAI(base_url='https://api.deepseek.com', api_key='proxy-injected', timeout=1200)
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
TEI = 'http://www.tei-c.org/ns/1.0'
CHUNK = 2500


def block_system(item, exid):
    global ex
    ex = json.load(open(REPO / f'tei_agent/data/exemplars/{exid}.json'))
    s = system_for(item)
    s = s.replace("Encode the plain text the user sends as ONE complete TEI P5 document that is valid against tei_all.",
                  "The user sends one part of a longer text. Encode it as TEI body content that is valid against tei_all.")
    s = s.replace("- Output only the XML document, starting with <TEI xmlns=\"http://www.tei-c.org/ns/1.0\"> and ending with </TEI>. No commentary, no code fences.",
                  "- Output only the XML that goes inside <body> (a sequence of elements such as div, head, p, sp, lg). No teiHeader, no commentary, no code fences.")
    s = s.replace("- Include a teiHeader (fileDesc with titleStmt, publicationStmt, sourceDesc; list the persons in profileDesc/particDesc/listPerson).\n", "")
    s = s.replace("persName with @ref to the listPerson xml:id", "persName with @ref to an identifier for the person")
    assert 'ONE complete' not in s and 'teiHeader (fileDesc' not in s
    return s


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
    return gb, raws


def chunks_of(gb, raws):
    groups, cur, n = [], [], 0
    for x, r in zip(gb, raws):
        if cur and n + len(r) > CHUNK:
            groups.append(cur); cur, n = [], 0
        cur.append((x, r)); n += len(r)
    if cur:
        groups.append(cur)
    return groups


def frag_check(txt, gold_blocks):
    txt = re.sub(r'^```[a-z]*\s*|\s*```$', '', (txt or '').strip())
    try:
        body = etree.fromstring(f'<body xmlns="{TEI}">{txt}</body>'.encode('utf-8'))
    except etree.XMLSyntaxError as e:
        return None, False, [f'not well-formed XML: {str(e)[:150]}']
    while len(body) == 1 and etree.QName(body[0]).localname in ('TEI', 'text', 'body') and not (body.text or '').strip() \
            and not (body[0].tail or '').strip():
        inner = body[0]; body = etree.Element(f'{{{TEI}}}body'); body.text = inner.text
        for c in list(inner):
            body.append(c)
    pt = G.text_of([etree.tostring(body, encoding='unicode')]); gt = G.text_of(gold_blocks)
    if pt == gt:
        return body, True, []
    diffs = [f"your text '{pt[max(0, a1 - 12):a2 + 12]}' should read '{gt[max(0, b1 - 12):b2 + 12]}' (whitespace ignored)"
             for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, pt, gt, autojunk=False).get_opcodes() if op != 'equal']
    return body, False, ['The source text was changed:'] + diffs[:10]


def call(msgs):
    r = client.chat.completions.create(model='deepseek-flash', temperature=0.1, max_tokens=16000,
                                       extra_body={'thinking': {'type': 'disabled'}}, messages=msgs)
    return r.choices[0].message.content or '', (r.usage.model_dump() if r.usage else {})


def one_chunk(args):
    system, group = args
    raw = '\n\n'.join(r for _, r in group); gold_blocks = [x for x, _ in group]
    rec = {'chars': len(raw), 'usage': []}
    try:
        txt, u = call([{'role': 'system', 'content': system}, {'role': 'user', 'content': raw}]); rec['usage'].append(u)
    except Exception as e:
        txt = ''; rec['error'] = str(e)[:200]
    body, ok, probs = frag_check(txt, gold_blocks)
    rec['first_ok'] = ok; rec['first_problems'] = probs[:4]
    if not ok:
        try:
            txt2, u = call([{'role': 'system', 'content': system}, {'role': 'user', 'content': raw}, {'role': 'assistant', 'content': txt},
                            {'role': 'user', 'content': 'Your answer has these problems:\n- ' + '\n- '.join(probs) +
                             '\nReturn the corrected XML. Do not change any character of the source text.'}]); rec['usage'].append(u)
        except Exception as e:
            txt2 = ''; rec['error2'] = str(e)[:200]
        body, ok, probs = frag_check(txt2, gold_blocks)
    rec['status'] = 'tagged' if rec['first_ok'] else ('repaired' if ok else 'fallback')
    if ok:
        lead = (body.text or '').replace('&', '&amp;').replace('<', '&lt;')
        rec['xml'] = lead + ''.join(etree.tostring(c, encoding='unicode') for c in body)
    else:
        rec['xml'] = ''.join('<p>' + r.replace('&', '&amp;').replace('<', '&lt;') + '</p>' for _, r in group)
    return rec


HEADER = ('<teiHeader><fileDesc><titleStmt><title>wrapper run</title></titleStmt><publicationStmt><p>Unpublished test output.</p>'
          '</publicationStmt><sourceDesc><p>Gold-standard plain text.</p></sourceDesc></fileDesc></teiHeader>')


def run_job(job):
    label, item, data, exid = job
    gb, raws = gold_of(item, data)
    system = SYSTEMS[(item['id'], exid)]
    groups = chunks_of(gb, raws)
    t0 = time.time()
    with ThreadPoolExecutor(4) as pool:
        recs = list(pool.map(one_chunk, [(system, g) for g in groups]))
    secs = round(time.time() - t0, 1)
    body_xml = ''.join(r['xml'] for r in recs)
    doc = f'<TEI xmlns="{TEI}">{HEADER}<text><body>{body_xml}</body></text></TEI>'
    rep = {'label': label, 'id': item['id'], 'chunks': len(recs), 'seconds': secs,
           'status': {s: sum(r['status'] == s for r in recs) for s in ('tagged', 'repaired', 'fallback')},
           'first_attempt_changed_text': sum(not r['first_ok'] for r in recs), 'first_problems': [r['first_problems'] for r in recs if not r['first_ok']][:6]}
    try:
        root = etree.fromstring(doc.encode('utf-8')); rep['well_formed'] = True
        v = validate_document(doc); rep['valid'] = bool(v.get('valid')); rep['errors'] = [e.get('message', '') for e in v.get('errors', [])[:6]]
    except etree.XMLSyntaxError as e:
        root = None; rep['well_formed'] = False; rep['valid'] = False; rep['errors'] = [str(e)[:200]]
    gt = G.text_of(gb)
    if root is not None:
        bp = [etree.tostring(root.find(f'.//{{{TEI}}}body'), encoding='unicode')]; pt = G.text_of(bp)
        rep['text_identical'] = pt == gt
        gold = G.spans(gb); pred = G.align(G.spans(bp), pt, gt)
        tags = [t for t in G.ENTITY + G.STRUCTURE if any(x[0] == t for x in gold + pred)]
        sc = G.score(gold, pred, tags)
        rep['ent_f1'] = G.micro(sc, G.ENTITY)['exact_PRF'][2]; rep['str_f1'] = G.micro(sc, G.STRUCTURE)['exact_PRF'][2]
    u = [x for r in recs for x in r['usage']]
    rep['usage'] = {'prompt': sum(x.get('prompt_tokens', 0) for x in u), 'completion': sum(x.get('completion_tokens', 0) for x in u),
                    'cached': sum(x.get('prompt_cache_hit_tokens', 0) or 0 for x in u), 'calls': len(u)}
    (out / f"{label}_{item['id']}_pred.xml").write_text(doc, encoding='utf-8')
    (out / f"{label}_{item['id']}_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(label, item['id'], 'chunks', rep['chunks'], 'first-changed', rep['first_attempt_changed_text'], rep['status'],
          'kept', rep.get('text_identical'), 'valid', rep['valid'], 'ent', rep.get('ent_f1'), 'str', rep.get('str_f1'), secs, flush=True)
    return rep


JOBS = []
km = json.load(open(K / 'manifest.json'))['items']
for r in (1, 2):
    JOBS += [(f'ko_short_r{r}', it, K / 'data', 'knote-dongbaek') for it in km]
JOBS += [('ko_long_r1', it, K / 'data', 'knote-dongbaek') for it in json.load(open(K / 'manifest_long.json'))['items']]
oth = {i['id']: i for i in json.load(open(K / 'manifest_other.json'))['items']}
for r in (1, 2):
    JOBS += [(f'en_r{r}', oth['en-eltec-tupper'], REPO / 'bench/data', 'eltec-eng-trollope'),
             (f'de_r{r}', oth['de-drama-kleist'], REPO / 'bench/data', 'gerdracor-emilia')]
SYSTEMS = {}
for _, it, _, exid in JOBS:
    if (it['id'], exid) not in SYSTEMS:
        SYSTEMS[(it['id'], exid)] = block_system(it, exid)
(out / 'system_prompt_example.txt').write_text(SYSTEMS[(km[0]['id'], 'knote-dongbaek')], encoding='utf-8')
only = set(sys.argv[2].split(',')) if len(sys.argv) > 2 else None
if only:
    JOBS = [j for j in JOBS if j[0] in only or j[1]['id'] in only]
with ThreadPoolExecutor(3) as pool:
    reps = list(pool.map(run_job, JOBS))
json.dump(reps, open(out / 'summary.json', 'w'), ensure_ascii=False, indent=1)
