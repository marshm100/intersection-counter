"""Driveway mouth sheet: every STEP frames in [FROM,TO), crop x 100-500 y 220-340, dump boxes drawn with ids (red if the
id is a counted event, green if not), the EB gate line yellow. To find driveway vehicles and their track ids.
usage: drivesheet.py HH:MM:SS HH:MM:SS [STEP=20]"""
import sys, json
import cv2, numpy as np
from datetime import datetime, time as dtime
from common import *
import eval_journeys as EJ
STEP = int(sys.argv[3]) if len(sys.argv) > 3 else 20
d = con(); vid, chash, rs = d.execute("select path,content_hash,recording_start_datetime from videos where video_id=4").fetchone()
t0 = datetime.fromisoformat(rs)
f = lambda hms: int(round((datetime.combine(t0.date(), dtime.fromisoformat(hms)) - t0).total_seconds() * 10))
F0, F1 = f(sys.argv[1]), f(sys.argv[2])
_, rows = EJ.locate('sfdel', {}, 4, WIN, chash); rows = np.asarray(rows)
counted = {r[0] for r in d.execute("select vehicle_track_id from vehicle_events where camera_id=4 and coalesce(rejected,0)=0")}
g = np.asarray(json.loads(d.execute("select gate_segment from legs where leg_id=34").fetchone()[0]), np.int32)
cap = cv2.VideoCapture(vid); cap.set(cv2.CAP_PROP_POS_FRAMES, F0); tiles = []
for fr in range(F0, F1):
    ok, im = cap.read()
    if not ok or (fr - F0) % STEP: continue
    cv2.line(im, tuple(g[0]), tuple(g[1]), (0, 255, 255), 1)
    for q in rows[rows[:, 1] == fr]:
        cx, cy, bw, bh = q[2:6]; col = (0, 0, 255) if int(q[0]) in counted else (0, 255, 0)
        cv2.rectangle(im, (int(cx-bw/2), int(cy-bh/2)), (int(cx+bw/2), int(cy+bh/2)), col, 1)
        cv2.putText(im, str(int(q[0])), (int(cx-bw/2), int(cy-bh/2)-1), cv2.FONT_HERSHEY_SIMPLEX, 0.3, col, 1)
    im = cv2.resize(im[220:340, 100:500], None, fx=1.5, fy=1.5)
    cv2.putText(im, f'f{fr}', (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1); tiles.append(im)
tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 3)
out = f"screenshots/diag_cam4_drive_{sys.argv[1].replace(':','')}.png"
cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i+3]) for i in range(0, len(tiles), 3)])); print(out, len(tiles))
