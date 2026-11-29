"""Step 4: are the branch1/exit_only SB/NB thru events second counts of a car another counted
track already carries? For each, find the nearest other counted track:
  concurrent = overlaps in frames, median distance over the shared frames;
  sequential = ended before it began, gap in frames and distance last->first.
trajectory_data is one point per frame from vehicle_events.start_frame (checked: len == end-start+1)."""
import json
from collections import Counter
import numpy as np
from common import *
d = con()
tr = {}
for t, js, sf, src, o, mv in d.execute("select vehicle_track_id,trajectory_data,start_frame,coalesce(posterior_source,'-'),origin_leg_id,movement from vehicle_events where camera_id=4 and coalesce(rejected,0)=0"):
    p = np.asarray(json.loads(js), float)
    tr[t] = (sf, sf + len(p) - 1, p, src, (leg_dir.get(o), S.NORM.get(mv, mv)))
tag = dict(d.execute("select vehicle_track_id,gate_tag from track_fates where camera_id=4 and disposition='counted'"))
starts = np.array([v[0] for v in tr.values()]); ends = np.array([v[1] for v in tr.values()]); ids = list(tr)
def nearest(t):
    s, e, p, _, _ = tr[t]
    best_c, best_s = None, None
    for i in np.nonzero((starts <= e) & (ends >= s - 50))[0]:
        u = ids[i]
        if u == t: continue
        s2, e2, p2, src2, cell2 = tr[u]
        lo_, hi_ = max(s, s2), min(e, e2)
        if hi_ >= lo_:
            dist = np.median(np.linalg.norm(p[lo_-s:hi_-s+1] - p2[lo_-s2:hi_-s2+1], axis=1))
            if best_c is None or dist < best_c[0]: best_c = (dist, u, hi_-lo_+1, src2, tag.get(u), cell2)
        elif e2 < s:
            gap = s - e2; dist = np.linalg.norm(p[0] - p2[-1])
            if best_s is None or dist < best_s[0]: best_s = (dist, u, gap, src2, tag.get(u), cell2)
    return best_c, best_s
ev = [e for e in events() if e['src'] == 'branch1' and e['tag'] == 'exit_only']
print('n', len(ev), Counter(e['cell'] for e in ev))
rows = []
for e in ev:
    s, en, p, _, _ = tr[e['tid']]
    c, q = nearest(e['tid'])
    rows.append((e, c, q, len(p), p[0], p[-1]))
cd = np.array([r[1][0] if r[1] else 999 for r in rows])
print('length (frames) pct 10/50/90', np.percentile([r[3] for r in rows], [10, 50, 90]))
print('first point x pct 10/50/90', np.percentile([r[4][0] for r in rows], [10, 50, 90]), ' y', np.percentile([r[4][1] for r in rows], [10, 50, 90]))
print('concurrent nearest median dist histogram', np.histogram(cd, [0, 10, 20, 30, 50, 80, 150, 999, 1000])[0])
print('  cells of the concurrent partner (dist<30)', Counter((r[1][3], r[1][4], r[1][5]) for r in rows if r[1] and r[1][0] < 30))
sq = [r for r in rows if r[2]]
print('sequential predecessor: gap<=20 & dist<80:', sum(1 for r in sq if r[2][2] <= 20 and r[2][0] < 80))
print('  sample', [(r[0]['tid'], round(r[2][0]), r[2][2], r[2][5]) for r in sq[:15]])
print('\nsample concurrent', [(r[0]['tid'], round(r[1][0]), r[1][2], r[1][1], r[1][5]) for r in rows[:20] if r[1]])
