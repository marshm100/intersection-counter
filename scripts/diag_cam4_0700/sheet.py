"""Frame sheet: every counted event of CELL (e.g. SB:thru) in minute HH:MM, each tile = the frame where its track's
centre is nearest x=X (mid-box), its box red, every other dump box that frame green (ids printed). Read-only.
usage: sheet.py HH:MM [CELL=SB:thru] [X=260]"""
import sys, json
import cv2, numpy as np
from datetime import time as dtime
from common import *
import eval_journeys as EJ
hm = dtime.fromisoformat(sys.argv[1]); cell = tuple((sys.argv[2] if len(sys.argv) > 2 else 'SB:thru').split(':'))
X = float(sys.argv[3]) if len(sys.argv) > 3 else 260
d = con(); vid, chash = d.execute("select path,content_hash from videos where video_id=4").fetchone()
_, rows = EJ.locate('sfdel', {}, 4, WIN, chash); rows = np.asarray(rows)
ev = [e for e in events() if e['minute'] == hm and e['cell'] == cell]
ev.sort(key=lambda e: e['frame'])
cap = cv2.VideoCapture(vid); tiles = []
for e in ev:
    r = rows[rows[:, 0] == e['tid']]
    if not len(r): continue
    i = int(np.argmin(np.abs(r[:, 2] - X))); f = int(r[i, 1])
    cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, im = cap.read()
    if not ok: continue
    for q in rows[rows[:, 1] == f]:
        cx, cy, bw, bh = q[2:6]; col = (0, 0, 255) if q[0] == e['tid'] else (0, 200, 0)
        cv2.rectangle(im, (int(cx-bw/2), int(cy-bh/2)), (int(cx+bw/2), int(cy+bh/2)), col, 1)
        cv2.putText(im, str(int(q[0])), (int(cx-bw/2), int(cy-bh/2)-2), cv2.FONT_HERSHEY_SIMPLEX, 0.3, col, 1)
    im = im[230:420, 0:640]
    cv2.putText(im, f"{e['tid']} {e['src']}/{e['tag']} f{f} len{len(r)} first({int(r[0,2])},{int(r[0,3])})", (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    tiles.append(im)
cols = 2; tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % cols)
sheet = np.vstack([np.hstack(tiles[i:i+cols]) for i in range(0, len(tiles), cols)])
out = f"screenshots/diag_cam4_0700_sheet_{sys.argv[1].replace(':','')}_{cell[0]}{cell[1]}.png"; cv2.imwrite(out, sheet); print(out, len(ev), 'events')
