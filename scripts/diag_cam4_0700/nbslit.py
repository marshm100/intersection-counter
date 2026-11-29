"""NB thru: counted events (by first-sighting minute, as scored) in [FROM,TO) split by whether the track crosses the slit
x=X (300, mid-box) and by decision path; for those that do not, where they were born/died and whether another counted NB
track was present at the same frames (a piece of a car already counted). usage: nbslit.py HH:MM HH:MM"""
import sys, json
from collections import Counter
import numpy as np
from datetime import time as dtime
from common import *
X = 300
a, b = dtime.fromisoformat(sys.argv[1]), dtime.fromisoformat(sys.argv[2])
d = con()
ev = [e for e in events() if e['cell'] == ('NB', 'thru') and a <= e['minute'] < b]
T = {}
for t, js, sf in d.execute("select vehicle_track_id,trajectory_data,start_frame from vehicle_events where camera_id=4 and coalesce(rejected,0)=0 and origin_leg_id=35"):
    p = np.asarray(json.loads(js), float); T[t] = (sf, p)
c = Counter(); no = []
for e in ev:
    sf, p = T[e['tid']]
    cross = bool(np.any((p[:-1, 0] < X) & (p[1:, 0] >= X)))
    c[(e['src'] + '/' + e['tag'], cross)] += 1
    if not cross: no.append((e, sf, p))
print(len(ev), 'NB thru events;', sum(v for (k, x), v in c.items() if x), 'cross the slit')
for (k, x), v in sorted(c.items(), key=lambda kv: -kv[1]): print(f'  {k:32} cross={x!s:5} {v}')
over = 0
for e, sf, p in no:
    best = None
    for u, (s2, p2) in T.items():
        if u == e['tid']: continue
        lo, hi = max(sf, s2), min(sf + len(p) - 1, s2 + len(p2) - 1)
        if hi - lo < 2: continue
        dist = np.median(np.linalg.norm(p[lo-sf:hi-sf+1] - p2[lo-s2:hi-s2+1], axis=1))
        if best is None or dist < best[0]: best = (dist, u)
    if best and best[0] < 40: over += 1
print('non-crossing events with another counted NB track within 40 px (median, >=3 shared frames):', over, 'of', len(no))
print('first x pct 10/50/90', np.percentile([p[0, 0] for _, _, p in no], [10, 50, 90]).round(), ' last x', np.percentile([p[-1, 0] for _, _, p in no], [10, 50, 90]).round(), ' len', np.percentile([len(p) for _, _, p in no], [10, 50, 90]))
