"""Separate KT1 reference population. Never append KT1 answers to KT4."""
import csv, io, json, zipfile
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

with zipfile.ZipFile(DATA / 'contents.zip') as z:
    rows = csv.DictReader(io.StringIO(z.read('contents/questions.csv').decode()))
    keys = {r['question_id']:(r['part'],r['correct_answer']) for r in rows}
stats = Counter()
with zipfile.ZipFile(DATA / 'KT1.zip') as z:
    for name in z.namelist():
        if not name.startswith('KT1/u') or not name.endswith('.csv'):
            continue
        stats['files'] += 1
        parts = set()
        for row in z.read(name).splitlines()[1:]:
            _,_,q,a,ms = row.decode().split(',')
            stats['rows'] += 1
            if q not in keys:
                continue
            part,answer = keys[q]
            parts.add(part)
            stats['answers'+part] += 1
            stats['correct'+part] += a==answer
            if int(ms)>0:
                stats['timed'+part] += 1
                stats['slow'+part] += int(ms)>=60000
        stats.update('users'+p for p in parts)
print(stats)
(DATA / 'benchmark.json').write_text(json.dumps(stats))
