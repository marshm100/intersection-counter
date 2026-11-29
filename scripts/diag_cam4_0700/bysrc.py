"""Step 3: which decision path (posterior source x gate tag) carries the SB/NB thru excess.
Per key: events in each thru cell, and the window score with that key dropped."""
from collections import Counter, defaultdict
from common import *
from backend.services.rule595 import score_cells, compliance
ev = events()
def score(e):
    pm = S.per_min_from_events(e, leg_dir)
    return compliance(score_cells(ap(pm), ap(mio), MINUTES))['pct'], compliance(score_cells(pm, mio, MINUTES))['pct']
print('base approach/movement', score(ev))
cnt = defaultdict(Counter)
for e in ev: cnt[f"{e['src']}/{e['tag']}"][e['cell']] += 1
print(f"{'key':34} {'n':>5} {'SBthru':>6} {'NBthru':>6} {'other':>5}  drop->appr  mov")
for k, c in sorted(cnt.items(), key=lambda kv: -sum(kv[1].values())):
    a, m = score([e for e in ev if f"{e['src']}/{e['tag']}" != k])
    n = sum(c.values()); sb = c[('SB','thru')]; nb = c[('NB','thru')]
    print(f'  {k:32} {n:5} {sb:6} {nb:6} {n-sb-nb:5}  {a:6} {m:6}')
