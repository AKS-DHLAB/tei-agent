"""Prompt-only baseline: one call per story, detailed instructions + KNoTE conventions + one KNoTE exemplar,
same model and temperature as TEI Agent, no code-side checks or repair. Scored with scripts/eval_gold.py."""
import json, re, sys, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
REPO = Path('/home/user/tei-agent')
sys.path.insert(0, str(REPO / 'scripts')); sys.path.insert(0, str(REPO))
import eval_gold as G  # noqa
from tei_agent.schema import validate_document  # noqa
from tei_agent.xmlutils import norm  # noqa
from lxml import etree
from openai import OpenAI

K = Path(__file__).parent
run = sys.argv[1]
out = K / 'res' / f'baseline_r{run}'; out.mkdir(parents=True, exist_ok=True)
ex = json.load(open(REPO / 'tei_agent/data/exemplars/knote-dongbaek.json'))
preset = (REPO / 'tei_agent/data/presets/knote_conventions.md').read_text(encoding='utf-8')
cut = lambda s, n: s[:n].rsplit('\n', 1)[0]
SYSTEM = f"""You are an expert in the TEI P5 Guidelines (version 4.12.0) and in modern Korean literature.
Encode the plain text the user sends as ONE complete TEI P5 document that is valid against tei_all.

Requirements:
- Output only the XML document, starting with <TEI xmlns="http://www.tei-c.org/ns/1.0"> and ending with </TEI>. No commentary, no code fences.
- Include a teiHeader (fileDesc with titleStmt, publicationStmt, sourceDesc; profileDesc/particDesc/listPerson for the characters).
- Do NOT change, add, delete or reorder any character of the source text. Only insert markup.
- Body: <text><body><div> with one <p> per paragraph.
- Mark persons (persName, with @ref to the listPerson xml:id), places (placeName), organisations (orgName),
  references to persons by pronoun, title or kinship term (rs type="person" with @ref),
  direct speech (said with @who, @direct, @aloud), dates (date, @when in ISO 8601 where possible), times of day (time),
  quantities (measure with @unit and @quantity), and Hanja in parentheses (foreign xml:lang="zh").
- Keep Korean particles outside the tagged span (e.g. <persName>김첨지</persName>가).
- Use only elements and attributes that the TEI Guidelines define for that element.

Project conventions (follow them):
{preset}

Here is an example of the expected encoding (input text and the corresponding <body>):
<example_input>
{cut(ex['raw_input'], 2500)}
</example_input>
<example_body>
{cut(ex['tei_body'], 6000)}
</example_body>"""

client = OpenAI(base_url='https://api.deepseek.com', api_key='proxy-injected')
items = json.load(open(K / 'manifest.json'))['items']


def one(item):
    xml_text = (K / 'data' / f"{item['id']}.xml").read_text(encoding='utf-8')
    gb = [x for x in G.gold_blocks(xml_text) if G.raw_of_block(x)]
    raw = '\n\n'.join(G.raw_of_block(x) for x in gb)
    t0 = time.time()
    r = client.chat.completions.create(model='deepseek-flash', temperature=0.1, max_tokens=60000, extra_body={'thinking': {'type': 'disabled'}}, timeout=1500,
                                       messages=[{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': raw}])
    secs = round(time.time() - t0, 1)
    txt = r.choices[0].message.content or ''
    (out / f"{item['id']}_raw.txt").write_text(txt, encoding='utf-8')
    m = re.search(r'<TEI[\s\S]*</TEI>', txt)
    doc = m.group(0) if m else txt
    rep = {'id': item['id'], 'seconds': secs, 'usage': r.usage.model_dump() if r.usage else None, 'finish': r.choices[0].finish_reason}
    try:
        root = etree.fromstring(doc.encode('utf-8')); rep['well_formed'] = True
    except etree.XMLSyntaxError as e:
        rep['well_formed'] = False; rep['parse_error'] = str(e)[:200]
        root = etree.fromstring(doc.encode('utf-8'), etree.XMLParser(recover=True))
    v = validate_document(doc) if rep['well_formed'] else {'valid': False, 'errors': []}
    rep['valid'] = bool(v.get('valid')); rep['schema_errors'] = len(v.get('errors', []))
    rep['errors_sample'] = [e.get('message', str(e)) if isinstance(e, dict) else str(e) for e in v.get('errors', [])[:5]]
    ns = {'t': 'http://www.tei-c.org/ns/1.0'}
    body = root.find('.//t:body', ns) if root is not None else None
    if body is None and root is not None:
        body = root.find('.//body')
    blocks = [etree.tostring(body, encoding='unicode')] if body is not None else []
    gtext, ptext = G.text_of(gb), G.text_of(blocks) if blocks else ''
    rep['text_identical'] = ptext == gtext
    import difflib
    sm = difflib.SequenceMatcher(None, ptext, gtext, autojunk=False)
    rep['chars_gold'] = len(gtext); rep['chars_pred'] = len(ptext)
    rep['char_ops'] = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != 'equal')
    gold, pred = G.spans(gb), G.align(G.spans(blocks), ptext, gtext) if blocks else []
    tags = [t for t in G.ENTITY + G.STRUCTURE if any(x[0] == t for x in gold + pred)]
    sc = G.score(gold, pred, tags)
    rep['scores'] = sc; rep['micro_entities'] = G.micro(sc, G.ENTITY)
    (out / f"{item['id']}_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(item['id'], rep['well_formed'], rep['valid'], rep['text_identical'], rep['char_ops'], rep['micro_entities']['exact_PRF'], secs, flush=True)
    return rep


with ThreadPoolExecutor(3) as pool:
    reps = list(pool.map(one, items))
json.dump(reps, open(out / 'summary.json', 'w'), ensure_ascii=False, indent=1)
