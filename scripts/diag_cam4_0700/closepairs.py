"""Pairs of counted SB-thru tracks crossing the slit x=X within DF frames of each other, in [FROM,TO): their centre y
and box height at the crossing frame, so two-lanes-abreast (dy ~ a lane) can be told from one car twice (dy ~ 0,
boxes nested). Writes a crop sheet of each pair at the crossing frame. usage: closepairs.py HH:MM:SS HH:MM:SS [DF=3]"""
import sys
import cv2, numpy as np
from datetime import datetime, timedelta, time as dtime
from common import *
import eval_journeys as EJ
import os
NB = os.environ.get('DIR') == 'NB'
X = 470 if NB else 220; OLEG = 35 if NB else 33; DF = int(sys.argv[3]) if len(sys.argv) > 3 else 3
d = con(); vid, chash, rs = d.execute("select path,content_hash,recording_start_datetime from videos where video_id=4").fetchone()
t0 = datetime.fromisoformat(rs)
f = lambda hms: int(round((datetime.combine(t0.date(), dtime.fromisoformat(hms)) - t0).total_seconds() * 10))
F0, F1 = f(sys.argv[1]), f(sys.argv[2])
_, rows = EJ.locate('sfdel', {}, 4, WIN, chash); rows = np.asarray(rows)
allc = set(r[0] for r in d.execute("select vehicle_track_id from vehicle_events where camera_id=4 and coalesce(rejected,0)=0 and origin_leg_id=? and movement='through'", (OLEG,)))
sel = rows[(rows[:, 1] >= F0 - 300) & (rows[:, 1] < F1 + 300)]
cr = []
for t in allc:
    r = sel[sel[:, 0] == t]
    if len(r) < 2: continue
    k = np.nonzero(((r[:-1, 2] < X) & (r[1:, 2] >= X)) if NB else ((r[:-1, 2] >= X) & (r[1:, 2] < X)))[0]
    if len(k) and F0 <= r[k[0] + 1, 1] < F1: q = r[k[0] + 1]; cr.append((int(q[1]), int(t), q[2:6]))
cr.sort()
DY = float(os.environ.get('DY', 1e9))  # same-lane filter: |dy| < DY
pairs = [(a, b) for i, a in enumerate(cr) for b in cr[i + 1:] if b[0] - a[0] <= DF and abs(b[2][1] - a[2][1]) < DY]
print(len(cr), 'crossings,', len(pairs), f'pairs within {DF} frames')
cap = cv2.VideoCapture(vid); tiles = []
for a, b in pairs:
    dy = b[2][1] - a[2][1]
    print(f'  {(t0+timedelta(seconds=a[0]/10)).strftime("%H:%M:%S")} tids {a[1]},{b[1]} df {b[0]-a[0]} y {a[2][1]:.0f}/{b[2][1]:.0f} dy {dy:+.0f} h {a[2][3]:.0f}/{b[2][3]:.0f} x {a[2][0]:.0f}/{b[2][0]:.0f}')
    cap.set(cv2.CAP_PROP_POS_FRAMES, b[0]); ok, im = cap.read()
    for fr, t, bx in (a, b):
        q = rows[(rows[:, 0] == t) & (rows[:, 1] == b[0])]
        if len(q): cx, cy, bw, bh = q[0, 2:6]; cv2.rectangle(im, (int(cx-bw/2), int(cy-bh/2)), (int(cx+bw/2), int(cy+bh/2)), (0, 0, 255) if t == a[1] else (0, 255, 0), 1)
    im = cv2.resize(im[300:480, 330:630], None, fx=1.4, fy=1.4) if NB else cv2.resize(im[255:355, 100:400], None, fx=2, fy=2)
    cv2.putText(im, f'{a[1]}(red) {b[1]}(grn) df{b[0]-a[0]}', (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1); tiles.append(im)
if tiles:
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 3)
    cv2.imwrite(f"screenshots/diag_cam4_0700_pairs_{'NB_' if NB else ''}{sys.argv[1].replace(':','')}_df{DF}.png", np.vstack([np.hstack(tiles[i:i+3]) for i in range(0, len(tiles), 3)]))
