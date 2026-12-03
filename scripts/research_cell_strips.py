"""Zoomed crop strips of every COUNTED track of one movement cell (Step 9.206): one row per counted event, 5 crops
from its first to last frame, each crop the path's bounding region +PAD, the counted path drawn and the track's
box (linked dump rows) at that frame. For judging small far-corner tracks by eye.
Usage: research_cell_strips.py DB ROWS_NPY CAM ORIGIN DEST HH:MM [OUT_PREFIX] [IDS]. Dev-validation only."""
import json, sqlite3, sys
from pathlib import Path
import cv2
import numpy as np

db, rows_p, cam, o, dst, hhmm = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
out = sys.argv[7] if len(sys.argv) > 7 else f"screenshots/cell_cam{cam}_{o}to{dst}_{hhmm.replace(':', '')}"
only = {int(x) for x in sys.argv[8].split(",")} if len(sys.argv) > 8 else None
if hhmm == "ALL":
    hhmm, hi = "00:00", "24:00"
else:
    h, m = map(int, hhmm.split(":"))
    hi = f"{h:02d}:{m + 15:02d}" if m < 45 else f"{h + 1:02d}:00"
PAD, CH, NC = 45, 150, 5
P = sqlite3.connect("data/projects/97a7849a/project.db")
vpath = P.execute("SELECT path FROM videos WHERE camera_id=? ORDER BY sort_order", (cam,)).fetchone()[0]
rows = np.load(rows_p)
d = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
evs = d.execute(
    "SELECT vehicle_track_id, start_frame, frame_number, COALESCE(posterior_source,'-'), trajectory_data, "
    "substr(timestamp_real,12,8) FROM vehicle_events WHERE camera_id=? AND COALESCE(rejected,0)=0 AND origin_leg_id=? "
    "AND destination_leg_id=? AND substr(timestamp_real,12,5)>=? AND substr(timestamp_real,12,5)<? ORDER BY timestamp_real",
    (cam, o, dst, hhmm, hi)).fetchall()
if only:
    evs = [e for e in evs if e[0] in only]
cap = cv2.VideoCapture(vpath)


def frame(fn):
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(fn))
    ok, im = cap.read()
    return im if ok else np.zeros((480, 640, 3), np.uint8)


strips = []
for tid, sf, fn, src, tj, ts in evs:
    T = np.asarray(json.loads(tj), dtype=np.float64)
    R = rows[rows[:, 0] == tid]
    x0, y0 = max(int(T[:, 0].min()) - PAD, 0), max(int(T[:, 1].min()) - PAD, 0)
    x1, y1 = min(int(T[:, 0].max()) + PAD, 640), min(int(T[:, 1].max()) + PAD, 480)
    crops = []
    for f in np.linspace(sf, fn, NC).astype(int):
        im = frame(f)
        cv2.polylines(im, [T.astype(np.int32)], False, (0, 0, 255), 1)
        r = R[R[:, 1] == f]
        if len(r):
            cx, cy, w, hh = r[0, 2:6]
            cv2.rectangle(im, (int(cx - w / 2), int(cy - hh / 2)), (int(cx + w / 2), int(cy + hh / 2)), (0, 255, 0), 1)
        c = im[y0:y1, x0:x1]
        c = cv2.resize(c, (int(c.shape[1] * CH / c.shape[0]), CH))
        cv2.putText(c, f"{f - sf}", (3, CH - 5), 0, 0.45, (255, 255, 255), 1)
        crops.append(c)
    strip = np.hstack(crops)
    lab = np.zeros((18, strip.shape[1], 3), np.uint8)
    cv2.putText(lab, f"t{tid} {ts} {src} f{sf}-{fn} ({fn - sf}) {T[0].round().astype(int).tolist()}->{T[-1].round().astype(int).tolist()}",
                (3, 13), 0, 0.45, (255, 255, 255), 1)
    strip = np.vstack([lab, strip])
    W = 1500
    strip = cv2.resize(strip, (W, int(strip.shape[0] * W / strip.shape[1]))) if strip.shape[1] > W else \
        np.hstack([strip, np.zeros((strip.shape[0], W - strip.shape[1], 3), np.uint8)])
    strips.append(strip)
Path(out).parent.mkdir(exist_ok=True)
for k in range(0, len(strips), 5):
    cv2.imwrite(f"{out}_strips{k // 5:02d}.png", np.vstack(strips[k:k + 5]))
print(len(strips), "strips written to", out)
