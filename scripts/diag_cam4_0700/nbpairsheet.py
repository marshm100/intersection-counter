"""Sheet of NB-thru counted events that never cross mid-box (x=300) and coexist with another counted NB track within
40 px median: frame at the middle of their shared span, the non-crosser red, the partner green. usage: nbpairsheet.py HH:MM HH:MM"""
import sys, json
import cv2, numpy as np
from datetime import time as dtime
from common import *
import eval_journeys as EJ
X = 300; a, b = dtime.fromisoformat(sys.argv[1]), dtime.fromisoformat(sys.argv[2])
d = con(); vid, chash = d.execute("select path,content_hash from videos where video_id=4").fetchone()
_, rows = EJ.locate('sfdel', {}, 4, WIN, chash); rows = np.asarray(rows)
T = {t: (sf, np.asarray(json.loads(js), float), src) for t, js, sf, src in d.execute(
    "select vehicle_track_id,trajectory_data,start_frame,coalesce(posterior_source,'-') from vehicle_events where camera_id=4 and coalesce(rejected,0)=0 and origin_leg_id=35")}
ev = [e for e in events() if e['cell'] == ('NB', 'thru') and a <= e['minute'] < b]
cap = cv2.VideoCapture(vid); tiles = []; out = []
for e in ev:
    sf, p, _ = T[e['tid']]
    if np.any((p[:-1, 0] < X) & (p[1:, 0] >= X)): continue
    best = None
    for u, (s2, p2, src2) in T.items():
        if u == e['tid']: continue
        lo, hi = max(sf, s2), min(sf + len(p) - 1, s2 + len(p2) - 1)
        if hi - lo < 2: continue
        dist = np.median(np.linalg.norm(p[lo-sf:hi-sf+1] - p2[lo-s2:hi-s2+1], axis=1))
        if best is None or dist < best[0]: best = (dist, u, (lo + hi) // 2, src2)
    if not best or best[0] >= 40: continue
    f = best[2]; cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, im = cap.read()
    for t, col in ((e['tid'], (0, 0, 255)), (best[1], (0, 255, 0))):
        q = rows[(rows[:, 0] == t) & (rows[:, 1] == f)]
        if len(q): cx, cy, bw, bh = q[0, 2:6]; cv2.rectangle(im, (int(cx-bw/2), int(cy-bh/2)), (int(cx+bw/2), int(cy+bh/2)), col, 2)
    im = im[240:480, 250:640]
    cv2.putText(im, f"{e['tid']} {e['src']} | {best[1]} {best[3]} d{best[0]:.0f}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
    tiles.append(im); out.append((e['tid'], best[1], round(best[0])))
print(len(tiles), out)
tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 4)
cv2.imwrite('screenshots/diag_cam4_0700_nbpairs.png', np.vstack([np.hstack(tiles[i:i+4]) for i in range(0, len(tiles), 4)]))
