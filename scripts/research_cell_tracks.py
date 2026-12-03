"""Draw every COUNTED track of one movement cell (origin leg -> dest leg, one 15-min bin) on video frames
(Step 9.206, cam2 16:30 SB right). One overview (all paths on one frame, gate lines drawn) plus tiles: each counted
event on the frame at its middle, its counted path, its box at start / end, id and decision path.
Usage: research_cell_tracks.py DB CAM ORIGIN DEST HH:MM [OUT_PREFIX] [MOVEMENT]. Dev-validation only."""
import json, sqlite3, sys
from pathlib import Path
import cv2
import numpy as np

db, cam, o, dst, hhmm = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
out = sys.argv[6] if len(sys.argv) > 6 else f"screenshots/cell_cam{cam}_{o}to{dst}_{hhmm.replace(':', '')}"
h, m = map(int, hhmm.split(":"))
hi = f"{h:02d}:{m + 15:02d}" if m < 45 else f"{h + 1:02d}:00"
P = sqlite3.connect("data/projects/97a7849a/project.db")
legs = {lid: (lab, json.loads(g)) for lid, lab, g in P.execute(
    "SELECT leg_id, label, gate_segment FROM legs WHERE camera_id=?", (cam,))}
vpath = P.execute("SELECT path FROM videos WHERE camera_id=? ORDER BY sort_order", (cam,)).fetchone()[0]
d = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
evs = d.execute(
    "SELECT event_id, vehicle_track_id, start_frame, frame_number, COALESCE(posterior_source,'-'), "
    "trajectory_data, substr(timestamp_real,12,8), vehicle_class FROM vehicle_events WHERE camera_id=? "
    "AND COALESCE(rejected,0)=0 AND origin_leg_id=? AND destination_leg_id=? "
    "AND substr(timestamp_real,12,5)>=? AND substr(timestamp_real,12,5)<? ORDER BY timestamp_real",
    (cam, o, dst, hhmm, hi)).fetchall()
print(f"{len(evs)} counted events {o}->{dst} in {hhmm}-{hi}")
cap = cv2.VideoCapture(vpath)


def frame(fn):
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(fn))
    ok, im = cap.read()
    return im if ok else np.zeros((480, 640, 3), np.uint8)


def gates(im):
    for lid, (lab, g) in legs.items():
        a, b = (int(g[0][0]), int(g[0][1])), (int(g[1][0]), int(g[1][1]))
        cv2.line(im, a, b, (0, 255, 255), 1)
        cv2.putText(im, str(lid), ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2), 0, 0.4, (0, 255, 255), 1)


rng = np.random.default_rng(1)
ov = frame(evs[len(evs) // 2][2]) if evs else frame(0)
gates(ov)
tiles = []
for eid, tid, sf, fn, src, tj, ts, cls in evs:
    T = np.asarray(json.loads(tj), dtype=np.float64)
    col = tuple(int(c) for c in rng.integers(60, 255, 3))
    cv2.polylines(ov, [T.astype(np.int32)], False, col, 1)
    cv2.circle(ov, tuple(T[0].astype(int)), 3, (255, 255, 0), -1)
    cv2.circle(ov, tuple(T[-1].astype(int)), 3, (0, 128, 255), -1)
    im = frame((sf + fn) // 2)
    gates(im)
    cv2.polylines(im, [T.astype(np.int32)], False, (0, 0, 255), 2)
    cv2.circle(im, tuple(T[0].astype(int)), 5, (255, 255, 0), -1)
    cv2.circle(im, tuple(T[-1].astype(int)), 5, (0, 128, 255), -1)
    cv2.rectangle(im, (0, 0), (640, 22), (0, 0, 0), -1)
    cv2.putText(im, f"t{tid} {ts} {src} {cls} f{sf}-{fn} n{len(T)}", (4, 16), 0, 0.5, (255, 255, 255), 1)
    tiles.append(im)
    print(f"t{tid:6d} {ts} {src:12s} {cls:15s} frames {sf}-{fn} ({fn - sf})  start {T[0].round().tolist()}  end {T[-1].round().tolist()}")
Path(out).parent.mkdir(exist_ok=True)
cv2.imwrite(f"{out}_overview.png", ov)
for k in range(0, len(tiles), 6):
    grp = tiles[k:k + 6] + [np.zeros_like(tiles[0])] * (6 - len(tiles[k:k + 6]))
    sheet = np.vstack([np.hstack(grp[0:3]), np.hstack(grp[3:6])])
    cv2.imwrite(f"{out}_tiles{k // 6:02d}.png", cv2.resize(sheet, None, fx=0.75, fy=0.75))
print("wrote", out)
