"""Prompt-only baseline for any manifest item: one call, detailed instructions (+ project conventions for KNoTE),
one exemplar of the same genre/language, same model and settings as TEI Agent, no code-side checks.
usage: baseline_gen.py RUN MANIFEST DATA_DIR OUT_DIR EXEMPLAR_ID [IDS]"""
import json, re, sys, time, difflib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
REPO = Path('/home/user/tei-agent')
sys.path.insert(0, str(REPO / 'scripts')); sys.path.insert(0, str(REPO))
import eval_gold as G  # noqa
from tei_agent.schema import validate_document  # noqa
from lxml import etree
from openai import OpenAI

run, manifest, data, outroot, exid = sys.argv[1:6]
ids = set(sys.argv[6].split(',')) if len(sys.argv) > 6 else None
out = Path(outroot) / f'baseline_r{run}'; out.mkdir(parents=True, exist_ok=True)
ex = json.load(open(REPO / f'tei_agent/data/exemplars/{exid}.json'))
preset = (REPO / 'tei_agent/data/presets/knote_conventions.md').read_text(encoding='utf-8')


def cut(s, n):
    """Cut at a paragraph boundary so that the exemplar XML stays well-formed where possible."""
    if len(s) <= n:
        return s
    k = max(s.rfind('</p>', 0, n), s.rfind('</sp>', 0, n), s.rfind('</l>', 0, n))
    return s[:k + 5] if k > 0 else s[:n]


def system_for(item):
    conv = f"\nProject conventions (follow them):\n{preset}\n" if 'knote_conventions' in item.get('presets', []) else ''
    return f"""You are an expert in the TEI P5 Guidelines (version 4.12.0).
Encode the plain text the user sends as ONE complete TEI P5 document that is valid against tei_all.

Requirements:
- Output only the XML document, starting with <TEI xmlns="http://www.tei-c.org/ns/1.0"> and ending with </TEI>. No commentary, no code fences.
- Include a teiHeader (fileDesc with titleStmt, publicationStmt, sourceDesc; list the persons in profileDesc/particDesc/listPerson).
- Do NOT change, add, delete or reorder any character of the source text. Only insert markup.
- Structure: <text><body> with div, head for headings, p for prose paragraphs; for drama, sp (with @who), speaker, stage and l for verse lines; for verse, lg and l.
- Mark persons (persName with @ref to the listPerson xml:id), places (placeName), organisations (orgName),
  references to persons by pronoun, title or kinship term (rs type="person" with @ref),
  direct speech in narrative (said with @who), dates (date, @when in ISO 8601 where possible), times (time),
  quantities (measure), and words in another language (foreign with xml:lang).
- Use only elements and attributes that the TEI Guidelines define for that element, in the places the schema allows.
{conv}
Here is an example of the expected encoding (input text and the corresponding <body>):
<example_input>
{cut(ex['raw_input'], 2500)}
</example_input>
<example_body>
{cut(ex['tei_body'], 6000)}
</example_body>"""


client = OpenAI(base_url='https://api.deepseek.com', api_key='proxy-injected', timeout=3000)
items = [i for i in json.load(open(manifest))['items'] if ids is None or i['id'] in ids]


def one(item):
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
    raw = '\n\n'.join(raws)
    t0 = time.time()
    rep = {'id': item['id'], 'chars': len(raw), 'exemplar': exid}
    try:
        r = client.chat.completions.create(model='deepseek-flash', temperature=0.1, max_tokens=300000,
                                           extra_body={'thinking': {'type': 'disabled'}},
                                           messages=[{'role': 'system', 'content': system_for(item)}, {'role': 'user', 'content': raw}])
        txt = r.choices[0].message.content or ''
        rep.update(finish=r.choices[0].finish_reason, usage=r.usage.model_dump() if r.usage else None)
    except Exception as e:
        txt = ''; rep['api_error'] = f'{type(e).__name__}: {str(e)[:200]}'
    rep['seconds'] = round(time.time() - t0, 1)
    (out / f"{item['id']}_raw.txt").write_text(txt, encoding='utf-8')
    m = re.search(r'<TEI[\s\S]*</TEI>', txt)
    doc = m.group(0) if m else txt
    root = None
    try:
        root = etree.fromstring(doc.encode('utf-8')); rep['well_formed'] = True
    except (etree.XMLSyntaxError, ValueError) as e:
        rep['well_formed'] = False; rep['parse_error'] = str(e)[:200]
        try:
            root = etree.fromstring(doc.encode('utf-8'), etree.XMLParser(recover=True)) if doc else None
        except Exception:
            root = None
    v = validate_document(doc) if rep['well_formed'] else {'valid': False, 'errors': []}
    rep['valid'] = bool(v.get('valid')); rep['schema_errors'] = len(v.get('errors', []))
    rep['errors_sample'] = [e.get('message', str(e)) if isinstance(e, dict) else str(e) for e in v.get('errors', [])[:5]]
    body = root.find('.//{http://www.tei-c.org/ns/1.0}body') if root is not None else None
    blocks_p = [etree.tostring(body, encoding='unicode')] if body is not None else []
    gtext = G.text_of(gb); ptext = G.text_of(blocks_p) if blocks_p else ''
    rep['text_identical'] = ptext == gtext
    sm = difflib.SequenceMatcher(None, ptext, gtext, autojunk=False)
    rep['chars_gold'] = len(gtext); rep['chars_pred'] = len(ptext)
    rep['char_ops'] = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != 'equal')
    gold = G.spans(gb); pred = G.align(G.spans(blocks_p), ptext, gtext) if blocks_p else []
    tags = [t for t in G.ENTITY + G.STRUCTURE if any(x[0] == t for x in gold + pred)]
    sc = G.score(gold, pred, tags)
    rep['scores'] = sc; rep['micro_entities'] = G.micro(sc, G.ENTITY); rep['micro_structure'] = G.micro(sc, G.STRUCTURE)
    (out / f"{item['id']}_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(item['id'], 'wf', rep['well_formed'], 'valid', rep['valid'], 'kept', rep['text_identical'], 'ops', rep['char_ops'],
          'ent', rep['micro_entities']['exact_PRF'], 'str', rep['micro_structure']['exact_PRF'], rep.get('finish'), rep['seconds'], flush=True)
    return rep


with ThreadPoolExecutor(3) as pool:
    reps = list(pool.map(one, items))
json.dump(reps, open(out / 'summary.json', 'w'), ensure_ascii=False, indent=1)
