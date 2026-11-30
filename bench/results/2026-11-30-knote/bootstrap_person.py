"""Same paired paragraph bootstrap as bootstrap.py, for person references only (persName and rs as one label)."""
import json
from pathlib import Path
K = Path(__file__).parent
src = (K / 'bootstrap.py').read_text().split('\nout = {}')[0]
src = src.replace("ENT = ['persName', 'placeName', 'orgName', 'rs', 'said', 'date', 'time', 'measure', 'foreign']", "ENT = ['persName', 'rs']")
exec(src)
out = {}
for name, ids in [('Water', ['ko-knote-22']), ('development', DEV), ('Salt', ['ko-knote-24']), ('Sorrows', ['ko-knote-08'])]:
    out[f'{name}_person_reference'] = boot(collect(ids, (1, 2), True))
json.dump(out, open(K / 'res2/bootstrap_person.json', 'w'), indent=1)
for k, v in out.items(): print(k, v)
