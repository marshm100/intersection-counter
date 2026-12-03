"""Contact sheet of one image region over a time span, every STEP frames, with the boxes of chosen tracks labelled
(Step 9.206). For counting cars by eye against counted tracks. Boxes of all other tracks thin grey.
Usage: research_burst_sheet.py ROWS_NPY CAM F0 F1 STEP X0,Y0,X1,Y1 IDS OUT. Dev-validation only."""
import sqlite3, sys
import cv2
import numpy as np

rows_p, cam, f0, f1, step = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
x0, y0, x1, y1 = map(int, sys.argv[6].split(","))
ids = [int(x) for x in sys.argv[7].split(",")] if sys.argv[7] != "-" else []
out = sys.argv[8]
S = 3
P = sqlite3.connect("data/projects/97a7849a/project.db")
vpath = P.execute("SELECT path FROM videos WHERE camera_id=? ORDER BY sort_order", (cam,)).fetchone()[0]
rows = np.load(rows_p)
rows = rows[(rows[:, 1] >= f0) & (rows[:, 1] <= f1)]
cap = cv2.VideoCapture(vpath)
cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
pal = {t: tuple(int(c) for c in np.random.default_rng(t).integers(80, 256, 3)) for t in ids}
tiles = []
f = f0
while f <= f1:
    ok, im = cap.read()
    if not ok:
        break
    if (f - f0) % step == 0:
        c = cv2.resize(im[y0:y1, x0:x1], None, fx=S, fy=S, interpolation=cv2.INTER_CUBIC)
        for r in rows[rows[:, 1] == f]:
            t = int(r[0]); cx, cy, w, h = r[2:6]
            p1 = (int((cx - w / 2 - x0) * S), int((cy - h / 2 - y0) * S))
            p2 = (int((cx + w / 2 - x0) * S), int((cy + h / 2 - y0) * S))
            if t in pal:
                cv2.rectangle(c, p1, p2, pal[t], 2)
                cv2.putText(c, str(t), (p1[0], max(p1[1] - 3, 10)), 0, 0.5, pal[t], 2)
            else:
                cv2.rectangle(c, p1, p2, (150, 150, 150), 1)
        cv2.putText(c, f"{f}", (3, c.shape[0] - 6), 0, 0.5, (255, 255, 255), 2)
        tiles.append(c)
    f += 1
ncol = max(1, 1800 // tiles[0].shape[1])
while len(tiles) % ncol:
    tiles.append(np.zeros_like(tiles[0]))
sheet = np.vstack([np.hstack(tiles[i:i + ncol]) for i in range(0, len(tiles), ncol)])
cv2.imwrite(out, sheet)
print(out, sheet.shape, len(tiles))
