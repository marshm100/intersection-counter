"""Step 4b: car-level doubles among COUNTED thru events, per window (WIN env), compared across cam4 windows.
twin  = two counted tracks of the same cell coexisting >= 3 frames with median centre distance < D px;
piece = B born <= G frames after A died, B's first point within R px of A's last point extrapolated by A's velocity.
Reports counts per (cell, src/tag of the second member) and per 15-min bin, so the rate can be set against the excess."""
import json, os
from collections import Counter, defaultdict
import numpy as np
from common import *
D, G, R = float(os.environ.get('D', 25)), int(os.environ.get('G', 15)), float(os.environ.get('R', 40))
d = con()
tag = dict(d.execute("select vehicle_track_id,gate_tag from track_fates where camera_id=4 and disposition='counted'"))
T = {}
for t, js, sf, src, o, mv, ts in d.execute("select vehicle_track_id,trajectory_data,start_frame,coalesce(posterior_source,'-'),origin_leg_id,movement,timestamp_real from vehicle_events where camera_id=4 and coalesce(rejected,0)=0"):
    if not ts or minute(ts) not in MSET: continue
    cell = (leg_dir.get(o), S.NORM.get(mv, mv))
    if cell[1] != 'thru': continue
    p = np.asarray(json.loads(js), float)
    T[t] = dict(s=sf, e=sf + len(p) - 1, p=p, key=f"{src}/{tag.get(t,'?')}", cell=cell, m=minute(ts))
ids = sorted(T, key=lambda t: T[t]['s'])
twins, pieces = [], []
for i, a in enumerate(ids):
    A = T[a]
    for b in ids[i+1:]:
        B = T[b]
        if B['s'] > A['e'] + G: break
        if B['cell'] != A['cell']: continue
        lo_, hi_ = B['s'], min(A['e'], B['e'])
        if hi_ - lo_ + 1 >= 3:
            dist = np.median(np.linalg.norm(A['p'][lo_-A['s']:hi_-A['s']+1] - B['p'][lo_-B['s']:hi_-B['s']+1], axis=1))
            if dist < D: twins.append((a, b, dist))
        elif B['s'] > A['e']:
            v = (A['p'][-1] - A['p'][max(0, len(A['p'])-6)]) / max(1, min(5, len(A['p'])-1))
            pred = A['p'][-1] + v * (B['s'] - A['e'])
            if np.linalg.norm(B['p'][0] - pred) < R: pieces.append((a, b, B['s'] - A['e']))
n = Counter(T[t]['cell'] for t in T)
print(f'{WIN}: thru events {dict(n)}  D={D} G={G} R={R}')
for name, L in (('twin', twins), ('piece', pieces)):
    c = Counter(T[b]['cell'] for a, b, _ in L)
    print(f'  {name}: {len(L)}  ' + '  '.join(f'{k[0]} {v} ({1000*v/n[k]:.1f}/1000)' for k, v in sorted(c.items())))
    print('    pair keys', Counter((T[a]['key'], T[b]['key']) for a, b, _ in L).most_common(6))
    byb = Counter((T[b]['cell'][0], f"{T[b]['m'].hour:02d}:{T[b]['m'].minute//15*15:02d}") for a, b, _ in L)
    print('    per bin', sorted(byb.items()))
