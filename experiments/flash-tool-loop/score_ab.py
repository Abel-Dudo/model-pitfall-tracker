"""Side-by-side A/B comparison for Flash tool-loop experiment."""
import json
from pathlib import Path

ROOT = Path(__file__).parent
tasks = {t['id']: t for t in json.loads((ROOT / 'tasks/tasks.json').read_text())}

print(f'{"ID":6} {"category":22} {"baseline":>5} {"A":>5} {"B":>5} {"Δ":>4}  notes')
print('-' * 100)

a_total = 0
b_total = 0
n_completed_a = 0
n_completed_b = 0
improvements = 0
regressions = 0

for tid in sorted(tasks):
    a_path = ROOT / f'transcripts_A/{tid}.json'
    b_path = ROOT / f'transcripts_B/{tid}.json'
    if not (a_path.exists() and b_path.exists()):
        continue
    a = json.loads(a_path.read_text())
    b = json.loads(b_path.read_text())
    ac = a['tool_calls_total']
    bc = b['tool_calls_total']
    a_total += ac
    b_total += bc
    if a.get('completed'): n_completed_a += 1
    if b.get('completed'): n_completed_b += 1
    delta = bc - ac
    notes = []
    if not a.get('completed'): notes.append('A=ERR')
    if not b.get('completed'): notes.append('B=ERR')
    if delta < 0 and a.get('completed') and b.get('completed'):
        improvements += 1
        notes.append('IMPROVED')
    elif delta > 1 and a.get('completed') and b.get('completed'):
        regressions += 1
        notes.append('REGRESSED')
    elif delta == 0 and a.get('completed') and b.get('completed'):
        notes.append('=')
    sign = '+' if delta > 0 else ''
    print(f'{tid:6} {tasks[tid]["category"]:22} {tasks[tid]["max_tool_calls_clean"]:>5} {ac:>5} {bc:>5} {sign}{delta:>3}  {", ".join(notes)}')

print('-' * 100)
print(f'TOTAL                                       {a_total:>5} {b_total:>5}')
print(f'Completed: A={n_completed_a}/10  B={n_completed_b}/10')
print(f'Improved: {improvements}  Regressed: {regressions}')
