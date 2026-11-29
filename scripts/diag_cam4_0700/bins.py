"""Step 1: per-cell and per-approach totals vs Miovision, and the 15-min bins (rule595)."""
from collections import defaultdict, Counter
from common import *
from backend.services.rule595 import score_cells, compliance
ev = events()
pm = S.per_min_from_events(ev, leg_dir)
print('legs', leg_dir)
mv_rows = score_cells(pm, mio, MINUTES); ap_rows = score_cells(ap(pm), ap(mio), MINUTES)
print('movement', compliance(mv_rows), '\napproach', compliance(ap_rows))
ours = S.cell_totals(pm, MINUTES); ref = S.cell_totals(mio, MINUTES)
print('\ncell totals (ref, ours, diff)')
for k in sorted(set(ours) | set(ref), key=lambda k: (str(k[0]), str(k[1]))):
    print(f'  {str(k):22} {ref.get(k,0):5} {ours.get(k,0):5} {ours.get(k,0)-ref.get(k,0):+5}')
for name, rows in (('approach', ap_rows), ('movement', mv_rows)):
    print(f'\n{name} bins (ref, ours-ref, * = fail)')
    by = defaultdict(dict)
    for r in rows: by[r['cell']][r['bin']] = r
    for c in sorted(by, key=str):
        print(f'  {str(c):22}', ' '.join(f"{str(b)[-5:]} {r['ref']:3}{r['ours']-r['ref']:+4}{'*' if not r['ok'] else ' '}" for b, r in sorted(by[c].items(), key=lambda kv: str(kv[0]))))
