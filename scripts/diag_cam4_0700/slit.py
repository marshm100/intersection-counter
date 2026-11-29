"""Reference check without labels: a slit-scan of the SB far lanes. One pixel column x=X, rows Y0..Y1, every frame of
[FROM, TO) stacked left->right (time), 4 px per frame wide strip split into rows of ROWSEC seconds. Each SB car crossing
the slit leaves one streak. Our counted SB-thru tracks are ticked (red) at the frame their centre crosses X; Mio's
per-minute SB thru totals are printed per minute for comparison. Read-only.  usage: slit.py HH:MM:SS HH:MM:SS [X=220]"""
import sys
import cv2, numpy as np
from datetime import datetime, timedelta, time as dtime
from common import *
import eval_journeys as EJ
import os
NB = os.environ.get('DIR') == 'NB'
X = int(sys.argv[3]) if len(sys.argv) > 3 else (300 if NB else 220)
Y0, Y1 = (int(os.environ.get('Y0', 318)), int(os.environ.get('Y1', 410))) if NB else (278, 336); ROWSEC = 20
OLEG, CELL = (35, ('NB', 'thru')) if NB else (33, ('SB', 'thru'))
d = con(); vid, chash, rs = d.execute("select path,content_hash,recording_start_datetime from videos where video_id=4").fetchone()
t0 = datetime.fromisoformat(rs); fps = 10
f = lambda hms: int(round((datetime.combine(t0.date(), dtime.fromisoformat(hms)) - t0).total_seconds() * fps))
F0, F1 = f(sys.argv[1]), f(sys.argv[2])
_, rows = EJ.locate('sfdel', {}, 4, WIN, chash); rows = np.asarray(rows)
allc = set(r[0] for r in d.execute("select vehicle_track_id from vehicle_events where camera_id=4 and coalesce(rejected,0)=0 and origin_leg_id=?  and movement='through'", (OLEG,)))
sel = rows[(rows[:, 1] >= F0 - 300) & (rows[:, 1] < F1 + 300)]
ticks = {}
for t in np.unique(sel[:, 0]):
    r = sel[sel[:, 0] == t]; x = r[:, 2]
    k = np.nonzero(((x[:-1] < X) & (x[1:] >= X)) if NB else ((x[:-1] >= X) & (x[1:] < X)))[0]
    if len(k): ticks[int(t)] = int(r[k[0] + 1, 1])
cap = cv2.VideoCapture(vid); cap.set(cv2.CAP_PROP_POS_FRAMES, F0)
cols = []
for fr in range(F0, F1):
    ok, im = cap.read()
    cols.append(im[Y0:Y1, X] if ok else np.zeros((Y1 - Y0, 3), np.uint8))
strip = np.repeat(np.stack(cols, 1), 4, axis=1)  # H x 4N x 3
H = Y1 - Y0; per = ROWSEC * fps * 4
lines = []
for i in range(0, strip.shape[1], per):
    seg = strip[:, i:i + per]; seg = np.pad(seg, ((0, 0), (0, per - seg.shape[1]), (0, 0)))
    bar = np.zeros((14, per, 3), np.uint8)
    for t, fr in ticks.items():
        j = (fr - F0) * 4 - i
        if 0 <= j < per: cv2.line(bar, (j, 0), (j, 13), (0, 0, 255) if t in allc else (0, 200, 0), 2)
    for s in range(0, ROWSEC + 1):
        cv2.line(seg, (s * fps * 4, 0), (s * fps * 4, 4), (255, 255, 255), 1)
    lab = np.zeros((14, per, 3), np.uint8)
    cv2.putText(lab, (t0 + timedelta(seconds=(F0 + i / 4) / fps)).strftime('%H:%M:%S'), (2, 11), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    lines.append(np.vstack([lab, seg, bar]))
out = f"screenshots/diag_cam4_0700_slit_{'NB_' if NB else ''}{sys.argv[1].replace(':','')}.png"; cv2.imwrite(out, np.vstack(lines))
inwin = {t: fr for t, fr in ticks.items() if F0 <= fr < F1}
print(out, 'our counted crossings', sum(t in allc for t in inwin), ' other dump tracks crossing', sum(t not in allc for t in inwin))
for m in range(F0 // 600, (F1 - 1) // 600 + 1):
    mm = (t0 + timedelta(seconds=m * 60)).time().replace(second=0, microsecond=0)
    print(' ', mm, 'mio', CELL, mio.get(mm, {}).get(CELL, 0), ' ours(cross at slit)', sum(1 for t, fr in inwin.items() if t in allc and fr // 600 == m))
